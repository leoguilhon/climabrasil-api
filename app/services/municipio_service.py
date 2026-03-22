from app.core.exceptions import ResourceNotFoundError
from app.repositories.municipio_repository import MunicipioRepository


class MunicipioService:
    def __init__(self, repository: MunicipioRepository) -> None:
        self.repository = repository

    def list_municipios(self, page: int, page_size: int):
        return self.repository.list(page=page, page_size=page_size)

    def get_by_codigo_ibge(self, codigo_ibge: str):
        municipio = self.repository.get_by_codigo_ibge(codigo_ibge)
        if not municipio:
            raise ResourceNotFoundError("Municipio nao encontrado para o codigo IBGE informado.")
        return municipio

    def search_by_nome(self, nome: str, uf: str | None = None, limit: int = 20):
        return self.repository.search_by_nome(nome=nome, uf=uf, limit=limit)
