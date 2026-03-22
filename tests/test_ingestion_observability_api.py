from datetime import datetime, timezone

from app.core.config import get_settings
from app.repositories.forecast_run_failure_repository import ForecastRunFailureRepository
from app.repositories.forecast_run_repository import RUN_STATUS_COMPLETED_ERRORS
from tests.factories import create_forecast_run, create_municipio


def _auth_headers(monkeypatch):
    monkeypatch.setenv("INTERNAL_API_KEY", "test-internal-key")
    get_settings.cache_clear()
    return {"X-API-Key": "test-internal-key"}


def test_list_recent_runs_returns_operational_summary(client, db_session, monkeypatch) -> None:
    headers = _auth_headers(monkeypatch)
    municipio = create_municipio(db_session, codigo_ibge="3304557", nome="Rio de Janeiro", uf="RJ")
    older_run = create_forecast_run(
        db_session,
        provider="open-meteo",
        status="completed",
        total_municipios_processados=1,
        total_municipios_sucesso=1,
        total_registros_salvos=7,
    )
    older_run.requested_days = 7
    older_run.target_scope = "all"
    older_run.total_municipios_alvo = 1
    older_run.progress_percent = 100.0
    older_run.status_message = "Run finalizada."
    older_run.last_heartbeat_at = datetime.now(timezone.utc)

    latest_run = create_forecast_run(
        db_session,
        provider="open-meteo",
        status=RUN_STATUS_COMPLETED_ERRORS,
        total_municipios_processados=2,
        total_municipios_sucesso=1,
        total_municipios_falha=1,
        total_registros_salvos=7,
    )
    latest_run.requested_days = 14
    latest_run.target_scope = "uf"
    latest_run.target_scope_value = "RJ"
    latest_run.total_municipios_alvo = 2
    latest_run.progress_percent = 100.0
    latest_run.status_message = "Run finalizada com falhas."
    latest_run.last_heartbeat_at = datetime.now(timezone.utc)
    db_session.add_all([older_run, latest_run])
    db_session.commit()

    ForecastRunFailureRepository(db_session).upsert_failure(
        run_id=latest_run.id,
        municipio_id=municipio.id,
        codigo_ibge=municipio.codigo_ibge,
        municipio_nome=municipio.nome,
        uf=municipio.uf,
        attempts=3,
        retry_passes=2,
        transient=True,
        error_message="timeout provider",
    )
    db_session.commit()
    db_session.expire_all()

    response = client.get("/api/v1/ingestoes/runs?limit=5", headers=headers)

    assert response.status_code == 200
    payload = response.json()
    assert len(payload) == 2
    assert payload[0]["run"]["id"] == latest_run.id
    assert payload[0]["run"]["target_scope"] == "uf"
    assert payload[0]["run"]["target_scope_value"] == "RJ"
    assert payload[0]["run"]["progress_percent"] == 100.0
    assert payload[0]["total_falhas_estruturadas"] == 1
    assert payload[0]["falhas_pendentes"] == 1


def test_get_run_details_returns_structured_failures(client, db_session, monkeypatch) -> None:
    headers = _auth_headers(monkeypatch)
    municipio = create_municipio(db_session, codigo_ibge="1200401", nome="Rio Branco", uf="AC")
    run = create_forecast_run(
        db_session,
        provider="open-meteo",
        status=RUN_STATUS_COMPLETED_ERRORS,
        total_municipios_processados=1,
        total_municipios_sucesso=0,
        total_municipios_falha=1,
        total_registros_salvos=0,
    )
    run.requested_days = 7
    run.target_scope = "municipio"
    run.target_scope_value = municipio.codigo_ibge
    run.total_municipios_alvo = 1
    run.progress_percent = 100.0
    run.status_message = "Run finalizada com falhas."
    run.last_heartbeat_at = datetime.now(timezone.utc)
    db_session.add(run)
    db_session.commit()

    failure_repository = ForecastRunFailureRepository(db_session)
    failure_repository.upsert_failure(
        run_id=run.id,
        municipio_id=municipio.id,
        codigo_ibge=municipio.codigo_ibge,
        municipio_nome=municipio.nome,
        uf=municipio.uf,
        attempts=3,
        retry_passes=2,
        transient=False,
        error_message="payload invalido",
    )
    db_session.commit()
    db_session.expire_all()

    response = client.get(f"/api/v1/ingestoes/runs/{run.id}", headers=headers)

    assert response.status_code == 200
    payload = response.json()
    assert payload["run"]["id"] == run.id
    assert payload["run"]["status"] == RUN_STATUS_COMPLETED_ERRORS
    assert payload["total_falhas_estruturadas"] == 1
    assert payload["falhas_pendentes"] == 1
    assert payload["failures"][0]["codigo_ibge"] == municipio.codigo_ibge
    assert payload["failures"][0]["last_error"] == "payload invalido"


def test_get_run_details_returns_404_for_unknown_run(client, monkeypatch) -> None:
    headers = _auth_headers(monkeypatch)

    response = client.get("/api/v1/ingestoes/runs/999", headers=headers)

    assert response.status_code == 404
    assert response.json() == {"detail": "Run nao encontrada."}
