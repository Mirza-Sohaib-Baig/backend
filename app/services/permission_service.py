"""
Service for managing permissions and roles
"""

from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.models.permission import Permission, Role
from app.models.user import User
from app.core.permissions import Permission as PermissionEnum, DEFAULT_ROLE_PERMISSIONS
from app.schemas.permission import (
    PermissionCreate,
    RoleCreate,
    RoleUpdate,
)


class PermissionService:
    """Service for managing permissions"""

    @staticmethod
    def create_permission(db: Session, permission_data: PermissionCreate) -> Permission:
        """Create a new permission"""
        permission = Permission(
            name=permission_data.name,
            description=permission_data.description,
            resource=permission_data.resource,
            action=permission_data.action,
        )
        db.add(permission)
        db.commit()
        db.refresh(permission)
        return permission

    @staticmethod
    def get_permission(db: Session, permission_id: int) -> Optional[Permission]:
        """Get a permission by ID"""
        return db.query(Permission).filter(Permission.id == permission_id).first()

    @staticmethod
    def get_permission_by_name(db: Session, name: str) -> Optional[Permission]:
        """Get a permission by name"""
        return db.query(Permission).filter(Permission.name == name).first()

    @staticmethod
    def list_permissions(db: Session, skip: int = 0, limit: int = 100) -> List[Permission]:
        """List all permissions"""
        return db.query(Permission).offset(skip).limit(limit).all()

    @staticmethod
    def initialize_permissions(db: Session) -> None:
        """Initialize all permissions from the Permission enum"""
        existing_permissions = {p.name for p in db.query(Permission).all()}
        
        for permission_enum in PermissionEnum:
            if permission_enum.value not in existing_permissions:
                # Parse resource and action from permission name (e.g., "job:create")
                parts = permission_enum.value.split(":", 1)
                resource = parts[0] if len(parts) > 0 else "unknown"
                action = parts[1] if len(parts) > 1 else "unknown"
                
                permission = Permission(
                    name=permission_enum.value,
                    resource=resource,
                    action=action,
                    description=f"{action.capitalize()} {resource}",
                )
                db.add(permission)
        
        db.commit()


class RoleService:
    """Service for managing roles"""

    @staticmethod
    def create_role(db: Session, role_data: RoleCreate) -> Role:
        """Create a new role"""
        role = Role(
            name=role_data.name,
            description=role_data.description,
            is_system=role_data.is_system,
            is_active=role_data.is_active,
        )
        
        # Add permissions if provided
        if role_data.permission_ids:
            permissions = db.query(Permission).filter(
                Permission.id.in_(role_data.permission_ids)
            ).all()
            role.permissions = permissions
        
        db.add(role)
        db.commit()
        db.refresh(role)
        return role

    @staticmethod
    def get_role(db: Session, role_id: int) -> Optional[Role]:
        """Get a role by ID"""
        return db.query(Role).filter(Role.id == role_id).first()

    @staticmethod
    def get_role_by_name(db: Session, name: str) -> Optional[Role]:
        """Get a role by name"""
        return db.query(Role).filter(Role.name == name).first()

    @staticmethod
    def list_roles(db: Session, skip: int = 0, limit: int = 100) -> List[Role]:
        """List all roles"""
        return db.query(Role).offset(skip).limit(limit).all()

    @staticmethod
    def update_role(db: Session, role_id: int, role_data: RoleUpdate) -> Optional[Role]:
        """Update a role"""
        role = db.query(Role).filter(Role.id == role_id).first()
        if not role:
            return None
        
        if role.is_system and role_data.name and role_data.name != role.name:
            raise ValueError("Cannot rename system roles")
        
        if role_data.name is not None:
            role.name = role_data.name
        if role_data.description is not None:
            role.description = role_data.description
        if role_data.is_active is not None:
            role.is_active = role_data.is_active
        
        # Update permissions if provided
        if role_data.permission_ids is not None:
            permissions = db.query(Permission).filter(
                Permission.id.in_(role_data.permission_ids)
            ).all()
            role.permissions = permissions
        
        db.commit()
        db.refresh(role)
        return role

    @staticmethod
    def delete_role(db: Session, role_id: int) -> bool:
        """Delete a role (cannot delete system roles)"""
        role = db.query(Role).filter(Role.id == role_id).first()
        if not role:
            return False
        
        if role.is_system:
            raise ValueError("Cannot delete system roles")
        
        db.delete(role)
        db.commit()
        return True

    @staticmethod
    def initialize_default_roles(db: Session) -> None:
        """Initialize default roles with their permissions"""
        # First, ensure all permissions exist
        PermissionService.initialize_permissions(db)
        
        for role_name, permission_names in DEFAULT_ROLE_PERMISSIONS.items():
            role = db.query(Role).filter(Role.name == role_name).first()
            
            if not role:
                role = Role(
                    name=role_name,
                    description=f"Default {role_name} role",
                    is_system=True,
                    is_active=True,
                )
                db.add(role)
                db.flush()  # Flush to get the role ID
            
            # Get permissions for this role
            permissions = db.query(Permission).filter(
                Permission.name.in_([p.value for p in permission_names])
            ).all()
            
            role.permissions = permissions
        
        db.commit()

    @staticmethod
    def assign_role_to_user(db: Session, user_id: int, role_id: int) -> bool:
        """Assign a role to a user"""
        user = db.query(User).filter(User.id == user_id).first()
        role = db.query(Role).filter(Role.id == role_id).first()
        
        if not user or not role:
            return False
        
        if role not in user.roles:
            user.roles.append(role)
            db.commit()
        
        return True

    @staticmethod
    def revoke_role_from_user(db: Session, user_id: int, role_id: int) -> bool:
        """Revoke a role from a user"""
        user = db.query(User).filter(User.id == user_id).first()
        role = db.query(Role).filter(Role.id == role_id).first()
        
        if not user or not role:
            return False
        
        if role in user.roles:
            user.roles.remove(role)
            db.commit()
        
        return True

    @staticmethod
    def assign_roles_to_user(db: Session, user_id: int, role_ids: List[int]) -> bool:
        """Assign multiple roles to a user"""
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return False
        
        roles = db.query(Role).filter(Role.id.in_(role_ids)).all()
        user.roles = roles
        db.commit()
        return True

    @staticmethod
    def get_user_roles(db: Session, user_id: int) -> List[Role]:
        """Get all roles for a user"""
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return []
        return user.roles


class UserPermissionService:
    """Service for managing user-specific permission grants and denials"""

    @staticmethod
    def grant_permission_to_user(db: Session, user_id: int, permission_id: int) -> bool:
        """
        Grant a specific permission to a user (beyond their roles)
        
        Args:
            db: Database session
            user_id: User ID
            permission_id: Permission ID to grant
            
        Returns:
            True if successful, False otherwise
        """
        user = db.query(User).filter(User.id == user_id).first()
        permission = db.query(Permission).filter(Permission.id == permission_id).first()
        
        if not user or not permission:
            return False
        
        # Remove from denials if it exists there (can't be both granted and denied)
        if hasattr(user, 'denied_permissions') and permission in user.denied_permissions:
            user.denied_permissions.remove(permission)
        
        # Add to grants if not already there
        if hasattr(user, 'granted_permissions') and permission not in user.granted_permissions:
            user.granted_permissions.append(permission)
        
        db.commit()
        return True

    @staticmethod
    def deny_permission_from_user(db: Session, user_id: int, permission_id: int, reason: Optional[str] = None) -> bool:
        """
        Deny a specific permission from a user (even if they have it via role)
        
        Args:
            db: Database session
            user_id: User ID
            permission_id: Permission ID to deny
            reason: Optional reason for denial
            
        Returns:
            True if successful, False otherwise
        """
        from app.models.permission import user_permission_denial
        
        user = db.query(User).filter(User.id == user_id).first()
        permission = db.query(Permission).filter(Permission.id == permission_id).first()
        
        if not user or not permission:
            return False
        
        # Cannot deny permissions from superusers
        if user.is_superuser:
            raise ValueError("Cannot deny permissions from superusers")
        
        # Remove from grants if it exists there (can't be both granted and denied)
        if hasattr(user, 'granted_permissions') and permission in user.granted_permissions:
            user.granted_permissions.remove(permission)
        
        # Add to denials if not already there
        if hasattr(user, 'denied_permissions') and permission not in user.denied_permissions:
            user.denied_permissions.append(permission)
            # Update reason if provided
            if reason:
                # Note: We need to update the association table directly for the reason field
                # SQLAlchemy doesn't easily support updating association table fields
                # We'll handle this in the API layer if needed
                pass
        
        db.commit()
        return True

    @staticmethod
    def revoke_permission_grant(db: Session, user_id: int, permission_id: int) -> bool:
        """
        Remove a permission grant from a user
        
        Args:
            db: Database session
            user_id: User ID
            permission_id: Permission ID to revoke grant for
            
        Returns:
            True if successful, False otherwise
        """
        user = db.query(User).filter(User.id == user_id).first()
        permission = db.query(Permission).filter(Permission.id == permission_id).first()
        
        if not user or not permission:
            return False
        
        if hasattr(user, 'granted_permissions') and permission in user.granted_permissions:
            user.granted_permissions.remove(permission)
            db.commit()
            return True
        
        return False

    @staticmethod
    def revoke_permission_denial(db: Session, user_id: int, permission_id: int) -> bool:
        """
        Remove a permission denial from a user (restore permission if they have it via role)
        
        Args:
            db: Database session
            user_id: User ID
            permission_id: Permission ID to revoke denial for
            
        Returns:
            True if successful, False otherwise
        """
        user = db.query(User).filter(User.id == user_id).first()
        permission = db.query(Permission).filter(Permission.id == permission_id).first()
        
        if not user or not permission:
            return False
        
        if hasattr(user, 'denied_permissions') and permission in user.denied_permissions:
            user.denied_permissions.remove(permission)
            db.commit()
            return True
        
        return False

    @staticmethod
    def get_user_granted_permissions(db: Session, user_id: int) -> List[Permission]:
        """Get all permissions granted directly to a user"""
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return []
        return list(user.granted_permissions) if hasattr(user, 'granted_permissions') else []

    @staticmethod
    def get_user_denied_permissions(db: Session, user_id: int) -> List[Permission]:
        """Get all permissions denied to a user"""
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return []
        return list(user.denied_permissions) if hasattr(user, 'denied_permissions') else []
