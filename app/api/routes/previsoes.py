from fastapi import APIRouter, Depends, Query

from app.api.dependencies import get_forecast_service
from app.schemas.common import ErrorResponse, PaginatedResponse, ValidationErrorResponse
from app.schemas.forecast import (
    DailyForecastResponse,
    ForecastCityResultResponse,
    LatestForecastResponse,
)
from app.services.forecast_service import ForecastService

router = APIRouter(prefix="/previsoes", tags=["Previsoes"])


@router.get(
    "/cidade",
    response_model=list[ForecastCityResultResponse],
    summary="Busca previsoes por cidade",
    description=(
        "Retorna previsoes agrupadas por municipio para buscas por nome de cidade. "
        "Cada item inclui metadados uteis para apps e dashboards."
    ),
    responses={
        400: {"model": ErrorResponse},
        422: {"model": ValidationErrorResponse},
    },
)
def get_forecast_by_city(
    nome: str = Query(..., min_length=2, description="Nome parcial da cidade.", examples=["Rio"]),
    uf: str | None = Query(default=None, min_length=2, max_length=2, description="Filtra por UF.", examples=["RJ"]),
    dias: int = Query(default=7, ge=1, le=14, description="Quantidade de dias desejada. Maximo publico: 14 dias.", examples=[7]),
    service: ForecastService = Depends(get_forecast_service),
):
    return service.search_by_city(nome=nome, uf=uf, days=dias)


@router.get(
    "/uf/{uf}",
    response_model=PaginatedResponse[DailyForecastResponse],
    summary="Lista previsoes por UF",
    description="Retorna previsoes futuras dos municipios de uma UF com paginacao.",
    responses={
        400: {"model": ErrorResponse},
        422: {"model": ValidationErrorResponse},
    },
)
def get_forecast_by_uf(
    uf: str,
    page: int = Query(default=1, ge=1, description="Numero da pagina.", examples=[1]),
    page_size: int = Query(default=50, ge=1, le=200, description="Itens por pagina.", examples=[50]),
    service: ForecastService = Depends(get_forecast_service),
):
    items, total = service.list_by_uf(uf=uf, page=page, page_size=page_size)
    return PaginatedResponse[DailyForecastResponse].create(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{codigo_ibge}/latest",
    response_model=LatestForecastResponse,
    summary="Retorna a ultima coleta consolidada de um municipio",
    description=(
        "Ideal para apps e dashboards que precisam da versao mais recente da previsao "
        "para um municipio especifico."
    ),
    responses={
        404: {"model": ErrorResponse},
        400: {"model": ErrorResponse},
        422: {"model": ValidationErrorResponse},
    },
)
def get_latest_forecast(
    codigo_ibge: str,
    dias: int = Query(default=7, ge=1, le=14, description="Quantidade de dias desejada. Maximo publico: 14 dias.", examples=[7]),
    service: ForecastService = Depends(get_forecast_service),
):
    records = service.get_latest_by_ibge(codigo_ibge=codigo_ibge, days=dias)
    municipio = records[0].municipio if records else service.municipio_repository.get_by_codigo_ibge(codigo_ibge)
    return LatestForecastResponse(
        municipio=municipio,
        collected_at=records[0].collected_at if records else None,
        source_provider=records[0].source_provider if records else "",
        total_registros=len(records),
        dias_solicitados=dias,
        disponivel=bool(records),
        forecasts=records,
    )


@router.get(
    "/{codigo_ibge}",
    response_model=list[DailyForecastResponse],
    summary="Lista previsoes futuras por municipio",
    description="Retorna a previsao futura de um municipio, identificada pelo codigo IBGE.",
    responses={
        404: {"model": ErrorResponse},
        400: {"model": ErrorResponse},
        422: {"model": ValidationErrorResponse},
    },
)
def get_forecast_by_ibge(
    codigo_ibge: str,
    dias: int = Query(default=7, ge=1, le=14, description="Quantidade de dias desejada. Maximo publico: 14 dias.", examples=[7]),
    service: ForecastService = Depends(get_forecast_service),
):
    return service.get_forecast_by_ibge(codigo_ibge=codigo_ibge, days=dias)


@router.get(
    "/municipio/{codigo_ibge}",
    response_model=list[DailyForecastResponse],
    include_in_schema=False,
)
def get_forecast_by_ibge_alias(
    codigo_ibge: str,
    dias: int = Query(default=7, ge=1, le=14),
    service: ForecastService = Depends(get_forecast_service),
):
    return service.get_forecast_by_ibge(codigo_ibge=codigo_ibge, days=dias)
