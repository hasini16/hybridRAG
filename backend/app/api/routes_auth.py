"""Authentication endpoints: register and login."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_auth_service, get_current_tenant, get_db
from app.schemas.auth import LoginRequest, RegisterRequest, TenantContext, TokenResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register_tenant(
    payload: RegisterRequest,
    session: AsyncSession = Depends(get_db),
    service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    """Register a new tenant account and issue a JWT bearer token."""
    try:
        return await service.register(session, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.post("/login", response_model=TokenResponse)
async def login_tenant(
    payload: LoginRequest,
    session: AsyncSession = Depends(get_db),
    service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    """Authenticate an existing tenant account and issue a JWT bearer token."""
    try:
        return await service.login(session, payload)
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc


@router.get("/me", response_model=TenantContext)
async def get_me(tenant: TenantContext = Depends(get_current_tenant)) -> TenantContext:
    """Return the authenticated tenant identity and effective RBAC roles."""
    return tenant
