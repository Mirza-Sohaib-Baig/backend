"""
Scraped data endpoints
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.core.database import get_db
from app.core.dependencies import get_current_active_user
from app.models.user import User
from app.models.scraped_data import ScrapedData
from app.models.scraping_job import ScrapingJob
from app.schemas.scraped_data import ScrapedDataResponse, ScrapedDataList

router = APIRouter()


@router.get("", response_model=ScrapedDataList)
def get_scraped_data(
    job_id: Optional[int] = Query(None),
    category: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Get scraped data"""
    query = (
        db.query(ScrapedData)
        .join(ScrapingJob)
        .filter(ScrapingJob.user_id == current_user.id)
    )

    if job_id:
        query = query.filter(ScrapedData.job_id == job_id)
    if category:
        query = query.filter(ScrapedData.category == category)

    total = query.count()
    items = (
        query.order_by(desc(ScrapedData.scraped_at))
        .offset((page - 1) * size)
        .limit(size)
        .all()
    )
    pages = (total + size - 1) // size

    return {
        "items": items,
        "total": total,
        "page": page,
        "size": size,
        "pages": pages,
    }


@router.get("/{data_id}", response_model=ScrapedDataResponse)
def get_scraped_data_item(
    data_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Get a specific scraped data item"""
    item = (
        db.query(ScrapedData)
        .join(ScrapingJob)
        .filter(
            ScrapedData.id == data_id,
            ScrapingJob.user_id == current_user.id,
        )
        .first()
    )
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Data not found",
        )
    return item


@router.delete("/{data_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_scraped_data(
    data_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Delete scraped data"""
    item = (
        db.query(ScrapedData)
        .join(ScrapingJob)
        .filter(
            ScrapedData.id == data_id,
            ScrapingJob.user_id == current_user.id,
        )
        .first()
    )
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Data not found",
        )
    db.delete(item)
    db.commit()
    return None

