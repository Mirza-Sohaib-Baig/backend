# RBAC (Role-Based Access Control) System Usage Guide

This document explains how to use the robust RBAC system that allows you to restrict access to every single action in your application.

## Overview

The RBAC system consists of:
- **Permissions**: Granular actions (e.g., `job:create`, `user:delete`)
- **Roles**: Collections of permissions (e.g., `admin`, `user`, `viewer`)
- **Users**: Can have multiple roles, each with its own set of permissions

## Architecture

### Models
- `Permission`: Individual permissions (e.g., `job:create`, `data:read`)
- `Role`: Groups of permissions (e.g., `admin`, `user`)
- `User`: Can have multiple roles via many-to-many relationship

### Key Files
- `app/core/permissions.py`: Permission constants and registry
- `app/core/rbac.py`: Permission checking utilities
- `app/core/dependencies.py`: FastAPI dependencies for permission checking
- `app/models/permission.py`: Database models
- `app/services/permission_service.py`: Service layer for managing permissions/roles

## Setup

### 1. Run Migrations

```bash
alembic upgrade head
```

### 2. Initialize Permissions and Roles

```bash
python scripts/init_permissions.py
```

This will:
- Create all permissions from the `Permission` enum
- Create default roles (`admin`, `user`, `viewer`) with their permissions

## Usage in API Endpoints

### Basic Permission Check

Require a single permission:

```python
from app.core.dependencies import require_permission
from app.core.permissions import Permission

@router.post("/jobs", response_model=JobResponse)
def create_job(
    job_data: JobCreate,
    current_user: User = Depends(require_permission(Permission.JOB_CREATE)),
    db: Session = Depends(get_db),
):
    # User must have JOB_CREATE permission
    ...
```

### Multiple Permissions (Any)

Require any of the specified permissions:

```python
from app.core.dependencies import require_any_permission

@router.get("/jobs", response_model=JobList)
def list_jobs(
    current_user: User = Depends(require_any_permission([
        Permission.JOB_LIST,
        Permission.JOB_VIEW_ALL
    ])),
    db: Session = Depends(get_db),
):
    # User must have JOB_LIST OR JOB_VIEW_ALL permission
    ...
```

### Multiple Permissions (All)

Require all of the specified permissions:

```python
from app.core.dependencies import require_all_permissions

@router.delete("/jobs/{job_id}")
def delete_job(
    job_id: int,
    current_user: User = Depends(require_all_permissions([
        Permission.JOB_DELETE,
        Permission.JOB_VIEW_ALL
    ])),
    db: Session = Depends(get_db),
):
    # User must have BOTH JOB_DELETE AND JOB_VIEW_ALL permissions
    ...
```

### Programmatic Permission Check

Check permissions in your business logic:

```python
from app.core.rbac import check_permission, user_has_permission

def some_business_function(user: User, db: Session):
    # Check and raise exception if not authorized
    check_permission(user, Permission.JOB_RUN, db)
    
    # Or check without raising exception
    if user_has_permission(user, Permission.JOB_VIEW_ALL, db):
        # Show all jobs
        jobs = db.query(Job).all()
    else:
        # Show only user's jobs
        jobs = db.query(Job).filter(Job.user_id == user.id).all()
```

## Available Permissions

### Authentication
- `auth:register` - Register new users
- `auth:login` - Login
- `auth:logout` - Logout
- `auth:refresh_token` - Refresh access token
- `auth:view_profile` - View own profile
- `auth:edit_profile` - Edit own profile

### User Management
- `user:create` - Create users
- `user:read` - Read user details
- `user:update` - Update users
- `user:delete` - Delete users
- `user:list` - List users
- `user:activate` - Activate users
- `user:deactivate` - Deactivate users
- `user:manage_roles` - Assign/revoke roles

### Job Management
- `job:create` - Create scraping jobs
- `job:read` - Read job details
- `job:update` - Update jobs
- `job:delete` - Delete jobs
- `job:list` - List jobs
- `job:run` - Run jobs
- `job:pause` - Pause jobs
- `job:resume` - Resume jobs
- `job:view_logs` - View job logs
- `job:view_all` - View all users' jobs

### Data Management
- `data:read` - Read scraped data
- `data:delete` - Delete data
- `data:list` - List data
- `data:export` - Export data
- `data:view_all` - View all users' data

### Role & Permission Management
- `role:create` - Create roles
- `role:read` - Read role details
- `role:update` - Update roles
- `role:delete` - Delete roles
- `role:list` - List roles
- `role:assign` - Assign roles to users
- `role:revoke` - Revoke roles from users
- `permission:list` - List permissions
- `permission:view` - View permission details

### System Administration
- `system:view_stats` - View system statistics
- `system:manage_settings` - Manage system settings
- `system:view_logs` - View system logs

## Managing Roles and Permissions

### Via API (Admin Only)

```bash
# List all roles
GET /api/v1/permissions/roles

# Create a new role
POST /api/v1/permissions/roles
{
  "name": "moderator",
  "description": "Moderator role",
  "permission_ids": [1, 2, 3, 4]
}

# Assign roles to user
POST /api/v1/permissions/users/{user_id}/roles
{
  "role_ids": [1, 2]
}
```

### Via Code

```python
from app.services.permission_service import RoleService, PermissionService
from app.core.database import SessionLocal

db = SessionLocal()

# Create a new role
role = RoleService.create_role(db, RoleCreate(
    name="moderator",
    description="Moderator role",
    permission_ids=[1, 2, 3]
))

# Assign role to user
RoleService.assign_role_to_user(db, user_id=1, role_id=role.id)

# Get user's permissions
from app.core.rbac import get_user_permissions
permissions = get_user_permissions(user, db)
```

## Default Roles

### Admin
- Has all permissions
- Can manage users, roles, and permissions
- Can view all jobs and data

### User
- Can manage own jobs and data
- Can view own profile
- Cannot view other users' data

### Viewer
- Read-only access
- Can view jobs and data (own only)
- Cannot create, update, or delete

## Best Practices

1. **Use specific permissions**: Instead of checking roles, check permissions
   ```python
   # Good
   require_permission(Permission.JOB_CREATE)
   
   # Avoid
   if user.role == "admin": ...
   ```

2. **Resource-level permissions**: Use `job:view_all` vs `job:read` to distinguish between own resources and all resources

3. **Multiple roles**: Users can have multiple roles, permissions are combined

4. **Superuser override**: Users with `is_superuser=True` automatically have all permissions

5. **System roles**: Mark default roles as `is_system=True` to prevent deletion

## Example: Protecting an Endpoint

```python
from fastapi import APIRouter, Depends
from app.core.dependencies import require_permission, get_db
from app.core.permissions import Permission
from app.models.user import User
from sqlalchemy.orm import Session

router = APIRouter()

@router.post("/jobs/{job_id}/run")
def run_job(
    job_id: int,
    current_user: User = Depends(require_permission(Permission.JOB_RUN)),
    db: Session = Depends(get_db),
):
    # Only users with JOB_RUN permission can access this
    # You can also check if user owns the job:
    job = db.query(Job).filter(Job.id == job_id).first()
    
    # If user doesn't have JOB_VIEW_ALL, they can only run their own jobs
    if not user_has_permission(current_user, Permission.JOB_VIEW_ALL, db):
        if job.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Not authorized")
    
    # Run the job...
```

## Migration from Old System

The old system used a simple `role` enum field. The new system:
- Keeps the old `role` field for backward compatibility
- Adds support for multiple roles per user
- Provides granular permissions

To migrate existing users:
1. Run the migration
2. Run the initialization script
3. Assign roles to existing users based on their old `role` field

```python
# Migration script example
from app.services.permission_service import RoleService

for user in users:
    if user.role.value == "admin":
        admin_role = RoleService.get_role_by_name(db, "admin")
        RoleService.assign_role_to_user(db, user.id, admin_role.id)
    else:
        user_role = RoleService.get_role_by_name(db, "user")
        RoleService.assign_role_to_user(db, user.id, user_role.id)
```

## Adding New Permissions

1. Add to `app/core/permissions.py`:
   ```python
   class Permission(str, Enum):
       # ... existing permissions
       NEW_RESOURCE_ACTION = "new_resource:action"
   ```

2. Add to default role permissions if needed:
   ```python
   DEFAULT_ROLE_PERMISSIONS = {
       "admin": [...],
       "user": [..., Permission.NEW_RESOURCE_ACTION],
   }
   ```

3. Run the initialization script to add to database

4. Use in your endpoints:
   ```python
   require_permission(Permission.NEW_RESOURCE_ACTION)
   ```

