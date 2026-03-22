from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.forecast import DailyForecast
from app.models.forecast_run import ForecastRun
from app.models.municipio import Municipio
from app.models.weather_code_legend import WeatherCodeLegend


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def create_municipio(
    db: Session,
    *,
    codigo_ibge: str,
    nome: str,
    uf: str,
    latitude: float = -22.9068,
    longitude: float = -43.1729,
    ativo: bool = True,
) -> Municipio:
    now = utc_now()
    municipio = Municipio(
        codigo_ibge=codigo_ibge,
        nome=nome,
        uf=uf,
        latitude=latitude,
        longitude=longitude,
        ativo=ativo,
        created_at=now,
        updated_at=now,
    )
    db.add(municipio)
    db.commit()
    db.refresh(municipio)
    return municipio


def create_forecast_run(
    db: Session,
    *,
    provider: str = "open-meteo",
    status: str = "completed",
    requested_days: int = 7,
    target_scope: str = "all",
    target_scope_value: str | None = None,
    total_municipios_alvo: int = 0,
    started_at: datetime | None = None,
    finished_at: datetime | None = None,
    total_municipios_processados: int = 0,
    total_municipios_sucesso: int = 0,
    total_municipios_falha: int = 0,
    progress_percent: float = 0.0,
    status_message: str | None = None,
    last_heartbeat_at: datetime | None = None,
    total_registros_salvos: int = 0,
    erro: str | None = None,
) -> ForecastRun:
    now = utc_now()
    run = ForecastRun(
        provider=provider,
        started_at=started_at or now,
        finished_at=finished_at,
        status=status,
        requested_days=requested_days,
        target_scope=target_scope,
        target_scope_value=target_scope_value,
        total_municipios_alvo=total_municipios_alvo,
        total_municipios_processados=total_municipios_processados,
        total_municipios_sucesso=total_municipios_sucesso,
        total_municipios_falha=total_municipios_falha,
        progress_percent=progress_percent,
        status_message=status_message,
        last_heartbeat_at=last_heartbeat_at,
        total_registros_salvos=total_registros_salvos,
        erro=erro,
        created_at=now,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def create_weather_code_legend(
    db: Session,
    *,
    code: int,
    descricao: str,
) -> WeatherCodeLegend:
    now = utc_now()
    legend = WeatherCodeLegend(
        code=code,
        descricao=descricao,
        created_at=now,
        updated_at=now,
    )
    db.add(legend)
    db.commit()
    db.refresh(legend)
    return legend


def create_forecast(
    db: Session,
    *,
    municipio: Municipio,
    run: ForecastRun,
    forecast_date: date | None = None,
    collected_at: datetime | None = None,
    temp_min: float | None = 20.0,
    temp_max: float | None = 30.0,
    precipitation_sum_mm: float | None = 2.5,
    precipitation_probability_max: int | None = 60,
    wind_speed_max: float | None = 15.0,
    weather_code: int | None = 61,
    source_provider: str = "open-meteo",
) -> DailyForecast:
    now = utc_now()
    forecast = DailyForecast(
        municipio_id=municipio.id,
        run_id=run.id,
        forecast_date=forecast_date or (date.today() + timedelta(days=1)),
        temp_min=temp_min,
        temp_max=temp_max,
        precipitation_sum_mm=precipitation_sum_mm,
        precipitation_probability_max=precipitation_probability_max,
        wind_speed_max=wind_speed_max,
        weather_code=weather_code,
        source_provider=source_provider,
        collected_at=collected_at or now,
        created_at=now,
        updated_at=now,
    )
    db.add(forecast)
    db.commit()
    db.refresh(forecast)
    return forecast
