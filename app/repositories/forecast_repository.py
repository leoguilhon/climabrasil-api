from datetime import date

from sqlalchemy import Select, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, selectinload

from app.models.forecast import DailyForecast
from app.models.municipio import Municipio


class ForecastRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def upsert_many(self, forecasts_data: list[dict]) -> int:
        if not forecasts_data:
            return 0

        stmt = insert(DailyForecast).values(forecasts_data)
        stmt = stmt.on_conflict_do_update(
            constraint="uq_daily_forecasts_municipio_date_provider",
            set_={
                "run_id": stmt.excluded.run_id,
                "temp_min": stmt.excluded.temp_min,
                "temp_max": stmt.excluded.temp_max,
                "precipitation_sum_mm": stmt.excluded.precipitation_sum_mm,
                "precipitation_probability_max": stmt.excluded.precipitation_probability_max,
                "wind_speed_max": stmt.excluded.wind_speed_max,
                "weather_code": stmt.excluded.weather_code,
                "collected_at": stmt.excluded.collected_at,
                "updated_at": func.now(),
            },
        )
        self.db.execute(stmt)
        return len(forecasts_data)

    def list_by_municipio(self, municipio_id: int, days: int) -> list[DailyForecast]:
        stmt = (
            select(DailyForecast)
            .options(selectinload(DailyForecast.municipio))
            .where(DailyForecast.municipio_id == municipio_id, DailyForecast.forecast_date >= date.today())
            .order_by(DailyForecast.forecast_date.asc())
            .limit(days)
        )
        return self.db.scalars(stmt).all()

    def latest_snapshot_by_municipio(self, municipio_id: int, days: int) -> list[DailyForecast]:
        subquery = (
            select(func.max(DailyForecast.collected_at))
            .where(DailyForecast.municipio_id == municipio_id)
            .scalar_subquery()
        )
        stmt = (
            select(DailyForecast)
            .options(selectinload(DailyForecast.municipio))
            .where(
                DailyForecast.municipio_id == municipio_id,
                DailyForecast.collected_at == subquery,
                DailyForecast.forecast_date >= date.today(),
            )
            .order_by(DailyForecast.forecast_date.asc())
            .limit(days)
        )
        return self.db.scalars(stmt).all()

    def search_by_city(self, nome: str, uf: str | None, days: int) -> list[DailyForecast]:
        stmt: Select[tuple[DailyForecast]] = (
            select(DailyForecast)
            .join(Municipio, Municipio.id == DailyForecast.municipio_id)
            .options(selectinload(DailyForecast.municipio))
            .where(Municipio.nome.ilike(f"%{nome}%"), DailyForecast.forecast_date >= date.today())
            .order_by(Municipio.nome.asc(), DailyForecast.forecast_date.asc())
        )
        if uf:
            stmt = stmt.where(Municipio.uf == uf.upper())
        return self.db.scalars(stmt.limit(max(days * 20, days))).all()

    def list_by_uf(self, uf: str, page: int, page_size: int) -> tuple[list[DailyForecast], int]:
        base_stmt = (
            select(DailyForecast)
            .join(Municipio, Municipio.id == DailyForecast.municipio_id)
            .options(selectinload(DailyForecast.municipio))
            .where(Municipio.uf == uf.upper(), DailyForecast.forecast_date >= date.today())
        )
        count_stmt = (
            select(func.count(DailyForecast.id))
            .join(Municipio, Municipio.id == DailyForecast.municipio_id)
            .where(Municipio.uf == uf.upper(), DailyForecast.forecast_date >= date.today())
        )
        stmt = base_stmt.order_by(Municipio.nome.asc(), DailyForecast.forecast_date.asc())
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        return self.db.scalars(stmt).all(), self.db.scalar(count_stmt) or 0

    def delete_expired(self, retention_days: int = 0) -> int:
        cutoff_date = date.today() if retention_days == 0 else date.fromordinal(date.today().toordinal() - retention_days)
        stmt = delete(DailyForecast).where(DailyForecast.forecast_date < cutoff_date)
        result = self.db.execute(stmt)
        return result.rowcount or 0
