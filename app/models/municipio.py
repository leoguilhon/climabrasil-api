from sqlalchemy import Boolean, Float, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class Municipio(TimestampMixin, Base):
    __tablename__ = "municipios"
    __table_args__ = (
        Index("ix_municipios_nome_uf", "nome", "uf"),
        Index("ix_municipios_uf", "uf"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo_ibge: Mapped[str] = mapped_column(String(7), unique=True, index=True, nullable=False)
    nome: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    uf: Mapped[str] = mapped_column(String(2), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    forecasts = relationship("DailyForecast", back_populates="municipio", lazy="selectin")
