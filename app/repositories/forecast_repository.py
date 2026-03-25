from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import Select, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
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
        current_date = self._get_local_today()
        end_date = self._get_window_end(current_date=current_date, days=days)
        stmt = (
            select(DailyForecast)
            .options(selectinload(DailyForecast.municipio))
            .where(
                DailyForecast.municipio_id == municipio_id,
                DailyForecast.forecast_date >= current_date,
                DailyForecast.forecast_date < end_date,
            )
            .order_by(DailyForecast.forecast_date.asc())
        )
        return self.db.scalars(stmt).all()

    def latest_snapshot_by_municipio(self, municipio_id: int, days: int) -> list[DailyForecast]:
        current_date = self._get_local_today()
        end_date = self._get_window_end(current_date=current_date, days=days)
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
                DailyForecast.forecast_date >= current_date,
                DailyForecast.forecast_date < end_date,
            )
            .order_by(DailyForecast.forecast_date.asc())
        )
        return self.db.scalars(stmt).all()

    def search_by_city(self, nome: str, uf: str | None, days: int) -> list[DailyForecast]:
        current_date = self._get_local_today()
        end_date = self._get_window_end(current_date=current_date, days=days)
        stmt: Select[tuple[DailyForecast]] = (
            select(DailyForecast)
            .join(Municipio, Municipio.id == DailyForecast.municipio_id)
            .options(selectinload(DailyForecast.municipio))
            .where(
                Municipio.nome.ilike(f"%{nome}%"),
                DailyForecast.forecast_date >= current_date,
                DailyForecast.forecast_date < end_date,
            )
            .order_by(Municipio.nome.asc(), DailyForecast.forecast_date.asc())
        )
        if uf:
            stmt = stmt.where(Municipio.uf == uf.upper())
        return self.db.scalars(stmt.limit(max(days * 20, days))).all()

    def list_by_uf(self, uf: str, page: int, page_size: int, days: int) -> tuple[list[DailyForecast], int]:
        current_date = self._get_local_today()
        end_date = self._get_window_end(current_date=current_date, days=days)
        base_stmt = (
            select(DailyForecast)
            .join(Municipio, Municipio.id == DailyForecast.municipio_id)
            .options(selectinload(DailyForecast.municipio))
            .where(
                Municipio.uf == uf.upper(),
                DailyForecast.forecast_date >= current_date,
                DailyForecast.forecast_date < end_date,
            )
        )
        count_stmt = (
            select(func.count(DailyForecast.id))
            .join(Municipio, Municipio.id == DailyForecast.municipio_id)
            .where(
                Municipio.uf == uf.upper(),
                DailyForecast.forecast_date >= current_date,
                DailyForecast.forecast_date < end_date,
            )
        )
        stmt = base_stmt.order_by(Municipio.nome.asc(), DailyForecast.forecast_date.asc())
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        return self.db.scalars(stmt).all(), self.db.scalar(count_stmt) or 0

    def delete_expired(self, retention_days: int = 0) -> int:
        cutoff_date = self.get_cleanup_cutoff_date(retention_days=retention_days)
        stmt = delete(DailyForecast).where(DailyForecast.forecast_date < cutoff_date)
        result = self.db.execute(stmt)
        return result.rowcount or 0

    @staticmethod
    def get_cleanup_cutoff_date(*, retention_days: int, current_date: date | None = None) -> date:
        reference_date = current_date or date.today()
        if retention_days == 0:
            return reference_date
        return date.fromordinal(reference_date.toordinal() - retention_days)

    def count_expired(self, *, retention_days: int = 0, current_date: date | None = None) -> int:
        cutoff_date = self.get_cleanup_cutoff_date(
            retention_days=retention_days,
            current_date=current_date,
        )
        stmt = select(func.count(DailyForecast.id)).where(DailyForecast.forecast_date < cutoff_date)
        return self.db.scalar(stmt) or 0

    def get_date_bounds(self) -> tuple[date | None, date | None]:
        stmt = select(
            func.min(DailyForecast.forecast_date),
            func.max(DailyForecast.forecast_date),
        )
        result = self.db.execute(stmt).one()
        return result[0], result[1]

    @staticmethod
    def _get_local_today() -> date:
        settings = get_settings()
        return datetime.now(ZoneInfo(settings.ingestion_timezone)).date()

    @staticmethod
    def _get_window_end(*, current_date: date, days: int) -> date:
        return current_date + timedelta(days=days)
