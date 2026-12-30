"""SQL-layer tenant scoping and RBAC ACL filter builders."""

from uuid import UUID

from sqlalchemy import ColumnElement

from app.db.models import ChildChunk


def build_acl_conditions(tenant_id: UUID, user_roles: list[str]) -> list[ColumnElement[bool]]:
    """Build mandatory SQL WHERE predicates enforcing tenant isolation and document RBAC."""
    effective_roles = sorted(set(user_roles))
    if not effective_roles:
        effective_roles = ["__no_role__"]
    return [
        ChildChunk.tenant_id == tenant_id,
        ChildChunk.allowed_roles.overlap(effective_roles),
    ]
