from collections import defaultdict

from app.core.config import get_settings
from app.core.exceptions import ResourceNotFoundError, ValidationError
from app.repositories.forecast_repository import ForecastRepository
from app.repositories.municipio_repository import MunicipioRepository
from app.schemas.forecast import ForecastCityResultResponse


class ForecastService:
    def __init__(
        self,
        forecast_repository: ForecastRepository,
        municipio_repository: MunicipioRepository,
    ) -> None:
        self.forecast_repository = forecast_repository
        self.municipio_repository = municipio_repository
        self.settings = get_settings()

    def get_forecast_by_ibge(self, codigo_ibge: str, days: int):
        days = self._normalize_days(days)
        municipio = self.municipio_repository.get_by_codigo_ibge(codigo_ibge)
        if not municipio:
            raise ResourceNotFoundError("Municipio nao encontrado para o codigo IBGE informado.")
        return self.forecast_repository.list_by_municipio(municipio.id, days)

    def get_latest_by_ibge(self, codigo_ibge: str, days: int):
        days = self._normalize_days(days)
        municipio = self.municipio_repository.get_by_codigo_ibge(codigo_ibge)
        if not municipio:
            raise ResourceNotFoundError("Municipio nao encontrado para o codigo IBGE informado.")
        return self.forecast_repository.latest_snapshot_by_municipio(municipio.id, days)

    def search_by_city(self, nome: str, uf: str | None, days: int):
        if not nome.strip():
            raise ValidationError("O parametro 'nome' deve ser informado.")
        if uf and len(uf) != 2:
            raise ValidationError("UF invalida. Informe a sigla com 2 caracteres.")
        days = self._normalize_days(days)
        records = self.forecast_repository.search_by_city(nome=nome, uf=uf, days=days)
        grouped: dict[str, list] = defaultdict(list)
        for record in records:
            grouped[record.municipio.codigo_ibge].append(record)
        return [
            ForecastCityResultResponse(
                municipio=items[0].municipio,
                collected_at=items[0].collected_at if items else None,
                source_provider=items[0].source_provider if items else None,
                total_registros=len(items),
                forecasts=items,
            )
            for items in grouped.values()
        ]

    def list_by_uf(self, uf: str, page: int, page_size: int):
        if len(uf) != 2:
            raise ValidationError("UF invalida. Informe a sigla com 2 caracteres.")
        return self.forecast_repository.list_by_uf(
            uf=uf,
            page=page,
            page_size=page_size,
            days=self.settings.public_forecast_days_max,
        )

    def _normalize_days(self, days: int) -> int:
        if days < 1:
            raise ValidationError("O parametro 'dias' deve ser maior que zero.")
        if days > self.settings.public_forecast_days_max:
            raise ValidationError(
                f"O parametro 'dias' nao pode ser maior que {self.settings.public_forecast_days_max}."
            )
        return days
