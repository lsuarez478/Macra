from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthenticationError, ConflictError
from app.core.security import create_token, decode_token, hash_password, verify_password
from app.models import User
from app.repositories.user import UserRepository
from app.schemas.auth import TokenPair
from app.schemas.user import UserCreate


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)

    async def register(self, data: UserCreate) -> User:
        email = data.email.lower()
        if await self.users.get_by_email(email):
            raise ConflictError("Ya existe una cuenta con ese email")

        user = User(
            email=email,
            hashed_password=hash_password(data.password),
            full_name=data.full_name,
        )
        await self.users.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        return user

    async def login(self, email: str, password: str) -> TokenPair:
        user = await self.users.get_by_email(email.lower())
        # Mismo mensaje en ambos casos para no revelar qué emails están registrados.
        if user is None or not verify_password(password, user.hashed_password):
            raise AuthenticationError("Email o contraseña incorrectos")
        if not user.is_active:
            raise AuthenticationError("La cuenta está desactivada")
        return self._issue_tokens(user.id)

    async def refresh(self, refresh_token: str) -> TokenPair:
        user_id = decode_token(refresh_token, expected_type="refresh")
        user = await self.users.get(user_id)
        if user is None or not user.is_active:
            raise AuthenticationError("Usuario no válido")
        return self._issue_tokens(user.id)

    async def get_active_user(self, access_token: str) -> User:
        user_id = decode_token(access_token, expected_type="access")
        user = await self.users.get(user_id)
        if user is None or not user.is_active:
            raise AuthenticationError("Usuario no válido")
        return user

    @staticmethod
    def _issue_tokens(user_id: int) -> TokenPair:
        return TokenPair(
            access_token=create_token(user_id, "access"),
            refresh_token=create_token(user_id, "refresh"),
        )
