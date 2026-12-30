"""Authentication service handling registration, login, and JWT issuance."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password, verify_password
from app.repositories.tenant_repo import TenantRepository
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse


class AuthService:
    """Business logic for tenant registration and authentication."""

    def __init__(self, tenant_repo: TenantRepository) -> None:
        self._repo = tenant_repo

    async def register(self, session: AsyncSession, payload: RegisterRequest) -> TokenResponse:
        existing = await self._repo.get_by_email(session, payload.email)
        if existing is not None:
            raise ValueError("An account with this email already exists.")
        password_hash = hash_password(payload.password)
        tenant = await self._repo.create(
            session=session,
            email=payload.email,
            password_hash=password_hash,
            default_role=payload.default_role,
        )
        roles = ["user", tenant.default_role] if tenant.default_role != "user" else ["user"]
        token = create_access_token(str(tenant.id), tenant.email, roles)
        return TokenResponse(
            access_token=token,
            tenant_id=tenant.id,
            email=tenant.email,
            roles=sorted(set(roles)),
        )

    async def login(self, session: AsyncSession, payload: LoginRequest) -> TokenResponse:
        tenant = await self._repo.get_by_email(session, payload.email)
        if tenant is None or not verify_password(payload.password, tenant.password_hash):
            raise PermissionError("Invalid email or password.")
        roles = ["user", tenant.default_role] if tenant.default_role != "user" else ["user"]
        token = create_access_token(str(tenant.id), tenant.email, roles)
        return TokenResponse(
            access_token=token,
            tenant_id=tenant.id,
            email=tenant.email,
            roles=sorted(set(roles)),
        )
