# Role-Based Access Control (RBAC)

## Overview

The Unified Web Scraper Platform implements a comprehensive Role-Based Access Control (RBAC) system that provides fine-grained permission management.

## Concepts

### Permissions

Permissions define what actions can be performed on resources. They follow the pattern: `<resource>:<action>`

**Examples:**
- `job:create` - Create scraping jobs
- `job:read` - View scraping jobs
- `user:delete` - Delete users
- `data:export` - Export scraped data

### Roles

Roles are collections of permissions. Users are assigned roles, which grant them the associated permissions.

**Default Roles:**
- **admin**: All permissions
- **user**: Basic user permissions (own jobs and data)
- **viewer**: Read-only permissions

### Users

Users can have multiple roles. Permissions are aggregated from all assigned roles.

## Permission System

### Permission Structure

Permissions are organized by resource:

- **Authentication** (`auth:*`): Register, login, logout, refresh tokens
- **User Management** (`user:*`): Create, read, update, delete users
- **Job Management** (`job:*`): Create, read, update, delete, run jobs
- **Data Management** (`data:*`): Read, delete, export scraped data
- **Role Management** (`role:*`): Create, read, update, delete roles
- **Permission Management** (`permission:*`): View permissions
- **System Administration** (`system:*`): View stats, manage settings

### Permission Checking

Permissions are checked at the API endpoint level:

```python
from app.core.dependencies import require_permission
from app.core.permissions import Permission

@router.post("/jobs")
def create_job(
    current_user: User = Depends(require_permission(Permission.JOB_CREATE)),
    ...
):
    # Endpoint logic
```

## Default Roles

### Admin Role

Has all permissions. Can:
- Manage all users
- Manage all jobs
- Manage roles and permissions
- Access all data
- Configure system settings

### User Role

Standard user permissions. Can:
- Create and manage own jobs
- View and manage own scraped data
- View own profile
- Run own jobs

### Viewer Role

Read-only permissions. Can:
- View jobs (read-only)
- View scraped data (read-only)
- View own profile

## Managing Roles and Permissions

### Creating a Role

```bash
POST /api/v1/permissions/roles
{
  "name": "editor",
  "description": "Editor role with content management permissions",
  "permission_ids": [1, 2, 3, 4]
}
```

### Assigning Roles to Users

```bash
POST /api/v1/permissions/users/{user_id}/roles
{
  "role_ids": [1, 2]
}
```

### Updating Role Permissions

```bash
PATCH /api/v1/permissions/roles/{role_id}
{
  "permission_ids": [1, 2, 3, 4, 5]
}
```

## Implementation Details

### Permission Checking

The system checks permissions using:

1. **User Roles**: Get all roles assigned to user
2. **Role Permissions**: Get all permissions from user's roles
3. **Permission Match**: Check if required permission is in user's permissions
4. **Superuser Override**: Superusers bypass all permission checks

### Permission Hierarchy

- **Superuser**: All permissions (bypasses RBAC)
- **Role-based**: Permissions from assigned roles
- **Legacy Role**: Backward compatibility with old `role` field

## Best Practices

1. **Principle of Least Privilege**: Grant minimum necessary permissions
2. **Role-based Assignment**: Assign roles, not individual permissions
3. **Regular Audits**: Review user roles and permissions regularly
4. **System Roles**: Mark system roles as non-deletable
5. **Documentation**: Document custom roles and their purposes

## API Endpoints

See [API Reference](../api/API_REFERENCE.md#permissions--roles-endpoints) for complete endpoint documentation.

## Examples

### Creating Custom Role

```python
# Create "content_manager" role with job and data permissions
POST /api/v1/permissions/roles
{
  "name": "content_manager",
  "description": "Manages scraping jobs and data",
  "permission_ids": [
    # Job permissions
    "job:create", "job:read", "job:update", "job:run",
    # Data permissions
    "data:read", "data:delete", "data:export"
  ]
}
```

### Assigning Role to User

```python
# Assign "content_manager" role to user
POST /api/v1/permissions/users/5/roles
{
  "role_ids": [3]  # content_manager role ID
}
```

### Checking User Permissions

```python
# Get user's roles and permissions
GET /api/v1/permissions/users/5/roles
```

## Migration from Legacy System

The system supports backward compatibility with the legacy `role` field:

- Users with `role="admin"` are treated as superusers
- Users with `role="user"` get basic user permissions
- New RBAC system takes precedence when roles are assigned

To migrate:
1. Create roles in new system
2. Assign roles to users
3. Legacy `role` field is ignored when new roles exist







