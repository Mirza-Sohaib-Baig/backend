"""
Script to initialize permissions and default roles in the database

Run this script after running migrations to populate the permissions and roles tables.
"""

import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal
from app.services.permission_service import PermissionService, RoleService


def init_permissions_and_roles():
    """Initialize permissions and default roles"""
    db = SessionLocal()
    try:
        print("Initializing permissions...")
        PermissionService.initialize_permissions(db)
        print("✓ Permissions initialized")
        
        print("Initializing default roles...")
        RoleService.initialize_default_roles(db)
        print("✓ Default roles initialized")
        
        print("\nInitialization complete!")
        print("\nDefault roles created:")
        roles = RoleService.list_roles(db)
        for role in roles:
            print(f"  - {role.name}: {len(role.permissions)} permissions")
        
    except Exception as e:
        print(f"Error: {e}")
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    init_permissions_and_roles()

