from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import Cache
from app.db.session import get_session
from app.integrations.openfoodfacts import OpenFoodFactsClient
from app.models import User
from app.services.auth import AuthService

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

SessionDep = Annotated[AsyncSession, Depends(get_session)]


async def get_current_user(
    session: SessionDep, token: Annotated[str, Depends(oauth2_scheme)]
) -> User:
    return await AuthService(session).get_active_user(token)


CurrentUser = Annotated[User, Depends(get_current_user)]


# La cache y el cliente HTTP se crean una sola vez al iniciar la app (ver
# lifespan en main.py) y se reutilizan en todos los requests.
def get_cache(request: Request) -> Cache:
    return request.app.state.cache


def get_off_client(request: Request) -> OpenFoodFactsClient:
    return request.app.state.off_client


CacheDep = Annotated[Cache, Depends(get_cache)]
OpenFoodFactsDep = Annotated[OpenFoodFactsClient, Depends(get_off_client)]
