from fastapi import APIRouter

from app.api.routes.health import router as health_router
from app.api.routes.ingestoes import router as ingestoes_router
from app.api.routes.municipios import router as municipios_router
from app.api.routes.previsoes import router as previsoes_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(municipios_router)
api_router.include_router(previsoes_router)
api_router.include_router(ingestoes_router)
