from datetime import date, datetime

from pydantic import Field

from app.schemas.common import ORMModel
from app.schemas.municipio import MunicipioResponse


class ForecastRunResponse(ORMModel):
    id: int
    provider: str
    started_at: datetime
    finished_at: datetime | None
    status: str
    requested_days: int
    target_scope: str
    target_scope_value: str | None = None
    total_municipios_alvo: int
    total_municipios_processados: int
    total_municipios_sucesso: int = 0
    total_municipios_falha: int = 0
    progress_percent: float = 0
    status_message: str | None = None
    last_heartbeat_at: datetime | None = None
    total_registros_salvos: int
    erro: str | None
    created_at: datetime


class ForecastRunFailureResponse(ORMModel):
    id: int
    run_id: int
    municipio_id: int
    codigo_ibge: str
    municipio_nome: str
    uf: str
    attempts: int
    retry_passes: int
    transient: bool
    resolved: bool
    last_error: str
    first_failed_at: datetime
    last_failed_at: datetime
    resolved_at: datetime | None
    created_at: datetime
    updated_at: datetime


class IngestionRunSummaryResponse(ORMModel):
    run: ForecastRunResponse
    total_falhas_estruturadas: int
    falhas_pendentes: int


class IngestionRunDetailResponse(ORMModel):
    run: ForecastRunResponse
    failures: list[ForecastRunFailureResponse]
    total_falhas_estruturadas: int
    falhas_pendentes: int


class WeatherCodeLegendResponse(ORMModel):
    code: int = Field(..., examples=[61])
    descricao: str = Field(..., examples=["Chuva fraca"])


class DailyForecastResponse(ORMModel):
    id: int
    municipio_id: int
    run_id: int
    forecast_date: date
    temp_min: float | None
    temp_max: float | None
    precipitation_sum_mm: float | None
    precipitation_probability_max: int | None
    wind_speed_max: float | None
    weather_code: int | None
    source_provider: str
    collected_at: datetime
    created_at: datetime
    updated_at: datetime
    municipio: MunicipioResponse
    weather_code_legend: WeatherCodeLegendResponse | None = None


class ForecastCityResultResponse(ORMModel):
    municipio: MunicipioResponse
    collected_at: datetime | None = None
    source_provider: str | None = None
    total_registros: int = 0
    forecasts: list[DailyForecastResponse]


class LatestForecastResponse(ORMModel):
    municipio: MunicipioResponse
    collected_at: datetime | None
    source_provider: str
    total_registros: int
    dias_solicitados: int
    disponivel: bool
    forecasts: list[DailyForecastResponse]


class IngestionRunResponse(ORMModel):
    run: ForecastRunResponse
    municipios_processados: int
    municipios_sucesso: int = 0
    municipios_falha: int = 0
    registros_salvos: int
