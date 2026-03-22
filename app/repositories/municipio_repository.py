from __future__ import annotations

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.models.municipio import Municipio


class MunicipioRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list(self, page: int, page_size: int, only_active: bool = True) -> tuple[list[Municipio], int]:
        stmt: Select[tuple[Municipio]] = select(Municipio)
        count_stmt = select(func.count(Municipio.id))

        if only_active:
            stmt = stmt.where(Municipio.ativo.is_(True))
            count_stmt = count_stmt.where(Municipio.ativo.is_(True))

        stmt = stmt.order_by(Municipio.uf, Municipio.nome).offset((page - 1) * page_size).limit(page_size)

        items = self.db.scalars(stmt).all()
        total = self.db.scalar(count_stmt) or 0
        return items, total

    def get_by_codigo_ibge(self, codigo_ibge: str) -> Municipio | None:
        stmt = select(Municipio).where(Municipio.codigo_ibge == codigo_ibge)
        return self.db.scalar(stmt)

    def search_by_nome(self, nome: str, uf: str | None = None, limit: int = 20) -> list[Municipio]:
        stmt = select(Municipio).where(Municipio.nome.ilike(f"%{nome}%"), Municipio.ativo.is_(True))
        if uf:
            stmt = stmt.where(Municipio.uf == uf.upper())
        stmt = stmt.order_by(Municipio.nome).limit(limit)
        return self.db.scalars(stmt).all()

    def list_active(self) -> list[Municipio]:
        stmt = select(Municipio).where(Municipio.ativo.is_(True)).order_by(Municipio.id)
        return self.db.scalars(stmt).all()

    def list_active_filtered(self, limit: int | None = None, uf: str | None = None) -> list[Municipio]:
        stmt = select(Municipio).where(Municipio.ativo.is_(True))
        if uf:
            stmt = stmt.where(Municipio.uf == uf.upper())
        stmt = stmt.order_by(Municipio.id)
        if limit:
            stmt = stmt.limit(limit)
        return self.db.scalars(stmt).all()

    def upsert_many(self, municipios_data: list[dict]) -> int:
        from sqlalchemy.dialects.postgresql import insert

        if not municipios_data:
            return 0

        stmt = insert(Municipio).values(municipios_data)
        stmt = stmt.on_conflict_do_update(
            index_elements=[Municipio.codigo_ibge],
            set_={
                "nome": stmt.excluded.nome,
                "uf": stmt.excluded.uf,
                "latitude": stmt.excluded.latitude,
                "longitude": stmt.excluded.longitude,
                "ativo": stmt.excluded.ativo,
                "updated_at": func.now(),
            },
        )
        self.db.execute(stmt)
        return len(municipios_data)
