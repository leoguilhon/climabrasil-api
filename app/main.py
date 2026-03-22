from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.config import get_settings
from app.core.exceptions import ClimaBrasilError, ResourceNotFoundError, ValidationError
from app.core.logging import configure_logging
from app.jobs.cleanup_job import run_daily_forecast_cleanup_job
from app.jobs.ingestion_job import run_daily_ingestion_job
from app.jobs.scheduler import create_scheduler

configure_logging()
settings = get_settings()
openapi_tags = [
    {"name": "Saude", "description": "Monitoramento e disponibilidade da API."},
    {"name": "Municipios", "description": "Consulta de municipios brasileiros ativos na plataforma."},
    {
        "name": "Previsoes",
        "description": "Endpoints publicos de previsao do tempo para consumo por apps e integracoes.",
    },
    {"name": "Administracao", "description": "Operacoes internas de ingestao protegidas por API key."},
]


@asynccontextmanager
async def lifespan(_: FastAPI):
    scheduler = create_scheduler(run_daily_ingestion_job, run_daily_forecast_cleanup_job)
    if scheduler:
        scheduler.start()
    try:
        yield
    finally:
        if scheduler:
            scheduler.shutdown(wait=False)


app = FastAPI(
    title=settings.app_name,
    description=settings.app_description,
    version=settings.app_version,
    debug=settings.debug,
    lifespan=lifespan,
    openapi_tags=openapi_tags,
)
app.include_router(api_router, prefix=settings.api_prefix)


@app.exception_handler(ResourceNotFoundError)
async def handle_not_found(_: Request, exc: ResourceNotFoundError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(exc), "error": "resource_not_found"})


@app.exception_handler(ValidationError)
async def handle_validation(_: Request, exc: ValidationError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": str(exc), "error": "validation_error"})


@app.exception_handler(RequestValidationError)
async def handle_request_validation(_: Request, exc: RequestValidationError) -> JSONResponse:
    issues = [
        {
            "field": ".".join(str(part) for part in error["loc"]),
            "message": error["msg"],
        }
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={
            "detail": "Parametros invalidos.",
            "error": "request_validation_error",
            "errors": issues,
        },
    )


@app.exception_handler(ClimaBrasilError)
async def handle_domain_error(_: Request, exc: ClimaBrasilError) -> JSONResponse:
    return JSONResponse(status_code=500, content={"detail": str(exc), "error": "internal_error"})
