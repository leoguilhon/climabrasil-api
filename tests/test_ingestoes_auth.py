import os
from datetime import datetime, timezone
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.api.dependencies import get_ingestion_service
from app.main import app
from app.core.config import get_settings


class FakeIngestionService:
    def __init__(self) -> None:
        self.last_call: dict[str, object] | None = None

    def execute(self, days: int, codigo_ibge: str | None, limit: int | None, uf: str | None):
        self.last_call = {
            "days": days,
            "codigo_ibge": codigo_ibge,
            "limit": limit,
            "uf": uf,
        }
        run = SimpleNamespace(
            id=1,
            provider="open-meteo",
            started_at=datetime(2026, 3, 22, 12, 0, tzinfo=timezone.utc),
            finished_at=datetime(2026, 3, 22, 12, 1, tzinfo=timezone.utc),
            status="completed",
            requested_days=days,
            target_scope="all",
            target_scope_value=None,
            total_municipios_alvo=1,
            total_municipios_processados=1,
            total_municipios_sucesso=1,
            total_municipios_falha=0,
            progress_percent=100.0,
            status_message="Run finalizada com sucesso.",
            last_heartbeat_at=datetime(2026, 3, 22, 12, 1, tzinfo=timezone.utc),
            total_registros_salvos=7,
            erro=None,
            created_at=datetime(2026, 3, 22, 12, 0, tzinfo=timezone.utc),
        )
        return SimpleNamespace(
            run=run,
            municipios_processados=1,
            municipios_sucesso=1,
            municipios_falha=0,
            registros_salvos=7,
        )


def _build_client() -> tuple[TestClient, FakeIngestionService]:
    previous_key = os.environ.get("INTERNAL_API_KEY")
    os.environ["INTERNAL_API_KEY"] = "test-internal-key"
    get_settings.cache_clear()
    fake_service = FakeIngestionService()
    app.dependency_overrides[get_ingestion_service] = lambda: fake_service

    client = TestClient(app)

    def cleanup() -> None:
        app.dependency_overrides.clear()
        if previous_key is None:
            os.environ.pop("INTERNAL_API_KEY", None)
        else:
            os.environ["INTERNAL_API_KEY"] = previous_key
        get_settings.cache_clear()

    client.cleanup = cleanup  # type: ignore[attr-defined]
    return client, fake_service


def test_run_ingestion_requires_api_key_header() -> None:
    client, _ = _build_client()
    try:
        response = client.post("/api/v1/ingestoes/executar")
        assert response.status_code == 401
        assert response.json() == {"detail": "Header X-API-Key ausente."}
    finally:
        client.cleanup()  # type: ignore[attr-defined]


def test_run_ingestion_rejects_invalid_api_key() -> None:
    client, _ = _build_client()
    try:
        response = client.post(
            "/api/v1/ingestoes/executar",
            headers={"X-API-Key": "chave-invalida"},
        )
        assert response.status_code == 403
        assert response.json() == {"detail": "X-API-Key invalida."}
    finally:
        client.cleanup()  # type: ignore[attr-defined]


def test_run_ingestion_accepts_valid_api_key() -> None:
    client, fake_service = _build_client()
    try:
        response = client.post(
            "/api/v1/ingestoes/executar?dias=7",
            headers={"X-API-Key": "test-internal-key"},
        )
        assert response.status_code == 200
        assert response.json()["municipios_processados"] == 1
        assert response.json()["municipios_sucesso"] == 1
        assert response.json()["municipios_falha"] == 0
        assert response.json()["registros_salvos"] == 7
        assert response.json()["run"]["status"] == "completed"
        assert fake_service.last_call == {
            "days": 7,
            "codigo_ibge": None,
            "limit": None,
            "uf": None,
        }
    finally:
        client.cleanup()  # type: ignore[attr-defined]


def test_run_ingestion_accepts_todos_for_brazilwide_update() -> None:
    client, fake_service = _build_client()
    try:
        response = client.post(
            "/api/v1/ingestoes/executar?dias=10&todos=true",
            headers={"X-API-Key": "test-internal-key"},
        )
        assert response.status_code == 200
        assert fake_service.last_call == {
            "days": 10,
            "codigo_ibge": None,
            "limit": None,
            "uf": None,
        }
    finally:
        client.cleanup()  # type: ignore[attr-defined]


def test_run_ingestion_rejects_todos_with_filters() -> None:
    client, _ = _build_client()
    try:
        response = client.post(
            "/api/v1/ingestoes/executar?todos=true&uf=SP",
            headers={"X-API-Key": "test-internal-key"},
        )
        assert response.status_code == 400
        assert response.json() == {
            "detail": "O parametro 'todos=true' nao pode ser combinado com codigo_ibge, limit ou uf."
        }
    finally:
        client.cleanup()  # type: ignore[attr-defined]
