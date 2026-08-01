from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Dict, Any
from app.supabase_client import supabase

# FastAPI HTTPBearer scheme configuration for OpenAPI/Swagger UI integration
security_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security_scheme)
) -> Dict[str, Any]:
    """
    Reusable FastAPI dependency that extracts and validates the Supabase JWT Bearer token.
    
    Stages covered:
    - Stage 2: Validates Authorization header presence and format.
    - Stage 3: Verifies token against Supabase Auth (supabase.auth.get_user(token)).
    - Stage 4: Encapsulates auth logic into a reusable dependency.
    """
    # Stage 2 Check: Missing header, malformed scheme, or empty token
    if credentials is None or not credentials.credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Access token required"
        )

    token = credentials.credentials

    # Stage 3 Check: Verify JWT token using official Supabase SDK
    try:
        user_response = supabase.auth.get_user(token)
        
        if not user_response or not user_response.user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired token"
            )

        user = user_response.user
        
        # Return authenticated user details dictionary
        return {
            "id": getattr(user, "id", ""),
            "email": getattr(user, "email", ""),
            "created_at": str(getattr(user, "created_at", "")) if getattr(user, "created_at", None) else ""
        }

    except HTTPException:
        raise
    except Exception as exc:
        # Catch any Supabase API errors, token decoding errors, or expired session exceptions
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token"
        )
