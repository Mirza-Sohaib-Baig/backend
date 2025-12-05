"""
Authentication endpoints
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_active_user
from app.schemas.user import UserCreate, UserResponse, UserLogin, Token, TokenRefresh, UserWithPermissionsResponse
from app.services.auth_service import AuthService
from app.models.user import User

router = APIRouter()


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(user_data: UserCreate, db: Session = Depends(get_db)):
    """Register a new user"""
    user = AuthService.register_user(db, user_data)
    return user


@router.post("/login", response_model=Token)
def login(login_data: UserLogin, db: Session = Depends(get_db)):
    """Login and get access token"""
    user, access_token, refresh_token = AuthService.authenticate_user(db, login_data)
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
    }


@router.post("/refresh", response_model=dict)
def refresh_token(token_data: TokenRefresh):
    """Refresh access token"""
    access_token = AuthService.refresh_access_token(token_data.refresh_token)
    return {
        "access_token": access_token,
        "token_type": "bearer",
    }


@router.post("/logout")
def logout(current_user: User = Depends(get_current_active_user)):
    """Logout (client should discard tokens)"""
    return {"message": "Successfully logged out"}


@router.get("/me", response_model=UserWithPermissionsResponse)
def get_current_user_info(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Get current user information with permissions (for frontend)"""
    from app.core.rbac import get_user_permissions
    
    # Get user's effective permissions
    permissions = get_user_permissions(current_user, db)
    
    # Get role objects
    roles = [{"id": r.id, "name": r.name, "description": r.description} for r in current_user.roles if r.is_active]
    
    return {
        "id": current_user.id,
        "email": current_user.email,
        "username": current_user.username,
        "full_name": current_user.full_name,
        "is_active": current_user.is_active,
        "role": current_user.role,
        "roles": roles,
        "permissions": list(permissions),  # List of permission strings for frontend
        "created_at": current_user.created_at,
    }

