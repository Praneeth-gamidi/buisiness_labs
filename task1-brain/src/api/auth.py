from fastapi import Header, HTTPException, status

from config import settings


async def verify_api_key(x_api_key: str | None = Header(default=None)) -> None:
    """Verify X-API-Key when provided or when strict API key auth is enabled."""
    if x_api_key is not None and x_api_key != settings.app.brain_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
        )
    if settings.app.require_api_key and not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-API-Key header",
        )
