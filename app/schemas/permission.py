"""
Permission and Role schemas
"""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


# Permission Schemas
class PermissionBase(BaseModel):
    """Base permission schema"""

    name: str
    description: Optional[str] = None
    resource: str
    action: str


class PermissionCreate(PermissionBase):
    """Permission creation schema"""

    pass


class PermissionResponse(PermissionBase):
    """Permission response schema"""

    id: int
    created_at: datetime

    class Config:
        from_attributes = True


# Role Schemas
class RoleBase(BaseModel):
    """Base role schema"""

    name: str
    description: Optional[str] = None
    is_system: bool = False
    is_active: bool = True


class RoleCreate(RoleBase):
    """Role creation schema"""

    permission_ids: Optional[List[int]] = []


class RoleUpdate(BaseModel):
    """Role update schema"""

    name: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None
    permission_ids: Optional[List[int]] = None


class RoleResponse(RoleBase):
    """Role response schema"""

    id: int
    permissions: List[PermissionResponse] = []
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class RoleList(BaseModel):
    """Role list response schema"""

    items: List[RoleResponse]
    total: int


class PermissionList(BaseModel):
    """Permission list response schema"""

    items: List[PermissionResponse]
    total: int


# User Role Assignment
class UserRoleAssign(BaseModel):
    """User role assignment schema"""

    role_ids: List[int]


class UserRoleResponse(BaseModel):
    """User with roles response schema"""

    user_id: int
    roles: List[RoleResponse]

    class Config:
        from_attributes = True


# User Permission Management Schemas
class UserPermissionGrantResponse(BaseModel):
    """Response schema for permission grant operation"""

    user_id: int
    permission_id: int
    permission_name: str
    message: str = "Permission granted successfully"


class UserPermissionDenialResponse(BaseModel):
    """Response schema for permission denial operation"""

    user_id: int
    permission_id: int
    permission_name: str
    reason: Optional[str] = None
    message: str = "Permission denied successfully"


class UserPermissionRevokeResponse(BaseModel):
    """Response schema for permission revoke operation"""

    user_id: int
    permission_id: int
    permission_name: str
    message: str = "Permission grant/denial revoked successfully"


class UserPermissionsResponse(BaseModel):
    """User permissions response schema"""

    user_id: int
    roles: List[RoleResponse]
    granted_permissions: List[PermissionResponse] = []
    denied_permissions: List[PermissionResponse] = []
    effective_permissions: List[str] = []  # Final computed permissions

    class Config:
        from_attributes = True


class PermissionDenialRequest(BaseModel):
    """Request schema for denying a permission"""

    reason: Optional[str] = None
