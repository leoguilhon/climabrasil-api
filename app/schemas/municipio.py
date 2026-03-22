from datetime import datetime

from pydantic import Field

from app.schemas.common import ORMModel


class MunicipioBase(ORMModel):
    codigo_ibge: str = Field(..., examples=["3304557"], description="Codigo IBGE do municipio.")
    nome: str = Field(..., examples=["Rio de Janeiro"])
    uf: str = Field(..., examples=["RJ"], description="Sigla da unidade federativa.")
    latitude: float = Field(..., examples=[-22.9068])
    longitude: float = Field(..., examples=[-43.1729])
    ativo: bool = Field(..., examples=[True], description="Indica se o municipio participa da ingestao.")


class MunicipioResponse(MunicipioBase):
    id: int
    created_at: datetime
    updated_at: datetime
