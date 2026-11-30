"""Entry point: ``python -m app`` serves the API with Uvicorn."""

import uvicorn

from app.core.config import get_settings


def main() -> None:
    """Run the server on $PORT (Cloud Run sets it; default 8080)."""
    settings = get_settings()
    uvicorn.run(
        "app.main:create_app",
        factory=True,
        host="0.0.0.0",  # noqa: S104 - container networking
        port=settings.PORT,
        log_level=settings.LOG_LEVEL.lower(),
        access_log=False,
        proxy_headers=True,
    )


if __name__ == "__main__":
    main()
