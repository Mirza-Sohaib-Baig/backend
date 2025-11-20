"""
Permission constants and registry

This module defines all available permissions in the system.
Each permission follows the pattern: <resource>:<action>
"""

from enum import Enum
from typing import Dict, List


class Permission(str, Enum):
    """System permissions"""

    # Authentication & User Management
    AUTH_REGISTER = "auth:register"
    AUTH_LOGIN = "auth:login"
    AUTH_LOGOUT = "auth:logout"
    AUTH_REFRESH_TOKEN = "auth:refresh_token"
    AUTH_VIEW_PROFILE = "auth:view_profile"
    AUTH_EDIT_PROFILE = "auth:edit_profile"

    # User Management (Admin)
    USER_CREATE = "user:create"
    USER_READ = "user:read"
    USER_UPDATE = "user:update"
    USER_DELETE = "user:delete"
    USER_LIST = "user:list"
    USER_ACTIVATE = "user:activate"
    USER_DEACTIVATE = "user:deactivate"
    USER_MANAGE_ROLES = "user:manage_roles"

    # Scraping Jobs
    JOB_CREATE = "job:create"
    JOB_READ = "job:read"
    JOB_UPDATE = "job:update"
    JOB_DELETE = "job:delete"
    JOB_LIST = "job:list"
    JOB_RUN = "job:run"
    JOB_PAUSE = "job:pause"
    JOB_RESUME = "job:resume"
    JOB_VIEW_LOGS = "job:view_logs"
    JOB_VIEW_ALL = "job:view_all"  # View jobs of all users

    # Scraped Data
    DATA_READ = "data:read"
    DATA_DELETE = "data:delete"
    DATA_LIST = "data:list"
    DATA_EXPORT = "data:export"
    DATA_VIEW_ALL = "data:view_all"  # View data of all users

    # Roles & Permissions Management (Admin)
    ROLE_CREATE = "role:create"
    ROLE_READ = "role:read"
    ROLE_UPDATE = "role:update"
    ROLE_DELETE = "role:delete"
    ROLE_LIST = "role:list"
    ROLE_ASSIGN = "role:assign"
    ROLE_REVOKE = "role:revoke"

    # Permission Management (Admin)
    PERMISSION_LIST = "permission:list"
    PERMISSION_VIEW = "permission:view"

    # System Administration
    SYSTEM_VIEW_STATS = "system:view_stats"
    SYSTEM_MANAGE_SETTINGS = "system:manage_settings"
    SYSTEM_VIEW_LOGS = "system:view_logs"


# Permission groups for easier management
PERMISSION_GROUPS: Dict[str, List[Permission]] = {
    "authentication": [
        Permission.AUTH_REGISTER,
        Permission.AUTH_LOGIN,
        Permission.AUTH_LOGOUT,
        Permission.AUTH_REFRESH_TOKEN,
        Permission.AUTH_VIEW_PROFILE,
        Permission.AUTH_EDIT_PROFILE,
    ],
    "user_management": [
        Permission.USER_CREATE,
        Permission.USER_READ,
        Permission.USER_UPDATE,
        Permission.USER_DELETE,
        Permission.USER_LIST,
        Permission.USER_ACTIVATE,
        Permission.USER_DEACTIVATE,
        Permission.USER_MANAGE_ROLES,
    ],
    "job_management": [
        Permission.JOB_CREATE,
        Permission.JOB_READ,
        Permission.JOB_UPDATE,
        Permission.JOB_DELETE,
        Permission.JOB_LIST,
        Permission.JOB_RUN,
        Permission.JOB_PAUSE,
        Permission.JOB_RESUME,
        Permission.JOB_VIEW_LOGS,
        Permission.JOB_VIEW_ALL,
    ],
    "data_management": [
        Permission.DATA_READ,
        Permission.DATA_DELETE,
        Permission.DATA_LIST,
        Permission.DATA_EXPORT,
        Permission.DATA_VIEW_ALL,
    ],
    "role_management": [
        Permission.ROLE_CREATE,
        Permission.ROLE_READ,
        Permission.ROLE_UPDATE,
        Permission.ROLE_DELETE,
        Permission.ROLE_LIST,
        Permission.ROLE_ASSIGN,
        Permission.ROLE_REVOKE,
    ],
    "permission_management": [
        Permission.PERMISSION_LIST,
        Permission.PERMISSION_VIEW,
    ],
    "system_administration": [
        Permission.SYSTEM_VIEW_STATS,
        Permission.SYSTEM_MANAGE_SETTINGS,
        Permission.SYSTEM_VIEW_LOGS,
    ],
}

# Default role permissions
DEFAULT_ROLE_PERMISSIONS: Dict[str, List[Permission]] = {
    "admin": list(Permission),  # Admins have all permissions
    "user": [
        # Authentication
        Permission.AUTH_LOGIN,
        Permission.AUTH_LOGOUT,
        Permission.AUTH_REFRESH_TOKEN,
        Permission.AUTH_VIEW_PROFILE,
        Permission.AUTH_EDIT_PROFILE,
        # Jobs (own only)
        Permission.JOB_CREATE,
        Permission.JOB_READ,
        Permission.JOB_UPDATE,
        Permission.JOB_DELETE,
        Permission.JOB_LIST,
        Permission.JOB_RUN,
        Permission.JOB_PAUSE,
        Permission.JOB_RESUME,
        Permission.JOB_VIEW_LOGS,
        # Data (own only)
        Permission.DATA_READ,
        Permission.DATA_DELETE,
        Permission.DATA_LIST,
        Permission.DATA_EXPORT,
    ],
    "viewer": [
        # Authentication
        Permission.AUTH_LOGIN,
        Permission.AUTH_LOGOUT,
        Permission.AUTH_REFRESH_TOKEN,
        Permission.AUTH_VIEW_PROFILE,
        # Jobs (read only)
        Permission.JOB_READ,
        Permission.JOB_LIST,
        Permission.JOB_VIEW_LOGS,
        # Data (read only)
        Permission.DATA_READ,
        Permission.DATA_LIST,
    ],
}


def get_permission_by_name(name: str) -> Permission:
    """Get permission enum by name"""
    try:
        return Permission(name)
    except ValueError:
        raise ValueError(f"Permission '{name}' does not exist")


def get_all_permissions() -> List[Permission]:
    """Get all available permissions"""
    return list(Permission)


def get_permissions_by_group(group: str) -> List[Permission]:
    """Get permissions by group"""
    return PERMISSION_GROUPS.get(group, [])

