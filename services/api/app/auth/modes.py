"""Which identity method applies to a context, given its setting and the environment."""

from app.settings import ApiEnvironment, ApiSettings


def effective_auth_mode(settings: ApiSettings, configured: str | None) -> str | None:
    """'demo', 'oidc', or None when nothing is configured in production (refuse everything)."""
    if configured is not None:
        return configured
    return None if settings.environment is ApiEnvironment.PRODUCTION else "demo"
