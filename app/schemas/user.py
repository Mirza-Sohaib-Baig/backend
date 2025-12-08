"""
User schemas
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field

from app.models.user import UserRole


class UserCreate(BaseModel):
    """User creation schema"""

    email: EmailStr
    username: str = Field(..., min_length=3, max_length=100)
    password: str = Field(..., min_length=8)
    full_name: Optional[str] = None


class UserLogin(BaseModel):
    """User login schema"""

    username: str
    password: str


class UserResponse(BaseModel):
    """User response schema"""

    id: int
    email: str
    username: str
    full_name: Optional[str]
    is_active: bool
    role: UserRole
    created_at: datetime

    class Config:
        from_attributes = True


class Token(BaseModel):
    """Token response schema"""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TokenRefresh(BaseModel):
    """Token refresh request schema"""

    refresh_token: str


class UserWithPermissionsResponse(BaseModel):
    """User response schema with permissions (for frontend)"""

    id: int
    email: str
    username: str
    full_name: Optional[str]
    is_active: bool
    role: UserRole
    roles: list = []  # List of role objects
    permissions: list = []  # List of permission strings for frontend
    created_at: datetime

    class Config:
        from_attributes = True
