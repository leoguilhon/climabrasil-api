from math import ceil
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class APIMessage(BaseModel):
    message: str


class ErrorResponse(BaseModel):
    detail: str = Field(..., examples=["Municipio nao encontrado para o codigo IBGE informado."])
    error: str = Field(..., examples=["resource_not_found"])


class ValidationIssue(BaseModel):
    field: str = Field(..., examples=["query.dias"])
    message: str = Field(..., examples=["Input should be less than or equal to 14"])


class ValidationErrorResponse(ErrorResponse):
    errors: list[ValidationIssue] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str = Field(..., examples=["ok"])
    service: str = Field(..., examples=["ClimaBrasil API"])
    version: str = Field(..., examples=["1.0.0"])
    environment: str = Field(..., examples=["development"])


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    count: int
    total_pages: int
    has_next: bool
    has_previous: bool

    @classmethod
    def create(cls, *, items: list[T], total: int, page: int, page_size: int) -> "PaginatedResponse[T]":
        total_pages = ceil(total / page_size) if total else 0
        return cls(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            count=len(items),
            total_pages=total_pages,
            has_next=page < total_pages,
            has_previous=page > 1 and total_pages > 0,
        )


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)
