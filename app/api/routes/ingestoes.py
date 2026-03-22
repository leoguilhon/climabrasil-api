from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse

from app.api.dependencies import get_ingestion_service, require_internal_api_key
from app.schemas.forecast import (
    IngestionRunDetailResponse,
    IngestionRunResponse,
    IngestionRunSummaryResponse,
)
from app.services.ingestion_service import IngestionService

router = APIRouter(prefix="/ingestoes", tags=["Administracao"])


@router.post("/executar", response_model=IngestionRunResponse)
def run_ingestion(
    dias: int = Query(default=7, ge=1, le=14),
    todos: bool = Query(
        default=False,
        description="Quando true, executa a ingestao para todos os municipios do Brasil.",
    ),
    codigo_ibge: str | None = Query(default=None),
    limit: int | None = Query(default=None, ge=1, le=500),
    uf: str | None = Query(default=None, min_length=2, max_length=2),
    _: None = Depends(require_internal_api_key),
    service: IngestionService = Depends(get_ingestion_service),
):
    if todos and any(value is not None for value in (codigo_ibge, limit, uf)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O parametro 'todos=true' nao pode ser combinado com codigo_ibge, limit ou uf.",
        )

    result = service.execute(days=dias, codigo_ibge=codigo_ibge, limit=limit, uf=uf)
    return IngestionRunResponse(
        run=result.run,
        municipios_processados=result.municipios_processados,
        municipios_sucesso=result.municipios_sucesso,
        municipios_falha=result.municipios_falha,
        registros_salvos=result.registros_salvos,
    )


@router.get("/runs", response_model=list[IngestionRunSummaryResponse])
def list_recent_runs(
    limit: int = Query(default=10, ge=1, le=50),
    _: None = Depends(require_internal_api_key),
    service: IngestionService = Depends(get_ingestion_service),
):
    runs = service.list_recent_runs(limit=limit)
    return [
        IngestionRunSummaryResponse(
            run=run,
            total_falhas_estruturadas=len(run.failures),
            falhas_pendentes=sum(1 for failure in run.failures if not failure.resolved),
        )
        for run in runs
    ]


@router.get(
    "/runs/{run_id}",
    response_model=IngestionRunDetailResponse,
    responses={404: {"content": {"application/json": {}}}},
)
def get_run_details(
    run_id: int,
    _: None = Depends(require_internal_api_key),
    service: IngestionService = Depends(get_ingestion_service),
):
    run = service.get_run_details(run_id)
    if not run:
        return JSONResponse(status_code=404, content={"detail": "Run nao encontrada."})
    return IngestionRunDetailResponse(
        run=run,
        failures=run.failures,
        total_falhas_estruturadas=len(run.failures),
        falhas_pendentes=sum(1 for failure in run.failures if not failure.resolved),
    )
