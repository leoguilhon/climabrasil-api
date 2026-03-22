import pytest

from app.core.exceptions import ResourceNotFoundError
from app.repositories.municipio_repository import MunicipioRepository
from app.services.municipio_service import MunicipioService
from tests.factories import create_municipio


def test_municipio_service_get_by_codigo_ibge_raises_when_missing(db_session) -> None:
    service = MunicipioService(MunicipioRepository(db_session))

    with pytest.raises(ResourceNotFoundError, match="Municipio nao encontrado"):
        service.get_by_codigo_ibge("0000000")


def test_municipio_service_search_by_nome_applies_uf_filter_and_limit(db_session) -> None:
    create_municipio(db_session, codigo_ibge="3304557", nome="Rio de Janeiro", uf="RJ")
    create_municipio(db_session, codigo_ibge="1200401", nome="Rio Branco", uf="AC")
    create_municipio(db_session, codigo_ibge="3303302", nome="Rio Bonito", uf="RJ", ativo=False)
    service = MunicipioService(MunicipioRepository(db_session))

    results = service.search_by_nome(nome="Rio", uf="RJ", limit=5)

    assert [item.codigo_ibge for item in results] == ["3304557"]


def test_municipio_service_list_municipios_paginates_only_active_records(db_session) -> None:
    create_municipio(db_session, codigo_ibge="3304557", nome="Rio de Janeiro", uf="RJ")
    create_municipio(db_session, codigo_ibge="3550308", nome="Sao Paulo", uf="SP")
    create_municipio(db_session, codigo_ibge="1302603", nome="Manaus", uf="AM", ativo=False)
    service = MunicipioService(MunicipioRepository(db_session))

    items, total = service.list_municipios(page=1, page_size=10)

    assert total == 2
    assert [item.codigo_ibge for item in items] == ["3304557", "3550308"]
