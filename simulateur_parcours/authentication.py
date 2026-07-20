"""JWT authentication with local identity projection.

For NEW API endpoints of this service: verifies RS256 tokens from
smarthr360-auth, then returns a LOCAL CustomUser row whose primary key
mirrors the auth user id (created lazily from claims). Existing model
ForeignKeys to CustomUser therefore keep working while identity
ownership stays with the auth service.
"""

from __future__ import annotations

from smarthr360_jwt_auth.authentication import JWTAuthentication

# Map platform roles (auth service) -> legacy local roles
ROLE_MAP = {
    "ADMIN": "superadmin",
    "HR": "rh",
    "MANAGER": "manager",
    "EMPLOYEE": "collaborateur",
}


class ProjectedUserJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        result = super().authenticate(request)
        if result is None:
            return None
        token_user, token = result

        from .models import CustomUser  # local projection

        local_role = ROLE_MAP.get(token_user.role, "collaborateur")
        user, created = CustomUser.objects.get_or_create(
            id=token_user.id,
            defaults={
                "username": token_user.username or f"user-{token_user.id}",
                "email": token_user.email,
                "role": local_role,
            },
        )
        # Refresh the projection when claims changed
        updates = []
        if token_user.email and user.email != token_user.email:
            user.email = token_user.email
            updates.append("email")
        if user.role != local_role:
            user.role = local_role
            updates.append("role")
        if updates:
            user.save(update_fields=updates)

        if created:
            user.set_unusable_password()

        # Keep the ORIGINAL platform claims available on the projected
        # user: local `role` uses legacy lowercase values ('rh', ...),
        # so platform-level checks must use these attributes instead.
        user.platform_role = token_user.role
        user.platform_claims = token_user.payload

        return (user, token)


def has_platform_hr_access(user) -> bool:
    """HR/Admin check for projected users (platform claims, not the
    legacy local role field)."""
    role = getattr(user, "platform_role", None)
    return bool(
        getattr(user, "is_superuser", False)
        or role in ("HR", "ADMIN")
        # fallback for session-authenticated legacy users
        or getattr(user, "role", None) in ("rh", "superadmin")
    )


def has_platform_manager_access(user) -> bool:
    role = getattr(user, "platform_role", None)
    return has_platform_hr_access(user) or role == "MANAGER" or getattr(user, "role", None) == "manager"
