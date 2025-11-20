"""
Permission and Role management endpoints
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_active_user, require_permission
from app.core.permissions import Permission
from app.models.user import User
from app.schemas.permission import (
    PermissionResponse,
    PermissionList,
    RoleCreate,
    RoleUpdate,
    RoleResponse,
    RoleList,
    UserRoleAssign,
    UserRoleResponse,
)
from app.services.permission_service import PermissionService, RoleService

router = APIRouter()


# Permission endpoints
@router.get("/permissions", response_model=PermissionList)
def list_permissions(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    current_user: User = Depends(require_permission(Permission.PERMISSION_LIST)),
    db: Session = Depends(get_db),
):
    """List all permissions (admin only)"""
    from app.models.permission import Permission as PermissionModel
    permissions = PermissionService.list_permissions(db, skip=(page - 1) * size, limit=size)
    total = db.query(PermissionModel).count()
    
    return {
        "items": permissions,
        "total": total,
    }


@router.get("/permissions/{permission_id}", response_model=PermissionResponse)
def get_permission(
    permission_id: int,
    current_user: User = Depends(require_permission(Permission.PERMISSION_VIEW)),
    db: Session = Depends(get_db),
):
    """Get a specific permission (admin only)"""
    permission = PermissionService.get_permission(db, permission_id)
    if not permission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Permission not found",
        )
    return permission


# Role endpoints
@router.post("/roles", response_model=RoleResponse, status_code=status.HTTP_201_CREATED)
def create_role(
    role_data: RoleCreate,
    current_user: User = Depends(require_permission(Permission.ROLE_CREATE)),
    db: Session = Depends(get_db),
):
    """Create a new role (admin only)"""
    # Check if role with same name exists
    existing_role = RoleService.get_role_by_name(db, role_data.name)
    if existing_role:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Role with this name already exists",
        )
    
    role = RoleService.create_role(db, role_data)
    return role


@router.get("/roles", response_model=RoleList)
def list_roles(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    current_user: User = Depends(require_permission(Permission.ROLE_LIST)),
    db: Session = Depends(get_db),
):
    """List all roles (admin only)"""
    from app.models.permission import Role as RoleModel
    roles = RoleService.list_roles(db, skip=(page - 1) * size, limit=size)
    total = db.query(RoleModel).count()
    
    return {
        "items": roles,
        "total": total,
    }


@router.get("/roles/{role_id}", response_model=RoleResponse)
def get_role(
    role_id: int,
    current_user: User = Depends(require_permission(Permission.ROLE_READ)),
    db: Session = Depends(get_db),
):
    """Get a specific role (admin only)"""
    role = RoleService.get_role(db, role_id)
    if not role:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Role not found",
        )
    return role


@router.patch("/roles/{role_id}", response_model=RoleResponse)
def update_role(
    role_id: int,
    role_data: RoleUpdate,
    current_user: User = Depends(require_permission(Permission.ROLE_UPDATE)),
    db: Session = Depends(get_db),
):
    """Update a role (admin only)"""
    try:
        role = RoleService.update_role(db, role_id, role_data)
        if not role:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Role not found",
            )
        return role
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.delete("/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_role(
    role_id: int,
    current_user: User = Depends(require_permission(Permission.ROLE_DELETE)),
    db: Session = Depends(get_db),
):
    """Delete a role (admin only)"""
    try:
        success = RoleService.delete_role(db, role_id)
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Role not found",
            )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


# User role assignment endpoints
@router.post("/users/{user_id}/roles", response_model=UserRoleResponse)
def assign_roles_to_user(
    user_id: int,
    role_data: UserRoleAssign,
    current_user: User = Depends(require_permission(Permission.ROLE_ASSIGN)),
    db: Session = Depends(get_db),
):
    """Assign roles to a user (admin only)"""
    from app.models.user import User as UserModel
    user = db.query(UserModel).filter(UserModel.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    
    success = RoleService.assign_roles_to_user(db, user_id, role_data.role_ids)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to assign roles",
        )
    
    db.refresh(user)
    return {
        "user_id": user.id,
        "roles": user.roles,
    }


@router.get("/users/{user_id}/roles", response_model=UserRoleResponse)
def get_user_roles(
    user_id: int,
    current_user: User = Depends(require_permission(Permission.USER_READ)),
    db: Session = Depends(get_db),
):
    """Get roles for a user"""
    from app.models.user import User as UserModel
    user = db.query(UserModel).filter(UserModel.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    
    return {
        "user_id": user.id,
        "roles": user.roles,
    }

