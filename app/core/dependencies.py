"""
FastAPI dependencies
"""

from typing import Optional, List, Callable
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from jose import JWTError

from app.core.database import get_db
from app.core.security import decode_token
from app.core.rbac import check_permission, check_any_permission, check_all_permissions
from app.core.permissions import Permission
from app.models.user import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Get current authenticated user"""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    payload = decode_token(token)
    if payload is None:
        raise credentials_exception

    token_type = payload.get("type")
    if token_type != "access":
        raise credentials_exception

    user_id_str: str = payload.get("sub")
    if user_id_str is None:
        raise credentials_exception
    
    # Convert string user_id back to int for database query
    try:
        user_id: int = int(user_id_str)
    except (ValueError, TypeError):
        raise credentials_exception

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise credentials_exception

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )

    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Get current active user"""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )
    return current_user


async def get_current_admin_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Get current admin user (legacy - use require_permission instead)"""
    if not current_user.is_superuser and current_user.role.value != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions",
        )
    return current_user


def require_permission(permission: Permission):
    """
    Dependency factory to require a specific permission
    
    Usage:
        @router.get("/endpoint")
        def my_endpoint(
            current_user: User = Depends(require_permission(Permission.JOB_CREATE)),
            db: Session = Depends(get_db)
        ):
            ...
    """
    async def permission_checker(
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db),
    ) -> User:
        check_permission(current_user, permission, db)
        return current_user
    
    return permission_checker


def require_any_permission(permissions: List[Permission]):
    """
    Dependency factory to require any of the specified permissions
    
    Usage:
        @router.get("/endpoint")
        def my_endpoint(
            current_user: User = Depends(require_any_permission([
                Permission.JOB_READ,
                Permission.JOB_VIEW_ALL
            ])),
            db: Session = Depends(get_db)
        ):
            ...
    """
    async def permission_checker(
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db),
    ) -> User:
        check_any_permission(current_user, permissions, db)
        return current_user
    
    return permission_checker


def require_all_permissions(permissions: List[Permission]):
    """
    Dependency factory to require all of the specified permissions
    
    Usage:
        @router.delete("/endpoint")
        def my_endpoint(
            current_user: User = Depends(require_all_permissions([
                Permission.JOB_DELETE,
                Permission.JOB_VIEW_ALL
            ])),
            db: Session = Depends(get_db)
        ):
            ...
    """
    async def permission_checker(
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db),
    ) -> User:
        check_all_permissions(current_user, permissions, db)
        return current_user
    
    return permission_checker

