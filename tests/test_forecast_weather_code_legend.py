from datetime import date, datetime, timezone
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.api.dependencies import get_forecast_service
from app.main import app


class FakeForecastService:
    def get_forecast_by_ibge(self, codigo_ibge: str, days: int):
        municipio = SimpleNamespace(
            id=1,
            codigo_ibge=codigo_ibge,
            nome="Rio de Janeiro",
            uf="RJ",
            latitude=-22.9,
            longitude=-43.2,
            ativo=True,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        weather_code_legend = SimpleNamespace(code=61, descricao="Chuva fraca")
        return [
            SimpleNamespace(
                id=10,
                municipio_id=1,
                run_id=5,
                forecast_date=date(2026, 3, 22),
                temp_min=23.0,
                temp_max=29.0,
                precipitation_sum_mm=3.5,
                precipitation_probability_max=65,
                wind_speed_max=18.0,
                weather_code=61,
                source_provider="open-meteo",
                collected_at=datetime.now(timezone.utc),
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
                municipio=municipio,
                weather_code_legend=weather_code_legend,
            )
        ]


client = TestClient(app)


def test_forecast_returns_weather_code_legend() -> None:
    app.dependency_overrides[get_forecast_service] = lambda: FakeForecastService()
    try:
        response = client.get("/api/v1/previsoes/3304557")
    finally:
        app.dependency_overrides.pop(get_forecast_service, None)

    assert response.status_code == 200
    payload = response.json()
    assert payload[0]["weather_code"] == 61
    assert payload[0]["weather_code_legend"] == {"code": 61, "descricao": "Chuva fraca"}
