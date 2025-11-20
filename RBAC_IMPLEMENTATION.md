# RBAC Implementation Summary

## What Was Implemented

A comprehensive Role-Based Access Control (RBAC) system that allows you to restrict access to **every single action** in your application with fine-grained permissions.

## Key Features

✅ **Granular Permissions**: 40+ predefined permissions covering all actions  
✅ **Multiple Roles per User**: Users can have multiple roles simultaneously  
✅ **Permission-Based Access Control**: Check permissions, not just roles  
✅ **Easy Integration**: Simple dependency injection for FastAPI endpoints  
✅ **Backward Compatible**: Works alongside existing role system  
✅ **Superuser Override**: `is_superuser=True` grants all permissions  
✅ **System Roles**: Protected default roles that can't be deleted  
✅ **API Management**: Full CRUD API for managing roles and permissions  

## Files Created/Modified

### New Files
- `app/core/permissions.py` - Permission constants and registry
- `app/core/rbac.py` - Permission checking utilities
- `app/models/permission.py` - Permission and Role database models
- `app/schemas/permission.py` - Pydantic schemas for permissions/roles
- `app/services/permission_service.py` - Service layer for RBAC management
- `app/api/v1/permissions.py` - API endpoints for managing permissions/roles
- `alembic/versions/002_add_rbac_system.py` - Database migration
- `scripts/init_permissions.py` - Script to initialize permissions and roles
- `RBAC_USAGE.md` - Comprehensive usage guide

### Modified Files
- `app/models/user.py` - Added many-to-many relationship with roles
- `app/core/dependencies.py` - Added permission checking dependencies
- `app/models/__init__.py` - Exported new models
- `app/api/v1/__init__.py` - Registered permissions router

## Database Schema

### New Tables
1. **permissions** - Stores all available permissions
   - `id`, `name`, `description`, `resource`, `action`, `created_at`

2. **roles** - Stores role definitions
   - `id`, `name`, `description`, `is_system`, `is_active`, `created_at`, `updated_at`

3. **role_permission** - Many-to-many: Roles ↔ Permissions
   - `role_id`, `permission_id`

4. **user_role** - Many-to-many: Users ↔ Roles
   - `user_id`, `role_id`

## Setup Instructions

### 1. Run Migration
```bash
alembic upgrade head
```

### 2. Initialize Permissions and Roles
```bash
python scripts/init_permissions.py
```

This creates:
- All 40+ permissions from the enum
- Default roles: `admin`, `user`, `viewer`
- Assigns permissions to each role

## Quick Start

### Protect an Endpoint

```python
from app.core.dependencies import require_permission
from app.core.permissions import Permission

@router.post("/jobs")
def create_job(
    job_data: JobCreate,
    current_user: User = Depends(require_permission(Permission.JOB_CREATE)),
    db: Session = Depends(get_db),
):
    # Only users with JOB_CREATE permission can access
    ...
```

### Check Permission in Code

```python
from app.core.rbac import check_permission, user_has_permission

# Raise exception if not authorized
check_permission(user, Permission.JOB_DELETE, db)

# Check without exception
if user_has_permission(user, Permission.JOB_VIEW_ALL, db):
    jobs = db.query(Job).all()  # All jobs
else:
    jobs = db.query(Job).filter(Job.user_id == user.id).all()  # Own jobs
```

## Available Permissions

### Authentication (6)
- `auth:register`, `auth:login`, `auth:logout`, `auth:refresh_token`, `auth:view_profile`, `auth:edit_profile`

### User Management (8)
- `user:create`, `user:read`, `user:update`, `user:delete`, `user:list`, `user:activate`, `user:deactivate`, `user:manage_roles`

### Job Management (10)
- `job:create`, `job:read`, `job:update`, `job:delete`, `job:list`, `job:run`, `job:pause`, `job:resume`, `job:view_logs`, `job:view_all`

### Data Management (5)
- `data:read`, `data:delete`, `data:list`, `data:export`, `data:view_all`

### Role & Permission Management (9)
- `role:create`, `role:read`, `role:update`, `role:delete`, `role:list`, `role:assign`, `role:revoke`, `permission:list`, `permission:view`

### System Administration (3)
- `system:view_stats`, `system:manage_settings`, `system:view_logs`

## Default Roles

### Admin
- **All permissions** (40+)
- Can manage everything

### User
- Own job management (create, read, update, delete, run, pause, resume)
- Own data management (read, delete, list, export)
- Profile management

### Viewer
- Read-only access
- Can view own jobs and data
- Cannot create, update, or delete

## API Endpoints

### Permissions
- `GET /api/v1/permissions/permissions` - List all permissions
- `GET /api/v1/permissions/permissions/{id}` - Get permission details

### Roles
- `GET /api/v1/permissions/roles` - List all roles
- `POST /api/v1/permissions/roles` - Create role
- `GET /api/v1/permissions/roles/{id}` - Get role details
- `PATCH /api/v1/permissions/roles/{id}` - Update role
- `DELETE /api/v1/permissions/roles/{id}` - Delete role

### User Role Assignment
- `GET /api/v1/permissions/users/{id}/roles` - Get user's roles
- `POST /api/v1/permissions/users/{id}/roles` - Assign roles to user

## Advanced Features

### Multiple Permissions
```python
# Require ANY of these permissions
require_any_permission([Permission.JOB_READ, Permission.JOB_VIEW_ALL])

# Require ALL of these permissions
require_all_permissions([Permission.JOB_DELETE, Permission.JOB_VIEW_ALL])
```

### Custom Permission Checks
```python
from app.core.rbac import get_user_permissions

permissions = get_user_permissions(user, db)
if "job:view_all" in permissions:
    # Show all jobs
```

### Resource-Level Permissions
Use `*:view_all` permissions to distinguish between:
- Own resources: `job:read` (can only read own jobs)
- All resources: `job:view_all` (can read all users' jobs)

## Migration from Old System

The old `role` enum field is kept for backward compatibility. To migrate:

1. Existing users keep their `role` field
2. New system uses `roles` relationship (many-to-many)
3. You can migrate users gradually:

```python
# Migration script
for user in users:
    if user.role.value == "admin":
        admin_role = RoleService.get_role_by_name(db, "admin")
        RoleService.assign_role_to_user(db, user.id, admin_role.id)
```

## Adding New Permissions

1. Add to `app/core/permissions.py`:
   ```python
   NEW_ACTION = "resource:action"
   ```

2. Add to default roles if needed

3. Run initialization script

4. Use in endpoints:
   ```python
   require_permission(Permission.NEW_ACTION)
   ```

## Benefits

1. **Fine-Grained Control**: Restrict access to every single action
2. **Flexible**: Multiple roles per user, easy to extend
3. **Maintainable**: Centralized permission definitions
4. **Type-Safe**: Enum-based permissions prevent typos
5. **Scalable**: Easy to add new permissions and roles
6. **API-Driven**: Manage permissions via REST API
7. **Backward Compatible**: Works with existing code

## Next Steps

1. Run the migration and initialization script
2. Update existing endpoints to use permission dependencies
3. Create custom roles for your use case
4. Assign roles to users via API or code
5. Test permission checks thoroughly

For detailed usage examples, see `RBAC_USAGE.md`.

