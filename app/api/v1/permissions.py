"""
Permission and Role management endpoints
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, Body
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
    UserPermissionGrantResponse,
    UserPermissionDenialResponse,
    UserPermissionRevokeResponse,
    UserPermissionsResponse,
    PermissionDenialRequest,
)
from app.services.permission_service import PermissionService, RoleService, UserPermissionService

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


# User Permission Management Endpoints
@router.get("/me/permissions", response_model=List[str])
def get_my_permissions(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Get current user's permissions (for frontend UI)"""
    from app.core.rbac import get_user_permissions
    permissions = get_user_permissions(current_user, db)
    return list(permissions)


@router.get("/users/{user_id}/permissions", response_model=UserPermissionsResponse)
def get_user_permissions(
    user_id: int,
    current_user: User = Depends(require_permission(Permission.USER_READ)),
    db: Session = Depends(get_db),
):
    """Get all permissions for a user (roles, grants, denials, and effective permissions)"""
    from app.models.user import User as UserModel
    from app.core.rbac import get_user_permissions as get_effective_permissions
    
    user = db.query(UserModel).filter(UserModel.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    
    # Get effective permissions
    effective_perms = get_effective_permissions(user, db)
    
    # Get granted and denied permissions
    granted = UserPermissionService.get_user_granted_permissions(db, user_id)
    denied = UserPermissionService.get_user_denied_permissions(db, user_id)
    
    return {
        "user_id": user.id,
        "roles": user.roles,
        "granted_permissions": granted,
        "denied_permissions": denied,
        "effective_permissions": list(effective_perms),
    }


@router.post("/users/{user_id}/permissions/{permission_id}/grant", response_model=UserPermissionGrantResponse)
def grant_permission_to_user(
    user_id: int,
    permission_id: int,
    current_user: User = Depends(require_permission(Permission.USER_MANAGE_ROLES)),
    db: Session = Depends(get_db),
):
    """Grant a specific permission to a user (beyond their roles)"""
    from app.models.user import User as UserModel
    from app.models.permission import Permission as PermissionModel
    
    user = db.query(UserModel).filter(UserModel.id == user_id).first()
    permission = db.query(PermissionModel).filter(PermissionModel.id == permission_id).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    
    if not permission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Permission not found",
        )
    
    success = UserPermissionService.grant_permission_to_user(db, user_id, permission_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to grant permission",
        )
    
    return {
        "user_id": user_id,
        "permission_id": permission_id,
        "permission_name": permission.name,
        "message": "Permission granted successfully",
    }


@router.post("/users/{user_id}/permissions/{permission_id}/deny", response_model=UserPermissionDenialResponse)
def deny_permission_from_user(
    user_id: int,
    permission_id: int,
    denial_data: Optional[PermissionDenialRequest] = Body(None),
    current_user: User = Depends(require_permission(Permission.USER_MANAGE_ROLES)),
    db: Session = Depends(get_db),
):
    """Deny a specific permission from a user (even if they have it via role)"""
    from app.models.user import User as UserModel
    from app.models.permission import Permission as PermissionModel
    
    user = db.query(UserModel).filter(UserModel.id == user_id).first()
    permission = db.query(PermissionModel).filter(PermissionModel.id == permission_id).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    
    if not permission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Permission not found",
        )
    
    if user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot deny permissions from superusers",
        )
    
    reason = denial_data.reason if denial_data else None
    try:
        success = UserPermissionService.deny_permission_from_user(db, user_id, permission_id, reason)
        if not success:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to deny permission",
            )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    
    return {
        "user_id": user_id,
        "permission_id": permission_id,
        "permission_name": permission.name,
        "reason": reason,
        "message": "Permission denied successfully",
    }


@router.delete("/users/{user_id}/permissions/{permission_id}/grant", response_model=UserPermissionRevokeResponse)
def revoke_permission_grant(
    user_id: int,
    permission_id: int,
    current_user: User = Depends(require_permission(Permission.USER_MANAGE_ROLES)),
    db: Session = Depends(get_db),
):
    """Remove a permission grant from a user"""
    from app.models.user import User as UserModel
    from app.models.permission import Permission as PermissionModel
    
    user = db.query(UserModel).filter(UserModel.id == user_id).first()
    permission = db.query(PermissionModel).filter(PermissionModel.id == permission_id).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    
    if not permission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Permission not found",
        )
    
    success = UserPermissionService.revoke_permission_grant(db, user_id, permission_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Permission grant not found",
        )
    
    return {
        "user_id": user_id,
        "permission_id": permission_id,
        "permission_name": permission.name,
        "message": "Permission grant revoked successfully",
    }


@router.delete("/users/{user_id}/permissions/{permission_id}/deny", response_model=UserPermissionRevokeResponse)
def revoke_permission_denial(
    user_id: int,
    permission_id: int,
    current_user: User = Depends(require_permission(Permission.USER_MANAGE_ROLES)),
    db: Session = Depends(get_db),
):
    """Remove a permission denial from a user (restore permission if they have it via role)"""
    from app.models.user import User as UserModel
    from app.models.permission import Permission as PermissionModel
    
    user = db.query(UserModel).filter(UserModel.id == user_id).first()
    permission = db.query(PermissionModel).filter(PermissionModel.id == permission_id).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    
    if not permission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Permission not found",
        )
    
    success = UserPermissionService.revoke_permission_denial(db, user_id, permission_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Permission denial not found",
        )
    
    return {
        "user_id": user_id,
        "permission_id": permission_id,
        "permission_name": permission.name,
        "message": "Permission denial revoked successfully",
    }

