from fastapi import APIRouter, Depends, Query

from app.api.dependencies import get_municipio_service
from app.schemas.common import ErrorResponse, PaginatedResponse, ValidationErrorResponse
from app.schemas.municipio import MunicipioResponse
from app.services.municipio_service import MunicipioService

router = APIRouter(prefix="/municipios", tags=["Municipios"])


@router.get(
    "",
    response_model=PaginatedResponse[MunicipioResponse],
    summary="Lista municipios ativos",
    description="Retorna municipios ativos com paginacao amigavel para frontend e integracoes.",
    responses={
        400: {"model": ErrorResponse},
        422: {"model": ValidationErrorResponse},
    },
)
def list_municipios(
    page: int = Query(default=1, ge=1, description="Numero da pagina.", examples=[1]),
    page_size: int = Query(
        default=20,
        ge=1,
        le=100,
        description="Quantidade de itens por pagina.",
        examples=[20],
    ),
    service: MunicipioService = Depends(get_municipio_service),
):
    items, total = service.list_municipios(page=page, page_size=page_size)
    return PaginatedResponse[MunicipioResponse].create(items=items, total=total, page=page, page_size=page_size)


@router.get(
    "/buscar",
    response_model=list[MunicipioResponse],
    summary="Busca municipios por nome",
    description=(
        "Busca municipios ativos por nome parcial. Quando nao houver resultado, retorna lista vazia."
    ),
    responses={
        400: {"model": ErrorResponse},
        422: {"model": ValidationErrorResponse},
    },
)
def search_municipios(
    nome: str = Query(..., min_length=2, description="Nome parcial do municipio.", examples=["Rio"]),
    uf: str | None = Query(
        default=None,
        min_length=2,
        max_length=2,
        description="Filtra por UF quando informado.",
        examples=["RJ"],
    ),
    limit: int = Query(default=20, ge=1, le=50, description="Limita a quantidade de sugestoes.", examples=[10]),
    service: MunicipioService = Depends(get_municipio_service),
):
    return service.search_by_nome(nome=nome, uf=uf, limit=limit)


@router.get(
    "/{codigo_ibge}",
    response_model=MunicipioResponse,
    summary="Detalha um municipio por codigo IBGE",
    description="Retorna os dados de um municipio especifico a partir do codigo IBGE.",
    responses={
        404: {"model": ErrorResponse},
        422: {"model": ValidationErrorResponse},
    },
)
def get_municipio_by_ibge(
    codigo_ibge: str,
    service: MunicipioService = Depends(get_municipio_service),
):
    return service.get_by_codigo_ibge(codigo_ibge)
