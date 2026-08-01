from fastapi import APIRouter, Depends, status
from typing import Dict, Any
from app.models import MessageResponse, UserProfileResponse, ErrorResponse
from app.dependencies import get_current_user

# Public router
public_router = APIRouter(prefix="/public", tags=["Public Routes"])

# Protected router
protected_router = APIRouter(prefix="/protected", tags=["Protected Routes"])


@public_router.get(
    "/info",
    status_code=status.HTTP_200_OK,
    response_model=MessageResponse,
    summary="Get public info",
    description="Public route accessible by anyone without authentication."
)
async def public_info() -> MessageResponse:
    """
    Stage 2: Public endpoint returning welcome message.
    """
    return MessageResponse(message="Welcome stranger! This info is public.")


@protected_router.get(
    "/profile",
    status_code=status.HTTP_200_OK,
    response_model=UserProfileResponse,
    summary="Get protected user profile",
    description="Protected route requiring valid Bearer JWT token in Authorization header.",
    responses={
        200: {"model": UserProfileResponse, "description": "User profile data"},
        401: {"model": ErrorResponse, "description": "Access token required or invalid token"}
    }
)
async def protected_profile(
    current_user: Dict[str, Any] = Depends(get_current_user)
) -> UserProfileResponse:
    """
    Stage 2, Stage 3, Stage 4: Protected profile endpoint.
    Uses reusable get_current_user dependency.
    Returns HTTP 200 with user id, email, created_at.
    """
    return UserProfileResponse(
        id=current_user.get("id", ""),
        email=current_user.get("email"),
        created_at=current_user.get("created_at")
    )


@protected_router.get(
    "/dashboard",
    status_code=status.HTTP_200_OK,
    summary="Get protected user dashboard",
    description="Protected route utilizing the same reusable authentication dependency.",
    responses={
        200: {"description": "User dashboard metrics and data"},
        401: {"model": ErrorResponse, "description": "Access token required or invalid token"}
    }
)
async def protected_dashboard(
    current_user: Dict[str, Any] = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Stage 4: Protected dashboard endpoint.
    Uses the exact same dependency without duplicating authentication logic.
    """
    return {
        "message": f"Welcome to your dashboard, {current_user.get('email', 'User')}!",
        "user_id": current_user.get("id"),
        "status": "Active",
        "features": ["analytics", "settings", "reports"]
    }
