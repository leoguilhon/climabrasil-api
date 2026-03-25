from types import SimpleNamespace
from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import get_settings
from app.jobs import cleanup_job, ingestion_job, scheduler
from app.main import app
from app.models.scheduled_cleanup_history import ScheduledCleanupHistory
from app.models.scheduled_forecast_run_history import ScheduledForecastRunHistory
from tests.factories import create_forecast_run


def test_create_scheduler_returns_none_when_disabled(monkeypatch) -> None:
    monkeypatch.setenv("INGESTION_ENABLED", "false")
    monkeypatch.setenv("FORECAST_CLEANUP_ENABLED", "false")
    get_settings.cache_clear()

    try:
        result = scheduler.create_scheduler(lambda: None)
        assert result is None
    finally:
        get_settings.cache_clear()


def test_create_scheduler_configures_daily_job_when_enabled(monkeypatch) -> None:
    created = None
    monkeypatch.setenv("INGESTION_ENABLED", "true")
    monkeypatch.setenv("FORECAST_CLEANUP_ENABLED", "true")
    monkeypatch.setenv("INGESTION_HOUR", "4")
    monkeypatch.setenv("INGESTION_MINUTE", "30")
    monkeypatch.setenv("INGESTION_TIMEZONE", "America/Sao_Paulo")
    monkeypatch.setenv("INGESTION_DAYS_DEFAULT", "16")
    monkeypatch.setenv("FORECAST_CLEANUP_HOUR", "2")
    monkeypatch.setenv("FORECAST_CLEANUP_MINUTE", "15")
    monkeypatch.setenv("FORECAST_RETENTION_DAYS", "0")
    get_settings.cache_clear()

    try:
        created = scheduler.create_scheduler(lambda: None, lambda: None)
        assert created is not None
        jobs = created.get_jobs()
        assert len(jobs) == 2
        assert {job.id for job in jobs} == {"daily_forecast_ingestion", "daily_forecast_cleanup"}
        assert str(created.timezone) == "America/Sao_Paulo"
    finally:
        if created is not None and created.running:
            created.shutdown(wait=False)
        get_settings.cache_clear()


def test_run_daily_ingestion_job_uses_configured_defaults(monkeypatch) -> None:
    captured: dict[str, object] = {}

    class FakeSession:
        def scalar(self, stmt):
            return None

        def add(self, obj) -> None:
            captured["history_obj"] = obj

        def flush(self) -> None:
            captured["flushed"] = True

        def commit(self) -> None:
            captured["committed"] = True

        def close(self) -> None:
            captured["closed"] = True

    class FakeService:
        def __init__(self, db) -> None:
            captured["db"] = db

        def execute(self, days: int, codigo_ibge, limit, uf):
            captured["execute"] = {
                "days": days,
                "codigo_ibge": codigo_ibge,
                "limit": limit,
                "uf": uf,
            }
            return SimpleNamespace(
                run=SimpleNamespace(
                    id=99,
                    started_at=SimpleNamespace(),
                    finished_at=SimpleNamespace(),
                    status="completed",
                    total_municipios_processados=5571,
                    total_municipios_sucesso=5571,
                    total_registros_salvos=77994,
                    progress_percent=100.0,
                    total_municipios_alvo=5571,
                ),
                municipios_processados=5571,
                municipios_sucesso=5571,
                municipios_falha=0,
                registros_salvos=77994,
                erros=[],
            )

    fake_session = FakeSession()
    monkeypatch.setenv("INGESTION_DAYS_DEFAULT", "16")
    monkeypatch.setenv("INGESTION_TIMEZONE", "America/Sao_Paulo")
    get_settings.cache_clear()
    monkeypatch.setattr(ingestion_job, "SessionLocal", lambda: fake_session)
    monkeypatch.setattr(ingestion_job, "IngestionService", FakeService)

    try:
        ingestion_job.run_daily_ingestion_job()
        assert captured["db"] is fake_session
        assert captured["execute"] == {
            "days": 16,
            "codigo_ibge": None,
            "limit": None,
            "uf": None,
        }
        assert captured["committed"] is True
        assert captured["flushed"] is True
        assert captured["closed"] is True
    finally:
        get_settings.cache_clear()


def test_run_daily_ingestion_job_persists_auxiliary_history_for_scheduled_runs(
    monkeypatch,
    db_session,
) -> None:
    run = create_forecast_run(
        db_session,
        provider="open-meteo",
        status="completed",
        requested_days=16,
        target_scope="all",
        total_municipios_alvo=2,
        total_municipios_processados=2,
        total_municipios_sucesso=2,
        total_municipios_falha=0,
        progress_percent=100.0,
        total_registros_salvos=28,
    )

    class FakeService:
        def __init__(self, db) -> None:
            self.db = db

        def execute(self, days: int, codigo_ibge, limit, uf):
            return SimpleNamespace(
                run=run,
                municipios_processados=2,
                municipios_sucesso=2,
                municipios_falha=0,
                registros_salvos=28,
                erros=[],
            )

    monkeypatch.setenv("INGESTION_DAYS_DEFAULT", "16")
    monkeypatch.setenv("INGESTION_TIMEZONE", "America/Sao_Paulo")
    get_settings.cache_clear()
    monkeypatch.setattr(ingestion_job, "SessionLocal", lambda: db_session)
    monkeypatch.setattr(ingestion_job, "IngestionService", FakeService)

    try:
        ingestion_job.run_daily_ingestion_job()
        db_session.expire_all()
        history = db_session.scalar(select(ScheduledForecastRunHistory))
        assert history is not None
        assert history.forecast_run_id == run.id
        assert history.operation_status == "completed"
        assert history.municipios_tentados == 2
        assert history.municipios_inseridos == 2
        assert history.total_registros_salvos == 28
    finally:
        get_settings.cache_clear()


def test_api_starts_normally_with_scheduler_disabled(monkeypatch) -> None:
    monkeypatch.setenv("INGESTION_ENABLED", "false")
    monkeypatch.setenv("FORECAST_CLEANUP_ENABLED", "false")
    get_settings.cache_clear()

    try:
        with TestClient(app) as client:
            response = client.get("/api/v1/health")
            assert response.status_code == 200
            payload = response.json()
            assert payload["status"] == "ok"
            assert payload["service"] == "ClimaBrasil API"
            assert payload["version"] == "1.0.0"
    finally:
        get_settings.cache_clear()


def test_run_daily_cleanup_job_removes_expired_forecasts(monkeypatch) -> None:
    captured: dict[str, object] = {}

    class FakeSession:
        def __init__(self) -> None:
            self.commits = 0

        def commit(self) -> None:
            self.commits += 1
            captured["committed"] = self.commits

        def add(self, obj) -> None:
            captured.setdefault("added", []).append(obj)

        def flush(self) -> None:
            captured["flushed"] = True

        def close(self) -> None:
            captured["closed"] = True

    class FakeForecastRepository:
        def __init__(self, db) -> None:
            captured["db"] = db

        def get_date_bounds(self):
            return date(2026, 3, 20), date(2026, 4, 5)

        def count_expired(self, *, retention_days: int = 0, current_date=None) -> int:
            captured["current_date"] = current_date
            captured["retention_days"] = retention_days
            return 42

        def get_cleanup_cutoff_date(self, *, retention_days: int, current_date=None):
            captured["cutoff_current_date"] = current_date
            return current_date

        def delete_expired(self, retention_days: int = 0) -> int:
            captured["retention_days"] = retention_days
            return 42

    fake_session = FakeSession()
    monkeypatch.setenv("FORECAST_RETENTION_DAYS", "0")
    monkeypatch.setenv("INGESTION_TIMEZONE", "America/Sao_Paulo")
    get_settings.cache_clear()
    monkeypatch.setattr(cleanup_job, "SessionLocal", lambda: fake_session)
    monkeypatch.setattr(cleanup_job, "ForecastRepository", FakeForecastRepository)

    try:
        cleanup_job.run_daily_forecast_cleanup_job()
        assert captured["db"] is fake_session
        assert captured["retention_days"] == 0
        assert captured["current_date"] is not None
        assert captured["committed"] == 3
        history = captured["added"][-1]
        assert history.operation_status == "completed"
        assert history.registros_candidatos == 42
        assert history.registros_removidos == 42
        assert history.skipped is False
        assert captured["closed"] is True
    finally:
        get_settings.cache_clear()


def test_run_daily_cleanup_job_skips_when_there_is_nothing_to_delete(monkeypatch) -> None:
    captured: dict[str, object] = {}

    class FakeSession:
        def __init__(self) -> None:
            self.commits = 0

        def commit(self) -> None:
            self.commits += 1
            captured["committed"] = self.commits

        def add(self, obj) -> None:
            captured.setdefault("added", []).append(obj)

        def flush(self) -> None:
            captured["flushed"] = True

        def close(self) -> None:
            captured["closed"] = True

    class FakeForecastRepository:
        def __init__(self, db) -> None:
            captured["db"] = db

        def get_date_bounds(self):
            return date(2026, 3, 23), date(2026, 4, 5)

        def count_expired(self, *, retention_days: int = 0, current_date=None) -> int:
            captured["current_date"] = current_date
            return 0

        def get_cleanup_cutoff_date(self, *, retention_days: int, current_date=None):
            return current_date

        def delete_expired(self, retention_days: int = 0) -> int:
            captured["delete_called"] = True
            return 0

    fake_session = FakeSession()
    monkeypatch.setenv("FORECAST_RETENTION_DAYS", "0")
    monkeypatch.setenv("INGESTION_TIMEZONE", "America/Sao_Paulo")
    get_settings.cache_clear()
    monkeypatch.setattr(cleanup_job, "SessionLocal", lambda: fake_session)
    monkeypatch.setattr(cleanup_job, "ForecastRepository", FakeForecastRepository)

    try:
        cleanup_job.run_daily_forecast_cleanup_job()
        assert captured["db"] is fake_session
        assert captured["current_date"] is not None
        assert captured["committed"] == 2
        history = captured["added"][-1]
        assert history.operation_status == "skipped"
        assert history.registros_candidatos == 0
        assert history.registros_removidos == 0
        assert history.skipped is True
        assert "delete_called" not in captured
        assert captured["closed"] is True
    finally:
        get_settings.cache_clear()


def test_run_daily_cleanup_job_persists_history_row(db_session, monkeypatch) -> None:
    monkeypatch.setenv("FORECAST_RETENTION_DAYS", "0")
    monkeypatch.setenv("INGESTION_TIMEZONE", "America/Sao_Paulo")
    get_settings.cache_clear()
    monkeypatch.setattr(cleanup_job, "SessionLocal", lambda: db_session)

    class FakeForecastRepository:
        def __init__(self, db) -> None:
            self.db = db

        def get_date_bounds(self):
            return date(2026, 3, 20), date(2026, 4, 5)

        def count_expired(self, *, retention_days: int = 0, current_date=None) -> int:
            return 3

        def get_cleanup_cutoff_date(self, *, retention_days: int, current_date=None):
            return date(2026, 3, 23)

        def delete_expired(self, retention_days: int = 0) -> int:
            return 3

    monkeypatch.setattr(cleanup_job, "ForecastRepository", FakeForecastRepository)

    try:
        cleanup_job.run_daily_forecast_cleanup_job()
        db_session.expire_all()
        history = db_session.scalar(select(ScheduledCleanupHistory))
        assert history is not None
        assert history.operation_status == "completed"
        assert history.retention_days == 0
        assert history.cutoff_date == date(2026, 3, 23)
        assert history.registros_candidatos == 3
        assert history.registros_removidos == 3
        assert history.skipped is False
    finally:
        get_settings.cache_clear()
