"""
Role-Based Access Control (RBAC) utilities

This module provides utilities for checking permissions and managing access control.
"""

from typing import List, Set
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.user import User
from app.core.permissions import Permission as PermissionEnum


def get_user_permissions(user: User, db: Session) -> Set[str]:
    """
    Get all permissions for a user with exceptions applied.
    Formula: (Role Permissions ∪ User Grants) - User Denials

    Args:
        user: User object (with relationships loaded)
        db: Database session (kept for API compatibility, not used directly)

    Returns:
        Set of permission names (strings)
    """
    permissions = set()

    # Superusers have all permissions (cannot be denied)
    if user.is_superuser:
        return {perm.value for perm in PermissionEnum}

    # 1. Get permissions from user's roles
    for role in user.roles:
        if role.is_active:
            for permission in role.permissions:
                permissions.add(permission.name)

    # 2. Add user-specific grants (permissions granted directly to user)
    # These are permissions granted beyond what the user gets from roles
    if hasattr(user, "granted_permissions") and user.granted_permissions:
        for permission in user.granted_permissions:
            permissions.add(permission.name)

    # 3. Remove user-specific denials (permissions explicitly denied)
    # These override role permissions - even if a role grants it, denial takes precedence
    if hasattr(user, "denied_permissions") and user.denied_permissions:
        denied_permission_names = {
            permission.name for permission in user.denied_permissions
        }
        permissions = permissions - denied_permission_names

    # Legacy: If user has no roles but has the old role field, check it
    if not user.roles and user.role:
        # This is a fallback for backward compatibility
        # In production, you should migrate users to the new role system
        if user.role == "admin":
            # Still apply denials even for legacy admin
            if hasattr(user, "denied_permissions") and user.denied_permissions:
                denied_permission_names = {
                    permission.name for permission in user.denied_permissions
                }
                all_perms = {perm.value for perm in PermissionEnum}
                return all_perms - denied_permission_names
            return {perm.value for perm in PermissionEnum}

    return permissions


def user_has_permission(user: User, permission: PermissionEnum, db: Session) -> bool:
    """
    Check if a user has a specific permission

    Args:
        user: User object
        permission: Permission enum to check
        db: Database session

    Returns:
        True if user has permission, False otherwise
    """
    user_permissions = get_user_permissions(user, db)
    return permission.value in user_permissions


def user_has_any_permission(
    user: User, permissions: List[PermissionEnum], db: Session
) -> bool:
    """
    Check if a user has any of the specified permissions

    Args:
        user: User object
        permissions: List of permission enums to check
        db: Database session

    Returns:
        True if user has at least one permission, False otherwise
    """
    user_permissions = get_user_permissions(user, db)
    return any(perm.value in user_permissions for perm in permissions)


def user_has_all_permissions(
    user: User, permissions: List[PermissionEnum], db: Session
) -> bool:
    """
    Check if a user has all of the specified permissions

    Args:
        user: User object
        permissions: List of permission enums to check
        db: Database session

    Returns:
        True if user has all permissions, False otherwise
    """
    user_permissions = get_user_permissions(user, db)
    return all(perm.value in user_permissions for perm in permissions)


def check_permission(user: User, permission: PermissionEnum, db: Session) -> None:
    """
    Check if a user has a permission, raise HTTPException if not

    Args:
        user: User object
        permission: Permission enum to check
        db: Database session

    Raises:
        HTTPException: If user doesn't have the permission
    """
    if not user_has_permission(user, permission, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Permission denied: {permission.value}",
        )


def check_any_permission(
    user: User, permissions: List[PermissionEnum], db: Session
) -> None:
    """
    Check if a user has any of the specified permissions, raise HTTPException if not

    Args:
        user: User object
        permissions: List of permission enums to check
        db: Database session

    Raises:
        HTTPException: If user doesn't have any of the permissions
    """
    if not user_has_any_permission(user, permissions, db):
        permission_names = ", ".join([p.value for p in permissions])
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Permission denied: Requires one of [{permission_names}]",
        )


def check_all_permissions(
    user: User, permissions: List[PermissionEnum], db: Session
) -> None:
    """
    Check if a user has all of the specified permissions, raise HTTPException if not

    Args:
        user: User object
        permissions: List of permission enums to check
        db: Database session

    Raises:
        HTTPException: If user doesn't have all permissions
    """
    if not user_has_all_permissions(user, permissions, db):
        permission_names = ", ".join([p.value for p in permissions])
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Permission denied: Requires all of [{permission_names}]",
        )


def get_user_roles(user: User) -> List[str]:
    """
    Get list of role names for a user

    Args:
        user: User object

    Returns:
        List of role names
    """
    return [role.name for role in user.roles if role.is_active]


def user_has_role(user: User, role_name: str) -> bool:
    """
    Check if a user has a specific role

    Args:
        user: User object
        role_name: Name of the role to check

    Returns:
        True if user has the role, False otherwise
    """
    return any(role.name == role_name and role.is_active for role in user.roles)
