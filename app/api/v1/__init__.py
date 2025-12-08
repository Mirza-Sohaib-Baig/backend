"""API v1 routes"""

from fastapi import APIRouter

from app.api.v1 import auth, data, permissions, scrapers

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["authentication"])
api_router.include_router(scrapers.router, prefix="/scrape", tags=["scrapers"])
api_router.include_router(data.router, prefix="/data", tags=["data"])
api_router.include_router(permissions.router, prefix="/permissions", tags=["Permissions & Roles"])
