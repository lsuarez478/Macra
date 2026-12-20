"""Errores de dominio.

Los services lanzan estas excepciones sin saber nada de HTTP; un único handler
en app/main.py las traduce a respuestas con el código de estado correcto.
"""


class DomainError(Exception):
    status_code: int = 400

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class NotFoundError(DomainError):
    status_code = 404


class ConflictError(DomainError):
    status_code = 409


class AuthenticationError(DomainError):
    status_code = 401


class InvalidDataError(DomainError):
    status_code = 422


class ExternalServiceError(DomainError):
    """Un servicio externo (por ejemplo Open Food Facts) falló o no respondió."""

    status_code = 503
