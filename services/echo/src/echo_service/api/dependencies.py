"""FastAPI dependencies. Values live on app.state so tests can build an app with any settings."""

from typing import Annotated

from fastapi import Depends, Request

from echo_service.core.config import Settings
from echo_service.core.identity import ServiceIdentity


def get_app_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_identity(request: Request) -> ServiceIdentity:
    identity: ServiceIdentity = request.app.state.identity
    return identity


SettingsDep = Annotated[Settings, Depends(get_app_settings)]
IdentityDep = Annotated[ServiceIdentity, Depends(get_identity)]
