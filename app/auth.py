from fastapi import APIRouter, HTTPException, status, Depends, Response
from typing import Dict, Any
from app.models import SignUpRequest, LoginRequest, TokenResponse, UserProfileResponse, ErrorResponse
from app.supabase_client import supabase
from app.dependencies import get_current_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/signup",
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
    description="Validates email and password, then registers a user via Supabase Auth.",
    responses={
        201: {"description": "User created successfully"},
        400: {"model": ErrorResponse, "description": "Invalid input or signup error"}
    }
)
async def signup(request_data: SignUpRequest) -> Dict[str, Any]:
    """
    Stage 1: User Signup endpoint.
    Calls supabase.auth.sign_up with provided email and password.
    Returns HTTP 201 with created user info on success, HTTP 400 on error.
    """
    try:
        response = supabase.auth.sign_up({
            "email": request_data.email,
            "password": request_data.password
        })

        if not response or not response.user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User creation failed."
            )

        user = response.user
        user_dict = {
            "id": getattr(user, "id", ""),
            "email": getattr(user, "email", ""),
            "created_at": str(getattr(user, "created_at", "")) if getattr(user, "created_at", None) else ""
        }

        return {
            "message": "User registered successfully",
            "user": user_dict
        }

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc)
        )


@router.post(
    "/login",
    status_code=status.HTTP_200_OK,
    response_model=TokenResponse,
    summary="User login",
    description="Authenticates user with email and password via Supabase Auth.",
    responses={
        200: {"model": TokenResponse, "description": "Login successful"},
        400: {"model": ErrorResponse, "description": "Missing or invalid fields"},
        401: {"model": ErrorResponse, "description": "Invalid login credentials"}
    }
)
async def login(request_data: LoginRequest) -> TokenResponse:
    """
    Stage 1: User Login endpoint.
    Calls supabase.auth.sign_in_with_password with email and password.
    Returns access_token and refresh_token on success, HTTP 401 on authentication failure.
    """
    try:
        response = supabase.auth.sign_in_with_password({
            "email": request_data.email,
            "password": request_data.password
        })

        if not response or not response.session:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid login credentials"
            )

        session = response.session
        return TokenResponse(
            access_token=session.access_token,
            refresh_token=session.refresh_token
        )

    except HTTPException:
        raise
    except Exception:
        # Standard requirement: Return 401 {"error": "Invalid login credentials"} on failure
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid login credentials"
        )


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="User logout",
    description="Protected route to log out current user and invalidate Supabase session.",
    responses={
        204: {"description": "Logged out successfully"},
        401: {"model": ErrorResponse, "description": "Unauthorized"}
    }
)
async def logout(current_user: Dict[str, Any] = Depends(get_current_user)) -> Response:
    """
    Stage 4: Logout endpoint (Protected).
    Invokes supabase.auth.sign_out() and returns HTTP 204 No Content.
    """
    try:
        supabase.auth.sign_out()
    except Exception:
        # Ignore errors during sign out if token was already invalidated
        pass

    return Response(status_code=status.HTTP_204_NO_CONTENT)
