"""Container entrypoint: `python -m echo_service`. Reads PORT, which Cloud Run sets."""

import uvicorn

from echo_service.core.config import get_settings


def main() -> None:
    settings = get_settings()
    uvicorn.run(
        "echo_service.main:create_app",
        factory=True,
        host="0.0.0.0",  # noqa: S104 - must listen on all interfaces inside a container
        port=settings.port,
        log_config=None,  # our JSON logging handles uvicorn's loggers too
        access_log=False,  # the middleware writes a richer access log
        timeout_graceful_shutdown=8,  # Cloud Run allows 10s after SIGTERM
    )


if __name__ == "__main__":
    main()
