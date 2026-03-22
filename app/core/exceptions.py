class ClimaBrasilError(Exception):
    """Base domain exception."""


class ResourceNotFoundError(ClimaBrasilError):
    """Raised when a requested resource does not exist."""


class ValidationError(ClimaBrasilError):
    """Raised when a business validation fails."""


class ProviderError(ClimaBrasilError):
    """Raised when an external provider fails."""

    def __init__(self, message: str, *, transient: bool = False) -> None:
        super().__init__(message)
        self.transient = transient
