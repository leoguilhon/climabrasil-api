from dataclasses import dataclass
from datetime import date, datetime, timezone
from types import SimpleNamespace

from app.core.exceptions import ProviderError
from app.repositories.forecast_run_repository import (
    RUN_STATUS_COMPLETED,
    RUN_STATUS_COMPLETED_ERRORS,
    RUN_STATUS_FAILED,
)
from app.services.ingestion_service import IngestionService
from app.services.providers.base import ProviderForecastRecord, WeatherProvider


def _municipio(
    municipio_id: int,
    codigo_ibge: str,
    nome: str,
    uf: str,
    latitude: float,
    longitude: float,
):
    now = datetime.now(timezone.utc)
    return SimpleNamespace(
        id=municipio_id,
        codigo_ibge=codigo_ibge,
        nome=nome,
        uf=uf,
        latitude=latitude,
        longitude=longitude,
        ativo=True,
        created_at=now,
        updated_at=now,
    )


def _forecast_record() -> ProviderForecastRecord:
    return ProviderForecastRecord(
        forecast_date=date(2026, 3, 22),
        temp_min=20.0,
        temp_max=30.0,
        precipitation_sum_mm=1.2,
        precipitation_probability_max=40,
        wind_speed_max=12.0,
        weather_code=1,
        collected_at=datetime.now(timezone.utc),
    )


@dataclass
class FakeSettings:
    ingestion_retry_attempts: int = 3
    ingestion_retry_backoff_seconds: float = 0.5


class FakeSession:
    def __init__(self) -> None:
        self.commit_calls = 0
        self.rollback_calls = 0

    def commit(self) -> None:
        self.commit_calls += 1

    def rollback(self) -> None:
        self.rollback_calls += 1


class FakeMunicipioRepository:
    def __init__(self, municipios) -> None:
        self.municipios = municipios

    def list_active_filtered(self, limit=None, uf=None):
        items = self.municipios
        if uf:
            items = [item for item in items if item.uf == uf]
        if limit is not None:
            items = items[:limit]
        return items

    def get_by_codigo_ibge(self, codigo_ibge: str):
        for municipio in self.municipios:
            if municipio.codigo_ibge == codigo_ibge:
                return municipio
        return None


class FakeForecastRepository:
    def __init__(self) -> None:
        self.saved_payloads: list[list[dict]] = []

    def upsert_many(self, payload: list[dict]) -> int:
        self.saved_payloads.append(payload)
        return len(payload)


class FakeRunRepository:
    def __init__(self) -> None:
        self.run = SimpleNamespace(
            id=1,
            provider="fake-provider",
            started_at=datetime.now(timezone.utc),
            finished_at=None,
            status="running",
            requested_days=0,
            target_scope="all",
            target_scope_value=None,
            total_municipios_alvo=0,
            total_municipios_processados=0,
            total_municipios_sucesso=0,
            total_municipios_falha=0,
            progress_percent=0.0,
            status_message="Inicializando ingestao.",
            last_heartbeat_at=datetime.now(timezone.utc),
            total_registros_salvos=0,
            erro=None,
            created_at=datetime.now(timezone.utc),
        )
        self.finalized_payload: dict[str, object] | None = None

    def create(
        self,
        provider: str,
        *,
        requested_days: int,
        target_scope: str,
        target_scope_value: str | None = None,
        status: str = "running",
        total_municipios_alvo: int = 0,
        status_message: str | None = None,
    ):
        self.run.provider = provider
        self.run.status = status
        self.run.requested_days = requested_days
        self.run.target_scope = target_scope
        self.run.target_scope_value = target_scope_value
        self.run.total_municipios_alvo = total_municipios_alvo
        self.run.status_message = status_message
        return self.run

    def update_progress(
        self,
        *,
        run_id: int,
        total_municipios_alvo: int,
        total_municipios_processados: int,
        total_municipios_sucesso: int,
        total_municipios_falha: int,
        total_registros_salvos: int,
        progress_percent: float,
        status_message: str | None,
    ):
        self.run.total_municipios_alvo = total_municipios_alvo
        self.run.total_municipios_processados = total_municipios_processados
        self.run.total_municipios_sucesso = total_municipios_sucesso
        self.run.total_municipios_falha = total_municipios_falha
        self.run.total_registros_salvos = total_registros_salvos
        self.run.progress_percent = progress_percent
        self.run.status_message = status_message
        self.run.last_heartbeat_at = datetime.now(timezone.utc)
        return self.run

    def finalize_with_fallback(
        self,
        *,
        run_id: int,
        status: str,
        total_municipios_alvo: int,
        total_municipios_processados: int,
        total_municipios_sucesso: int,
        total_municipios_falha: int,
        total_registros_salvos: int,
        progress_percent: float,
        status_message: str | None = None,
        erro: str | None = None,
    ):
        self.finalized_payload = {
            "run_id": run_id,
            "status": status,
            "total_municipios_alvo": total_municipios_alvo,
            "total_municipios_processados": total_municipios_processados,
            "total_municipios_sucesso": total_municipios_sucesso,
            "total_municipios_falha": total_municipios_falha,
            "total_registros_salvos": total_registros_salvos,
            "progress_percent": progress_percent,
            "status_message": status_message,
            "erro": erro,
        }
        self.run.status = status
        self.run.total_municipios_alvo = total_municipios_alvo
        self.run.total_municipios_processados = total_municipios_processados
        self.run.total_municipios_sucesso = total_municipios_sucesso
        self.run.total_municipios_falha = total_municipios_falha
        self.run.progress_percent = progress_percent
        self.run.status_message = status_message
        self.run.total_registros_salvos = total_registros_salvos
        self.run.erro = erro
        return self.run


class FakeFailureRepository:
    def __init__(self) -> None:
        self.records: dict[tuple[int, int], dict[str, object]] = {}

    def upsert_failure(self, **kwargs):
        key = (kwargs["run_id"], kwargs["municipio_id"])
        record = dict(kwargs)
        record["resolved"] = False
        self.records[key] = record
        return record

    def mark_resolved(self, *, run_id: int, municipio_id: int):
        key = (run_id, municipio_id)
        record = self.records.get(key)
        if record is not None:
            record["resolved"] = True
        return record


class ScriptedProvider(WeatherProvider):
    name = "fake-provider"

    def __init__(self, scripts: dict[tuple[float, float], list[object]]) -> None:
        self.scripts = {key: list(value) for key, value in scripts.items()}
        self.call_counts: dict[tuple[float, float], int] = {key: 0 for key in scripts}

    def fetch_daily_forecast(self, latitude: float, longitude: float, days: int) -> list[ProviderForecastRecord]:
        key = (latitude, longitude)
        self.call_counts[key] += 1
        action = self.scripts[key].pop(0)
        if isinstance(action, Exception):
            raise action
        return action


def _build_service(provider: WeatherProvider, municipios, *, sleep_calls: list[float] | None = None):
    session = FakeSession()
    forecast_repository = FakeForecastRepository()
    run_repository = FakeRunRepository()
    failure_repository = FakeFailureRepository()
    service = IngestionService(
        session,
        provider=provider,
        settings=FakeSettings(),
        sleep_fn=(lambda seconds: sleep_calls.append(seconds)) if sleep_calls is not None else (lambda _: None),
        municipio_repository=FakeMunicipioRepository(municipios),
        forecast_repository=forecast_repository,
        run_repository=run_repository,
        failure_repository=failure_repository,
    )
    return service, session, forecast_repository, run_repository, failure_repository


def test_retry_succeeds_after_transient_failure() -> None:
    municipio = _municipio(1, "3304557", "Rio de Janeiro", "RJ", -22.9, -43.2)
    sleep_calls: list[float] = []
    provider = ScriptedProvider(
        {
            (municipio.latitude, municipio.longitude): [
                ProviderError("timeout temporario", transient=True),
                [_forecast_record()],
            ]
        }
    )
    service, _, forecast_repository, run_repository, failure_repository = _build_service(
        provider,
        [municipio],
        sleep_calls=sleep_calls,
    )

    result = service.execute(days=7, codigo_ibge=municipio.codigo_ibge)

    assert result.municipios_sucesso == 1
    assert result.municipios_falha == 0
    assert result.registros_salvos == 1
    assert sleep_calls == [0.5]
    assert len(forecast_repository.saved_payloads) == 1
    assert failure_repository.records == {}
    assert run_repository.finalized_payload["status"] == RUN_STATUS_COMPLETED
    assert run_repository.finalized_payload["progress_percent"] == 100.0
    assert run_repository.finalized_payload["erro"] is None


def test_exhausts_attempts_and_records_failed_municipio() -> None:
    municipio = _municipio(1, "3304557", "Rio de Janeiro", "RJ", -22.9, -43.2)
    sleep_calls: list[float] = []
    provider = ScriptedProvider(
        {
            (municipio.latitude, municipio.longitude): [
                ProviderError("timeout 1", transient=True),
                ProviderError("timeout 2", transient=True),
                ProviderError("timeout 3", transient=True),
                ProviderError("timeout 4", transient=True),
                ProviderError("timeout 5", transient=True),
                ProviderError("timeout 6", transient=True),
            ]
        }
    )
    service, _, _, run_repository, failure_repository = _build_service(provider, [municipio], sleep_calls=sleep_calls)

    result = service.execute(days=7, codigo_ibge=municipio.codigo_ibge)

    assert result.municipios_sucesso == 0
    assert result.municipios_falha == 1
    assert len(result.erros) == 1
    assert sleep_calls == [0.5, 1.0, 0.5, 1.0]
    record = failure_repository.records[(1, municipio.id)]
    assert record["attempts"] == 3
    assert record["retry_passes"] == 2
    assert record["transient"] is True
    assert record["resolved"] is False
    assert run_repository.finalized_payload["status"] == RUN_STATUS_FAILED


def test_reprocesses_failed_municipios_in_any_run_scope() -> None:
    municipio_ok = _municipio(1, "3304557", "Rio de Janeiro", "RJ", -22.9, -43.2)
    municipio_retry = _municipio(2, "3550308", "Sao Paulo", "SP", -23.5, -46.6)
    provider = ScriptedProvider(
        {
            (municipio_ok.latitude, municipio_ok.longitude): [[_forecast_record()]],
            (municipio_retry.latitude, municipio_retry.longitude): [
                ProviderError("falha 1", transient=True),
                ProviderError("falha 2", transient=True),
                ProviderError("falha 3", transient=True),
                [_forecast_record()],
            ],
        }
    )
    service, _, forecast_repository, run_repository, failure_repository = _build_service(
        provider,
        [municipio_ok, municipio_retry],
    )

    result = service.execute(days=14)

    assert result.municipios_processados == 2
    assert result.municipios_sucesso == 2
    assert result.municipios_falha == 0
    assert result.registros_salvos == 2
    assert result.erros == []
    assert len(forecast_repository.saved_payloads) == 2
    assert provider.call_counts[(municipio_retry.latitude, municipio_retry.longitude)] == 4
    assert failure_repository.records[(1, municipio_retry.id)]["resolved"] is True
    assert run_repository.finalized_payload["status"] == RUN_STATUS_COMPLETED
    assert run_repository.finalized_payload["progress_percent"] == 100.0
    assert run_repository.finalized_payload["erro"] is None


def test_keeps_auditable_failure_when_pending_after_reprocess() -> None:
    municipio_ok = _municipio(1, "3304557", "Rio de Janeiro", "RJ", -22.9, -43.2)
    municipio_fail = _municipio(2, "1302603", "Manaus", "AM", -3.1, -60.0)
    provider = ScriptedProvider(
        {
            (municipio_ok.latitude, municipio_ok.longitude): [[_forecast_record()]],
            (municipio_fail.latitude, municipio_fail.longitude): [
                ProviderError("timeout 1", transient=True),
                ProviderError("timeout 2", transient=True),
                ProviderError("timeout 3", transient=True),
                ProviderError("timeout 4", transient=True),
                ProviderError("timeout 5", transient=True),
                ProviderError("timeout 6", transient=True),
            ],
        }
    )
    service, _, _, run_repository, failure_repository = _build_service(provider, [municipio_ok, municipio_fail])

    result = service.execute(days=14)

    assert result.municipios_sucesso == 1
    assert result.municipios_falha == 1
    assert len(result.erros) == 1
    record = failure_repository.records[(1, municipio_fail.id)]
    assert record["resolved"] is False
    assert record["retry_passes"] == 2
    assert run_repository.finalized_payload["status"] == RUN_STATUS_COMPLETED_ERRORS
    assert run_repository.finalized_payload["progress_percent"] == 100.0
    assert "municipios_falha=1" in run_repository.finalized_payload["erro"]


def test_non_transient_error_does_not_retry_inside_pass_but_is_reprocessed_once() -> None:
    municipio = _municipio(1, "2927408", "Salvador", "BA", -12.9, -38.5)
    sleep_calls: list[float] = []
    provider = ScriptedProvider(
        {
            (municipio.latitude, municipio.longitude): [
                ProviderError("payload invalido", transient=False),
                ProviderError("payload invalido novamente", transient=False),
            ]
        }
    )
    service, _, _, run_repository, failure_repository = _build_service(provider, [municipio], sleep_calls=sleep_calls)

    result = service.execute(days=7, codigo_ibge=municipio.codigo_ibge)

    assert result.municipios_sucesso == 0
    assert result.municipios_falha == 1
    assert sleep_calls == []
    assert provider.call_counts[(municipio.latitude, municipio.longitude)] == 2
    assert failure_repository.records[(1, municipio.id)]["transient"] is False
    assert failure_repository.records[(1, municipio.id)]["retry_passes"] == 2
    assert run_repository.finalized_payload["status"] == RUN_STATUS_FAILED


def test_single_municipio_run_is_reprocessed_and_can_recover() -> None:
    municipio = _municipio(1, "3304557", "Rio de Janeiro", "RJ", -22.9, -43.2)
    provider = ScriptedProvider(
        {
            (municipio.latitude, municipio.longitude): [
                ProviderError("timeout 1", transient=True),
                ProviderError("timeout 2", transient=True),
                ProviderError("timeout 3", transient=True),
                [_forecast_record()],
            ]
        }
    )
    service, _, _, run_repository, failure_repository = _build_service(provider, [municipio])

    result = service.execute(days=7, codigo_ibge=municipio.codigo_ibge)

    assert result.municipios_sucesso == 1
    assert result.municipios_falha == 0
    assert result.erros == []
    assert provider.call_counts[(municipio.latitude, municipio.longitude)] == 4
    assert failure_repository.records[(1, municipio.id)]["resolved"] is True
    assert run_repository.finalized_payload["status"] == RUN_STATUS_COMPLETED


def test_updates_progress_metadata_during_run() -> None:
    municipio_ok = _municipio(1, "3304557", "Rio de Janeiro", "RJ", -22.9, -43.2)
    municipio_fail = _municipio(2, "1302603", "Manaus", "AM", -3.1, -60.0)
    provider = ScriptedProvider(
        {
            (municipio_ok.latitude, municipio_ok.longitude): [[_forecast_record()]],
            (municipio_fail.latitude, municipio_fail.longitude): [
                ProviderError("timeout 1", transient=True),
                ProviderError("timeout 2", transient=True),
                ProviderError("timeout 3", transient=True),
                ProviderError("timeout 4", transient=True),
                ProviderError("timeout 5", transient=True),
                ProviderError("timeout 6", transient=True),
            ],
        }
    )
    service, _, _, _, _ = _build_service(provider, [municipio_ok, municipio_fail])

    result = service.execute(days=7)

    assert result.run.total_municipios_alvo == 2
    assert result.run.total_municipios_processados == 2
    assert result.run.total_municipios_sucesso == 1
    assert result.run.total_municipios_falha == 1
    assert result.run.progress_percent == 100.0
    assert "status=completed_errors" in result.run.status_message
