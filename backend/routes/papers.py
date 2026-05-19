"""
Papers database API routes
论文数据库的完整CRUD + 搜索 + 互动功能
"""
import logging
from datetime import datetime, timedelta
from typing import Optional, List
from fastapi import APIRouter, HTTPException, Depends, Request, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func, or_
from pydantic import BaseModel
import bleach

from db import get_session
from models import Paper, PaperFile, PaperTag, PaperTagMap, Favorite, Vote, Comment
from middlewares.auth import require_login, get_current_user
from schemas import Paper as PaperSchema

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/papers", tags=["papers"])


# ========== Pydantic Models ==========

class CreatePaperRequest(BaseModel):
    source: str  # arxiv | upload
    arxiv_id: Optional[str] = None
    title: str
    authors: List[str]
    abstract: str
    categories: List[str]
    pdf_path: Optional[str] = None
    tex_path: Optional[str] = None


class AttachFileRequest(BaseModel):
    kind: str  # pdf | tex | md | docx
    path: str
    pages: Optional[int] = None
    words: Optional[int] = None


class CreateCommentRequest(BaseModel):
    body: str  # Markdown


class VoteRequest(BaseModel):
    value: int  # +1 or -1


# ========== Papers CRUD ==========

@router.get("")
async def list_papers(
    limit: int = Query(100, le=200),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_session)
):
    """获取论文列表"""
    try:
        # 获取论文总数
        count_stmt = select(func.count()).select_from(Paper)
        count_result = await session.execute(count_stmt)
        total = count_result.scalar()

        # 获取论文列表
        stmt = select(Paper).order_by(desc(Paper.created_at)).limit(limit).offset(offset)
        result = await session.execute(stmt)
        papers = result.scalars().all()

        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "papers": [
                {
                    "id": p.id,
                    "source": p.source,
                    "arxiv_id": p.arxiv_id,
                    "title": p.title,
                    "authors": eval(p.authors) if (p.authors and isinstance(p.authors, str)) else (p.authors if isinstance(p.authors, list) else []),
                    "abstract": p.abstract[:200] + "..." if (p.abstract and len(p.abstract) > 200) else (p.abstract or ""),
                    "categories": eval(p.categories) if (p.categories and isinstance(p.categories, str)) else (p.categories if isinstance(p.categories, list) else []),
                    "created_at": p.created_at.isoformat()
                }
                for p in papers
            ]
        }
    except Exception as e:
        logger.error(f"Error listing papers: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("")
async def create_paper(
    request: CreatePaperRequest,
    session: AsyncSession = Depends(get_session)
):
    """创建论文记录"""
    try:
        paper = Paper(
            source=request.source,
            arxiv_id=request.arxiv_id,
            title=request.title,
            authors=str(request.authors),  # JSON string
            abstract=request.abstract,
            categories=str(request.categories),  # JSON string
            pdf_path=request.pdf_path,
            tex_path=request.tex_path,
            meta="{}"
        )
        
        session.add(paper)
        await session.commit()
        await session.refresh(paper)
        
        logger.info(f"Created paper: {paper.id} - {paper.title}")
        
        return {
            "id": paper.id,
            "title": paper.title,
            "source": paper.source,
            "created_at": paper.created_at.isoformat()
        }
    except Exception as e:
        logger.error(f"Error creating paper: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{paper_id}")
async def get_paper(
    paper_id: int,
    session: AsyncSession = Depends(get_session)
):
    """获取论文详情"""
    stmt = select(Paper).where(Paper.id == paper_id)
    result = await session.execute(stmt)
    paper = result.scalar_one_or_none()
    
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    
    # 获取附加文件
    files_stmt = select(PaperFile).where(PaperFile.paper_id == paper_id)
    files_result = await session.execute(files_stmt)
    files = files_result.scalars().all()
    
    return {
        "id": paper.id,
        "source": paper.source,
        "arxiv_id": paper.arxiv_id,
        "title": paper.title,
        "authors": eval(paper.authors),  # 转回list
        "abstract": paper.abstract,
        "categories": eval(paper.categories),
        "pdf_path": paper.pdf_path,
        "tex_path": paper.tex_path,
        "created_at": paper.created_at.isoformat(),
        "files": [
            {
                "id": f.id,
                "kind": f.kind,
                "path": f.path,
                "pages": f.pages,
                "words": f.words
            }
            for f in files
        ]
    }


@router.get("/search")
async def search_papers(
    q: str = Query(..., min_length=1),
    limit: int = Query(20, le=100),
    session: AsyncSession = Depends(get_session)
):
    """
    全文检索论文（使用SQLite FTS5）

    支持查询语法：
    - 简单词： "machine learning"
    - 短语： "\"deep learning\""
    - 布尔运算： "neural AND network"
    """
    try:
        # 使用 FTS5 全文检索
        # FTS5 会自动对查询分词并匹配
        fts_query = f"""
            SELECT
                papers.id,
                papers.title,
                papers.authors,
                papers.abstract,
                papers.created_at,
                rank
            FROM papers_fts
            JOIN papers ON papers_fts.rowid = papers.id
            WHERE papers_fts MATCH :query
            ORDER BY rank
            LIMIT :limit
        """

        result = await session.execute(fts_query, {"query": q, "limit": limit})
        rows = result.fetchall()

        # 高亮匹配片段（简化版：返回前200字符）
        results = []
        for row in rows:
            # row is a tuple: (id, title, authors, abstract, created_at, rank)
            paper_id, title, authors, abstract, created_at, rank = row
            results.append({
                "id": paper_id,
                "title": title,
                "authors": eval(authors) if authors else [],
                "abstract": abstract[:200] + "..." if len(abstract) > 200 else abstract,
                "created_at": created_at.isoformat() if hasattr(created_at, 'isoformat') else str(created_at),
                "rank": rank  # FTS5 相关性分数（越小越相关）
            })

        return {
            "query": q,
            "count": len(results),
            "results": results
        }

    except Exception as e:
        # 如果 FTS5 查询失败，回退到 LIKE（向后兼容）
        logger.warning(f"FTS5 search failed, falling back to LIKE: {e}")

        stmt = select(Paper).where(
            or_(
                Paper.title.like(f"%{q}%"),
                Paper.abstract.like(f"%{q}%")
            )
        ).limit(limit)

        result = await session.execute(stmt)
        papers = result.scalars().all()

        return {
            "query": q,
            "count": len(papers),
            "results": [
                {
                    "id": p.id,
                    "title": p.title,
                    "authors": eval(p.authors),
                    "abstract": p.abstract[:200] + "..." if len(p.abstract) > 200 else p.abstract,
                    "created_at": p.created_at.isoformat()
                }
                for p in papers
            ]
        }


@router.get("/top")
async def get_top_papers(
    days: int = Query(7, ge=1, le=365),
    limit: int = Query(20, le=100),
    session: AsyncSession = Depends(get_session)
):
    """获取近N天TOP论文（按创建时间排序）"""
    time_threshold = datetime.utcnow() - timedelta(days=days)
    
    stmt = select(Paper).where(
        Paper.created_at >= time_threshold
    ).order_by(desc(Paper.created_at)).limit(limit)
    
    result = await session.execute(stmt)
    papers = result.scalars().all()
    
    return {
        "time_range": f"{days}d",
        "count": len(papers),
        "papers": [
            {
                "id": p.id,
                "title": p.title,
                "authors": eval(p.authors),
                "categories": eval(p.categories),
                "created_at": p.created_at.isoformat()
            }
            for p in papers
        ]
    }


@router.get("/trending")
async def get_trending_papers(
    hours: int = Query(24, ge=1, le=168),
    limit: int = Query(20, le=100),
    session: AsyncSession = Depends(get_session)
):
    """获取近N小时热门论文"""
    time_threshold = datetime.utcnow() - timedelta(hours=hours)
    
    stmt = select(Paper).where(
        Paper.created_at >= time_threshold
    ).order_by(desc(Paper.created_at)).limit(limit)
    
    result = await session.execute(stmt)
    papers = result.scalars().all()
    
    return {
        "time_range": f"{hours}h",
        "count": len(papers),
        "papers": [
            {
                "id": p.id,
                "title": p.title,
                "abstract": p.abstract[:150] + "...",
                "created_at": p.created_at.isoformat()
            }
            for p in papers
        ]
    }


@router.post("/{paper_id}/attach")
async def attach_file(
    paper_id: int,
    request: AttachFileRequest,
    session: AsyncSession = Depends(get_session)
):
    """附加文件到论文"""
    # 验证论文存在
    paper_stmt = select(Paper).where(Paper.id == paper_id)
    paper_result = await session.execute(paper_stmt)
    paper = paper_result.scalar_one_or_none()
    
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    
    # 创建文件记录
    file = PaperFile(
        paper_id=paper_id,
        kind=request.kind,
        path=request.path,
        pages=request.pages,
        words=request.words
    )
    
    session.add(file)
    await session.commit()
    await session.refresh(file)
    
    return {
        "id": file.id,
        "kind": file.kind,
        "path": file.path
    }


# ========== 用户互动 ==========

@router.post("/{paper_id}/favorite")
async def toggle_favorite(
    paper_id: int,
    request: Request,
    session: AsyncSession = Depends(get_session)
):
    """收藏/取消收藏论文"""
    user = await require_login(request)
    
    # 检查论文是否存在
    paper_stmt = select(Paper).where(Paper.id == paper_id)
    paper_result = await session.execute(paper_stmt)
    paper = paper_result.scalar_one_or_none()
    
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    
    # 检查是否已收藏
    fav_stmt = select(Favorite).where(
        Favorite.user_id == user.id,
        Favorite.paper_id == paper_id
    )
    fav_result = await session.execute(fav_stmt)
    existing = fav_result.scalar_one_or_none()
    
    if existing:
        # 取消收藏
        await session.delete(existing)
        await session.commit()
        return {"favorited": False}
    else:
        # 添加收藏
        favorite = Favorite(user_id=user.id, paper_id=paper_id)
        session.add(favorite)
        await session.commit()
        return {"favorited": True}


@router.post("/{paper_id}/vote")
async def vote_paper(
    paper_id: int,
    request: VoteRequest,
    req: Request,
    session: AsyncSession = Depends(get_session)
):
    """投票（点赞/反对）"""
    user = await require_login(req)
    
    if request.value not in [1, -1]:
        raise HTTPException(status_code=400, detail="Vote value must be +1 or -1")
    
    # 检查论文是否存在
    paper_stmt = select(Paper).where(Paper.id == paper_id)
    paper_result = await session.execute(paper_stmt)
    paper = paper_result.scalar_one_or_none()
    
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    
    # 检查是否已投票
    vote_stmt = select(Vote).where(
        Vote.user_id == user.id,
        Vote.paper_id == paper_id
    )
    vote_result = await session.execute(vote_stmt)
    existing = vote_result.scalar_one_or_none()
    
    if existing:
        if existing.value == request.value:
            # 取消投票
            await session.delete(existing)
            await session.commit()
            return {"voted": None}
        else:
            # 修改投票
            existing.value = request.value
            await session.commit()
            return {"voted": request.value}
    else:
        # 新投票
        vote = Vote(user_id=user.id, paper_id=paper_id, value=request.value)
        session.add(vote)
        await session.commit()
        return {"voted": request.value}


@router.post("/{paper_id}/comments")
async def create_comment(
    paper_id: int,
    request: CreateCommentRequest,
    req: Request,
    session: AsyncSession = Depends(get_session)
):
    """发表评论"""
    user = await require_login(req)
    
    # 清洗评论内容（防止XSS）
    clean_body = bleach.clean(
        request.body,
        tags=['p', 'br', 'strong', 'em', 'code', 'pre', 'blockquote', 'ul', 'ol', 'li'],
        strip=True
    )
    
    if len(clean_body) < 5:
        raise HTTPException(status_code=400, detail="评论内容太短")
    
    if len(clean_body) > 5000:
        raise HTTPException(status_code=400, detail="评论内容太长（最多5000字符）")
    
    # 检查论文是否存在
    paper_stmt = select(Paper).where(Paper.id == paper_id)
    paper_result = await session.execute(paper_stmt)
    paper = paper_result.scalar_one_or_none()
    
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    
    # 创建评论
    comment = Comment(
        user_id=user.id,
        paper_id=paper_id,
        body=clean_body
    )
    
    session.add(comment)
    await session.commit()
    await session.refresh(comment)
    
    return {
        "id": comment.id,
        "user_id": comment.user_id,
        "body": comment.body,
        "created_at": comment.created_at.isoformat()
    }


@router.get("/{paper_id}/comments")
async def get_comments(
    paper_id: int,
    limit: int = Query(50, le=200),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_session)
):
    """获取论文评论"""
    stmt = select(Comment).where(
        Comment.paper_id == paper_id
    ).order_by(desc(Comment.created_at)).limit(limit).offset(offset)
    
    result = await session.execute(stmt)
    comments = result.scalars().all()
    
    return {
        "paper_id": paper_id,
        "count": len(comments),
        "comments": [
            {
                "id": c.id,
                "user_id": c.user_id,
                "body": c.body,
                "created_at": c.created_at.isoformat()
            }
            for c in comments
        ]
    }


@router.get("/{paper_id}/scores/latest")
async def get_latest_score(
    paper_id: int,
    session: AsyncSession = Depends(get_session)
):
    """获取论文最新评分"""
    # 注意：需要从PaperScoreDB表查询
    from models import PaperScoreDB
    
    # 首先获取论文的arxiv_id或upload_id
    paper_stmt = select(Paper).where(Paper.id == paper_id)
    paper_result = await session.execute(paper_stmt)
    paper = paper_result.scalar_one_or_none()
    
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    
    # 获取评分（使用arxiv_id或构造upload_id）
    score_id = paper.arxiv_id if paper.arxiv_id else f"upload_{paper.id}"
    
    score_stmt = select(PaperScoreDB).where(
        PaperScoreDB.arxiv_id == score_id
    ).order_by(desc(PaperScoreDB.created_at)).limit(1)
    
    score_result = await session.execute(score_stmt)
    score = score_result.scalar_one_or_none()
    
    if not score:
        raise HTTPException(status_code=404, detail="No score found for this paper")
    
    return {
        "id": score.id,
        "paper_id": paper_id,
        "scores": score.scores,
        "weights": score.weights,
        "weighted_total": score.weighted_total,
        "created_at": score.created_at.isoformat()
    }
