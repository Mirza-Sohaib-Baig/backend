"""
User model for authentication
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum

from app.core.database import Base
from app.models.permission import user_role, user_permission_grant, user_permission_denial


class UserRole(str, enum.Enum):
    """User roles (legacy - kept for backward compatibility)"""
    ADMIN = "admin"
    USER = "user"


class User(Base):
    """User model"""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    username = Column(String(100), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True)
    is_superuser = Column(Boolean, default=False)
    role = Column(String(50), default=UserRole.USER.value)  # Legacy field, stored as string for compatibility
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    scraping_jobs = relationship("ScrapingJob", back_populates="user", cascade="all, delete-orphan")
    roles = relationship("Role", secondary=user_role, back_populates="users", lazy="joined")
    granted_permissions = relationship(
        "Permission", 
        secondary=user_permission_grant, 
        back_populates="granted_to_users",
        lazy="joined"
    )
    denied_permissions = relationship(
        "Permission", 
        secondary=user_permission_denial, 
        back_populates="denied_to_users",
        lazy="joined"
    )

