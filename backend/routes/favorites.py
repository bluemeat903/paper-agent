"""
Favorites API routes
"""
import logging
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from db import get_session
from models import Favorite, Paper, User
from middlewares.auth import require_login
from datetime import datetime

logger = logging.getLogger(__name__)
router = APIRouter()


class FavoriteRequest(BaseModel):
    arxiv_id: str
    title: str
    authors: List[str]
    abstract: str
    categories: List[str]


class FavoriteResponse(BaseModel):
    success: bool
    message: str
    is_favorited: bool


@router.post("/api/favorites", response_model=FavoriteResponse)
async def add_favorite(
    request: FavoriteRequest,
    current_user: User = Depends(require_login),
    session: AsyncSession = Depends(get_session)
):
    """Add paper to favorites"""
    try:
        # 1. Check if paper exists in papers table
        stmt = select(Paper).where(Paper.arxiv_id == request.arxiv_id)
        result = await session.execute(stmt)
        paper = result.scalar_one_or_none()

        # 2. If not exists, create paper record
        if not paper:
            paper = Paper(
                source="arxiv",
                arxiv_id=request.arxiv_id,
                title=request.title,
                authors=request.authors,
                abstract=request.abstract,
                categories=request.categories,
                meta={}
            )
            session.add(paper)
            await session.commit()
            await session.refresh(paper)
            logger.info(f"Created paper record for {request.arxiv_id}")

        # 3. Check if already favorited
        stmt = select(Favorite).where(
            Favorite.user_id == current_user.id,
            Favorite.paper_id == paper.id
        )
        result = await session.execute(stmt)
        existing = result.scalar_one_or_none()

        if existing:
            return FavoriteResponse(
                success=True,
                message="Already in favorites",
                is_favorited=True
            )

        # 4. Create favorite record
        favorite = Favorite(
            user_id=current_user.id,
            paper_id=paper.id
        )
        session.add(favorite)
        await session.commit()

        logger.info(f"User {current_user.id} favorited paper {paper.id} ({request.arxiv_id})")

        return FavoriteResponse(
            success=True,
            message="Added to favorites",
            is_favorited=True
        )

    except Exception as e:
        logger.error(f"Error adding favorite: {e}")
        await session.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/api/favorites/{arxiv_id}", response_model=FavoriteResponse)
async def remove_favorite(
    arxiv_id: str,
    current_user: User = Depends(require_login),
    session: AsyncSession = Depends(get_session)
):
    """Remove paper from favorites"""
    try:
        # 1. Find paper
        stmt = select(Paper).where(Paper.arxiv_id == arxiv_id)
        result = await session.execute(stmt)
        paper = result.scalar_one_or_none()

        if not paper:
            return FavoriteResponse(
                success=True,
                message="Paper not found",
                is_favorited=False
            )

        # 2. Find and delete favorite
        stmt = select(Favorite).where(
            Favorite.user_id == current_user.id,
            Favorite.paper_id == paper.id
        )
        result = await session.execute(stmt)
        favorite = result.scalar_one_or_none()

        if favorite:
            session.delete(favorite)
            await session.commit()
            logger.info(f"User {current_user.id} removed favorite for paper {paper.id} ({arxiv_id})")

        return FavoriteResponse(
            success=True,
            message="Removed from favorites",
            is_favorited=False
        )

    except Exception as e:
        logger.error(f"Error removing favorite: {e}")
        await session.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/favorites/check/{arxiv_id}")
async def check_favorite(
    arxiv_id: str,
    current_user: User = Depends(require_login),
    session: AsyncSession = Depends(get_session)
):
    """Check if paper is favorited"""
    try:
        # Find paper
        stmt = select(Paper).where(Paper.arxiv_id == arxiv_id)
        result = await session.execute(stmt)
        paper = result.scalar_one_or_none()

        if not paper:
            return {"is_favorited": False}

        # Check favorite
        stmt = select(Favorite).where(
            Favorite.user_id == current_user.id,
            Favorite.paper_id == paper.id
        )
        result = await session.execute(stmt)
        favorite = result.scalar_one_or_none()

        return {"is_favorited": favorite is not None}

    except Exception as e:
        logger.error(f"Error checking favorite: {e}")
        return {"is_favorited": False}


@router.get("/api/favorites")
async def get_favorites(
    current_user: User = Depends(require_login),
    session: AsyncSession = Depends(get_session)
):
    """Get user's favorite papers"""
    try:
        # Query favorites with paper details
        statement = (
            select(Favorite, Paper)
            .join(Paper, Favorite.paper_id == Paper.id)
            .where(Favorite.user_id == current_user.id)
            .order_by(Favorite.created_at.desc())
        )

        result = await session.execute(statement)
        results = result.all()

        favorites = []
        for favorite, paper in results:
            favorites.append({
                "favorite_id": favorite.id,
                "arxiv_id": paper.arxiv_id,
                "title": paper.title,
                "authors": paper.authors,
                "abstract": paper.abstract,
                "categories": paper.categories,
                "created_at": favorite.created_at.isoformat()
            })

        return {
            "success": True,
            "count": len(favorites),
            "favorites": favorites
        }

    except Exception as e:
        logger.error(f"Error getting favorites: {e}")
        raise HTTPException(status_code=500, detail=str(e))
