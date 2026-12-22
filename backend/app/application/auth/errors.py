from app.core.errors import AppError


class AuthError(AppError):
    """A safe, stable auth error that never exposes internal details."""

    def __init__(
        self,
        *,
        code: str,
        detail: str,
        status_code: int = 401,
        title: str = "Authentication failed",
    ) -> None:
        super().__init__(
            code=code,
            title=title,
            detail=detail,
            status_code=status_code,
        )
