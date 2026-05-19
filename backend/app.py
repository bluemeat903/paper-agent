"""
FastAPI application for Paper Agent (v3.0 - 100-point scale + File Upload)
"""
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from typing import Optional
from collections import defaultdict
from pathlib import Path
import time
import uuid
import shutil
import hashlib
import json

from fastapi import FastAPI, HTTPException, BackgroundTasks, Depends, Request, UploadFile, File, Form, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc
from sqlmodel import col
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from db import init_db, get_session
from models import PaperScoreDB
from schemas import Paper, PaperScore, ScoreRequest, TrendDataPoint, TrendResponse, SummarizeRequest, SummarizeResponse, UploadResponse
from pydantic import BaseModel
from services.arxiv_service import get_arxiv_service
from services.scoring_agent import score_paper, convert_5_to_100_scale
from services.simple_score import score_paper_simple
from services.background_tasks import setup_scheduler, auto_score_recent_papers, get_scheduler_stats
from services.summarize import generate_chinese_summary
from services.cache import get_cache, CacheValidator
from services.upload_parser import parse_uploaded_file
from settings import get_settings
from routes.writer import router as writer_router
from routes.auth import router as auth_router
from routes.papers import router as papers_router
from routes.latex import router as latex_router
from routes.favorites import router as favorites_router
from routes.scoring import router as scoring_router
from routes.web_score import router as web_score_router
from routes.papers_list import router as papers_list_router
from routes.chat import router as chat_router

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

settings = get_settings()

# Simple in-memory rate limiting
rate_limit_store = defaultdict(list)

# Create uploads directory
UPLOAD_DIR = Path("./backend/uploads")
UPLOAD_DIR.mkdir(exist_ok=True, parents=True)


def check_rate_limit(ip: str) -> bool:
    """Check if IP has exceeded rate limit"""
    now = time.time()
    minute_ago = now - 60

    # Clean old entries
    rate_limit_store[ip] = [ts for ts in rate_limit_store[ip] if ts > minute_ago]

    # Check limit
    if len(rate_limit_store[ip]) >= settings.rate_limit_per_minute:
        return False

    # Add new request
    rate_limit_store[ip].append(now)
    return True


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan event handler"""
    import asyncio

    logger.info("Initializing database...")
    await init_db()

    # Setup and start background scheduler
    scheduler = setup_scheduler(app)
    scheduler.start()
    logger.info("Background scheduler started")

    # Start warmup task (runs after 60 seconds)
    async def warmup_scoring():
        await asyncio.sleep(60)
        logger.info("Starting warmup scoring task...")
        try:
            scored = await auto_score_recent_papers(max_papers=20, categories=['cs.AI', 'cs.LG'])
            logger.info(f"Warmup scoring completed: {scored} papers scored")
        except Exception as e:
            logger.error(f"Error in warmup scoring: {e}")

    asyncio.create_task(warmup_scoring())
    logger.info("Warmup task scheduled (runs in 60 seconds)")

    logger.info("Application startup complete")
    yield

    # Shutdown scheduler
    scheduler.shutdown()
    logger.info("Application shutdown")


# Create FastAPI app
app = FastAPI(
    title="Paper Agent API",
    description="API for arXiv paper fetching and scoring (v3.0 - 100-point scale)",
    version="3.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files for uploads
app.mount("/static/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")

# Include all API routes
app.include_router(writer_router)
app.include_router(auth_router)
app.include_router(papers_router)
app.include_router(latex_router)
app.include_router(favorites_router)
# app.include_router(scoring_router)  # leaderboard_scoring_hanszhao多体系评分路由（已禁用，使用简单评分系统）
app.include_router(web_score_router)  # 网站简单评分路由
app.include_router(papers_list_router)  # 论文列表路由（带评分和中文摘要）
app.include_router(chat_router)  # AI助手聊天路由


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    """Rate limiting middleware"""
    client_ip = request.client.host if request.client else "unknown"

    # Skip rate limiting for health check
    if request.url.path == "/health":
        return await call_next(request)

    if not check_rate_limit(client_ip):
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded. Please try again later."
        )

    response = await call_next(request)
    return response


@app.middleware("http")
async def etag_middleware(request: Request, call_next):
    """
    ETag middleware for caching GET requests

    Generates ETag based on response content hash
    Supports If-None-Match conditional requests
    """
    # Only apply to GET requests on specific endpoints
    cacheable_paths = ["/api/arxiv/today", "/api/papers/search", "/api/papers/top", "/api/papers/trending"]

    if request.method != "GET" or not any(request.url.path.startswith(path) for path in cacheable_paths):
        return await call_next(request)

    # Check If-None-Match header
    if_none_match = request.headers.get("If-None-Match")

    # Get response
    response = await call_next(request)

    # Only process successful JSON responses
    if response.status_code == 200:
        # Read response body
        response_body = b""
        async for chunk in response.body_iterator:
            response_body += chunk

        # Generate ETag from content hash
        etag = hashlib.md5(response_body).hexdigest()

        # Check if client has cached version
        if if_none_match == etag:
            from fastapi.responses import Response
            return Response(status_code=304, headers={"ETag": etag})

        # Return response with ETag
        from fastapi.responses import Response
        return Response(
            content=response_body,
            status_code=response.status_code,
            headers={
                **dict(response.headers),
                "ETag": etag,
                "Cache-Control": "private, max-age=300"  # 5 minutes
            },
            media_type=response.media_type
        )

    return response


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Paper Agent API v3.0",
        "version": "3.0.0",
        "features": ["100-point scale scoring", "File upload support"],
        "endpoints": {
            "arxiv_today": "/api/arxiv/today",
            "upload": "/api/upload",
            "score_paper": "/api/score",
            "get_score": "/api/score/{paper_id}",
            "trends": "/api/score/trends",
            "summarize": "/api/summarize",
            "admin_flush": "/api/admin/flush-cache"
        }
    }


@app.get("/health")
async def health():
    """Health check endpoint with scheduler status"""
    from services.daily_cache import get_cache_stats as get_daily_cache_stats

    stats = get_scheduler_stats()
    cache = get_cache()
    daily_stats = get_daily_cache_stats()

    return {
        "status": "healthy",
        "version": "3.0.0",
        "timestamp": datetime.utcnow().isoformat(),
        "scheduler_last_run_at": stats["last_run_at"],
        "last_scored_count": stats["last_scored_count"],
        "cache_size": cache.size(),
        "daily_cache": {
            "last_cache_run": daily_stats["last_cache_run"],
            "last_cache_count": daily_stats["last_cache_count"],
            "last_score_run": daily_stats["last_score_run"],
            "last_score_count": daily_stats["last_score_count"]
        }
    }


@app.post("/api/upload", response_model=UploadResponse)
async def upload_paper(
    file: UploadFile = File(...),
    title: Optional[str] = Form(None),
    abstract: Optional[str] = Form(None)
):
    """
    上传论文文件并解析（v3.0新功能）

    支持格式：PDF, DOCX, Markdown, TXT
    最大20MB

    Args:
        file: 上传的文件
        title: 可选，论文标题（若不提供则自动提取）
        abstract: 可选，论文摘要（若不提供则自动生成）

    Returns:
        UploadResponse with upload_id, title, abstract, word_count
    """
    try:
        # 生成唯一ID
        upload_id = f"upload_{uuid.uuid4().hex[:12]}"

        # 保存文件
        file_ext = Path(file.filename).suffix.lower()
        file_path = UPLOAD_DIR / f"{upload_id}{file_ext}"

        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        logger.info(f"File uploaded: {upload_id}{file_ext} ({file.filename})")

        # 解析文件
        result = await parse_uploaded_file(
            str(file_path),
            file.filename,
            prefer_title=title,
            prefer_abstract=abstract
        )

        if not result["success"]:
            # 删除失败的文件
            file_path.unlink(missing_ok=True)
            raise HTTPException(
                status_code=400,
                detail=result["error"]
            )

        return UploadResponse(
            success=True,
            upload_id=upload_id,
            title=result["title"],
            abstract=result["abstract"],
            word_count=result["word_count"],
            error=None
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Upload error: {e}")
        raise HTTPException(status_code=500, detail=f"上传失败: {str(e)}")


@app.post("/api/admin/trigger-scoring")
async def trigger_scoring():
    """
    Manually trigger automatic paper scoring (admin only)

    Returns:
        Status message
    """
    try:
        # Run scoring in background
        import asyncio
        asyncio.create_task(auto_score_recent_papers(max_papers=20))
        logger.info("Manual scoring task triggered")
        return {
            "status": "success",
            "message": "Automatic scoring task started in background"
        }
    except Exception as e:
        logger.error(f"Error triggering scoring: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/admin/flush-cache")
async def flush_cache(request: Request):
    """
    清空所有缓存（需要管理员令牌）

    Headers:
        X-Admin-Token: 管理员令牌

    Returns:
        清理状态信息
    """
    # 验证管理员令牌
    admin_token = request.headers.get("X-Admin-Token")
    expected_token = settings.admin_token if hasattr(settings, 'admin_token') else None

    if not expected_token or admin_token != expected_token:
        logger.warning("Unauthorized cache flush attempt")
        raise HTTPException(status_code=403, detail="Forbidden: Invalid or missing admin token")

    try:
        # 清空内存缓存
        cache = get_cache()
        cache_size_before = cache.size()
        cache.clear()

        logger.info(f"Cache flushed: {cache_size_before} entries cleared")

        return {
            "status": "success",
            "message": "All caches cleared",
            "entries_cleared": cache_size_before,
            "timestamp": datetime.utcnow().isoformat()
        }

    except Exception as e:
        logger.error(f"Error flushing cache: {e}")
        raise HTTPException(status_code=500, detail=f"Error flushing cache: {str(e)}")


@app.get("/api/admin/export-scores")
async def export_scores(
    request: Request,
    days: int = Query(30, ge=1, le=365),
    session: AsyncSession = Depends(get_session)
):
    """
    导出评分数据为 JSONL 格式（需要管理员令牌）

    Args:
        days: 导出最近N天的数据（默认30天）

    Headers:
        X-Admin-Token: 管理员令牌

    Returns:
        JSONL 文件（每行一个JSON对象）
    """
    # 验证管理员令牌
    admin_token = request.headers.get("X-Admin-Token")
    expected_token = settings.admin_token if hasattr(settings, 'admin_token') else None

    if not expected_token or admin_token != expected_token:
        logger.warning("Unauthorized export attempt")
        raise HTTPException(status_code=403, detail="Forbidden: Invalid or missing admin token")

    try:
        # 计算时间范围
        time_threshold = datetime.utcnow() - timedelta(days=days)

        # 查询评分记录
        stmt = select(PaperScoreDB).where(
            PaperScoreDB.created_at >= time_threshold
        ).order_by(PaperScoreDB.created_at.desc())

        result = await session.execute(stmt)
        scores = result.scalars().all()

        # 生成 JSONL 内容
        lines = []
        for score in scores:
            # 自动转换旧数据到100分制
            score_data = score.scores
            if score_data.get("schema_version") != "2.0":
                score_data = convert_5_to_100_scale(score_data)

            lines.append(json.dumps({
                "id": score.id,
                "arxiv_id": score.arxiv_id,
                "scores": score_data,
                "weights": score.weights,
                "weighted_total": score.weighted_total,
                "created_at": score.created_at.isoformat()
            }, ensure_ascii=False))

        content = "\n".join(lines)

        logger.info(f"Exported {len(scores)} scores from last {days} days")

        from fastapi.responses import Response
        return Response(
            content=content,
            media_type="application/x-ndjson",
            headers={
                "Content-Disposition": f'attachment; filename="paper_scores_{days}d_{datetime.utcnow().strftime("%Y%m%d")}.jsonl"'
            }
        )

    except Exception as e:
        logger.error(f"Error exporting scores: {e}")
        raise HTTPException(status_code=500, detail=f"Error exporting scores: {str(e)}")


@app.get("/api/arxiv/today", response_model=list[Paper])
async def get_today_papers(
    categories: Optional[str] = None,
    max_results: int = 100,
    recent: bool = False
):
    """
    Fetch papers from arXiv published or updated today

    Args:
        categories: Comma-separated list of categories (e.g., "cs.AI,cs.LG")
        max_results: Maximum number of results (default: 100)
        recent: If True, fetch recent papers without date filtering (for testing)

    Returns:
        List of Paper objects
    """
    try:
        # Parse categories
        category_list = None
        if categories:
            category_list = [cat.strip() for cat in categories.split(",")]

        # Fetch papers
        arxiv_service = get_arxiv_service()

        if recent:
            # Fetch recent papers without date filter
            papers = await arxiv_service.fetch_recent_papers(
                categories=category_list,
                max_results=max_results
            )
            logger.info(f"Fetched {len(papers)} recent papers")
        else:
            papers = await arxiv_service.fetch_today_papers(
                categories=category_list,
                max_results=max_results
            )
            logger.info(f"Fetched {len(papers)} papers for today")

        return papers

    except Exception as e:
        logger.error(f"Error fetching papers: {e}")
        raise HTTPException(status_code=500, detail=f"Error fetching papers: {str(e)}")


@app.post("/api/score", response_model=PaperScore)
async def create_score(
    request: ScoreRequest,
    force: bool = False,
    background_tasks: BackgroundTasks = None,
    session: AsyncSession = Depends(get_session)
):
    """
    Score a paper using GLM-4V agent (100-point scale, v3.0)

    Supports:
    - arXiv papers (via paper_id = arxiv_id)
    - Uploaded papers (via paper_id = upload_id, with title/abstract)

    Args:
        request: Score request with paper_id (arXiv ID or upload_id), optional title/abstract
        force: If True, bypass cache and force re-scoring (default: False)

    Returns:
        PaperScore with 100-point scale scores
    """
    try:
        paper_id = request.paper_id
        is_upload = paper_id.startswith("upload_")

        # 如果不是强制刷新，检查缓存
        if not force:
            stmt = select(PaperScoreDB).where(
                PaperScoreDB.arxiv_id == paper_id
            ).order_by(PaperScoreDB.created_at.desc()).limit(1)
            result = await session.execute(stmt)
            existing_score = result.scalars().first()

            if existing_score:
                time_diff = (datetime.utcnow() - existing_score.created_at).total_seconds()

                if time_diff < 3600:
                    # 兼容旧数据：自动转换5分制到100分制
                    score_data = existing_score.scores
                    schema_version = score_data.get("schema_version", "1.0")

                    if schema_version != "2.0":
                        logger.info(f"Converting cached score from 5-scale to 100-scale for {paper_id}")
                        score_data = convert_5_to_100_scale(score_data)
                        # 重新计算加权总分
                        weighted_total = 0.0
                        for dimension, weight in existing_score.weights.items():
                            if dimension in score_data["scores"]:
                                dim_score = score_data["scores"][dimension].get("score", 0)
                                weighted_total += dim_score * weight
                        weighted_total = round(weighted_total, 1)
                    else:
                        weighted_total = existing_score.weighted_total

                    cached_paper_score = PaperScore(
                        id=existing_score.id,
                        arxiv_id=existing_score.arxiv_id,
                        scores=score_data,
                        weights=existing_score.weights,
                        weighted_total=weighted_total,
                        created_at=existing_score.created_at
                    )

                    if CacheValidator.validate_score(cached_paper_score):
                        logger.info(f"Returning cached score for {paper_id} (100-scale)")
                        return cached_paper_score
                    else:
                        logger.warning(f"Invalid cached score for {paper_id}, will re-score")

        # Force=True 或缓存无效，重新评分
        if force:
            logger.info(f"Force scoring requested for {paper_id}")

        # 获取或构造Paper对象
        if is_upload:
            # 用户上传的文件
            if not request.title or not request.abstract:
                raise HTTPException(
                    status_code=400,
                    detail="上传文件评分需要提供 title 和 abstract"
                )

            paper = Paper(
                arxiv_id=paper_id,
                title=request.title,
                authors=["用户上传"],
                summary=request.abstract,
                primary_category="user-upload",
                categories=["user-upload"],
                pdf_url="",
                link="",
                published=datetime.utcnow(),
                updated=datetime.utcnow()
            )
            logger.info(f"Scoring uploaded paper: {paper_id}")
        else:
            # arXiv 论文
            arxiv_service = get_arxiv_service()
            paper = await arxiv_service.fetch_paper_by_id(paper_id)

            if not paper:
                raise HTTPException(
                    status_code=404,
                    detail=f"Paper {paper_id} not found on arXiv"
                )

        # 使用提供的权重或默认权重
        weights = request.weights or settings.default_weights

        # 使用简单评分系统（不涉及leaderboard_scoring_hanszhao）
        logger.info(f"Using simple scoring for {paper_id}")
        score_result = await score_paper_simple(
            title=paper.title,
            abstract=paper.summary,
            arxiv_id=paper_id,
            weights=weights
        )

        # 构造PaperScore对象
        paper_score = PaperScore(
            id=None,
            arxiv_id=score_result["arxiv_id"],
            scores={
                "schema_version": "2.0",
                "paper_id": score_result["arxiv_id"],
                "scores": score_result["scores"],
                "overall_comment": score_result["overall_assessment"],
                "recommendation": score_result["recommendation"],
                "highlights": ["简单评分"],
                "risks": ["简单评分"],
                "evidence_spans": []
            },
            weights=score_result["weights"],
            weighted_total=score_result["weighted_score"],
            created_at=datetime.utcnow()
        )

        # 验证评分
        if not CacheValidator.validate_score(paper_score):
            logger.error(f"Generated invalid score for {paper_id}")
            raise HTTPException(
                status_code=502,
                detail="Generated score failed validation"
            )

        # 保存到数据库
        db_score = PaperScoreDB(
            arxiv_id=paper_score.arxiv_id,
            scores=paper_score.scores,
            weights=paper_score.weights,
            weighted_total=paper_score.weighted_total,
            created_at=paper_score.created_at
        )
        session.add(db_score)
        await session.commit()
        await session.refresh(db_score)

        logger.info(f"Scored paper {paper_id} (100-scale): {paper_score.weighted_total}/100")

        return PaperScore(
            id=db_score.id,
            arxiv_id=db_score.arxiv_id,
            scores=db_score.scores,
            weights=db_score.weights,
            weighted_total=db_score.weighted_total,
            created_at=db_score.created_at
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error scoring paper: {e}")
        raise HTTPException(status_code=500, detail=f"评分失败: {str(e)}")


class BatchScoreRequest(BaseModel):
    """Batch scoring request"""
    paper_ids: list[str]
    weights: Optional[dict[str, float]] = None


class BatchScoreResult(BaseModel):
    """Single paper score result in batch"""
    paper_id: str
    success: bool
    score: Optional[PaperScore] = None
    error: Optional[str] = None


class BatchScoreResponse(BaseModel):
    """Batch scoring response"""
    total: int
    successful: int
    failed: int
    results: list[BatchScoreResult]


@app.post("/api/score/batch", response_model=BatchScoreResponse)
async def batch_score_papers(
    request: BatchScoreRequest,
    session: AsyncSession = Depends(get_session)
):
    """
    批量评分论文（串行处理，防止API速率限制）

    Args:
        request: BatchScoreRequest with paper_ids and optional weights

    Returns:
        BatchScoreResponse with results for each paper
    """
    import asyncio

    results = []
    successful = 0
    failed = 0

    logger.info(f"Starting batch scoring for {len(request.paper_ids)} papers")

    # 串行处理每篇论文，防止触发API速率限制
    for paper_id in request.paper_ids:
        try:
            # 构造ScoreRequest
            score_request = ScoreRequest(
                paper_id=paper_id,
                weights=request.weights
            )

            # 调用单个评分API（内部逻辑）
            is_upload = paper_id.startswith("upload_")

            # 检查缓存
            stmt = select(PaperScoreDB).where(
                PaperScoreDB.arxiv_id == paper_id
            ).order_by(PaperScoreDB.created_at.desc()).limit(1)
            result = await session.execute(stmt)
            existing_score = result.scalars().first()

            if existing_score:
                time_diff = (datetime.utcnow() - existing_score.created_at).total_seconds()
                if time_diff < 3600:
                    # 返回缓存结果
                    score_data = existing_score.scores
                    if score_data.get("schema_version") != "2.0":
                        score_data = convert_5_to_100_scale(score_data)
                        weighted_total = 0.0
                        for dimension, weight in existing_score.weights.items():
                            if dimension in score_data["scores"]:
                                dim_score = score_data["scores"][dimension].get("score", 0)
                                weighted_total += dim_score * weight
                        weighted_total = round(weighted_total, 1)
                    else:
                        weighted_total = existing_score.weighted_total

                    paper_score = PaperScore(
                        id=existing_score.id,
                        arxiv_id=existing_score.arxiv_id,
                        scores=score_data,
                        weights=existing_score.weights,
                        weighted_total=weighted_total,
                        created_at=existing_score.created_at
                    )

                    results.append(BatchScoreResult(
                        paper_id=paper_id,
                        success=True,
                        score=paper_score
                    ))
                    successful += 1
                    logger.info(f"Batch: Using cached score for {paper_id}")
                    continue

            # 需要重新评分
            if is_upload:
                # 上传文件需要从数据库获取信息
                # 这里简化处理，跳过
                raise ValueError("Batch scoring for uploaded files requires title/abstract")
            else:
                # 从arXiv获取论文
                arxiv_service = get_arxiv_service()
                paper = await arxiv_service.fetch_paper_by_id(paper_id)

                if not paper:
                    raise ValueError(f"Paper {paper_id} not found on arXiv")

                # 评分
                weights = request.weights or settings.default_weights
                paper_score = await score_paper(paper, weights)

                # 保存到数据库
                db_score = PaperScoreDB(
                    arxiv_id=paper_score.arxiv_id,
                    scores=paper_score.scores,
                    weights=paper_score.weights,
                    weighted_total=paper_score.weighted_total,
                    created_at=paper_score.created_at
                )
                session.add(db_score)
                await session.commit()
                await session.refresh(db_score)

                results.append(BatchScoreResult(
                    paper_id=paper_id,
                    success=True,
                    score=PaperScore(
                        id=db_score.id,
                        arxiv_id=db_score.arxiv_id,
                        scores=db_score.scores,
                        weights=db_score.weights,
                        weighted_total=db_score.weighted_total,
                        created_at=db_score.created_at
                    )
                ))
                successful += 1
                logger.info(f"Batch: Scored paper {paper_id}: {paper_score.weighted_total}/100")

            # 串行限速：每篇论文之间等待2秒
            await asyncio.sleep(2)

        except Exception as e:
            logger.error(f"Batch: Error scoring {paper_id}: {e}")
            results.append(BatchScoreResult(
                paper_id=paper_id,
                success=False,
                error=str(e)
            ))
            failed += 1

    logger.info(f"Batch scoring completed: {successful} successful, {failed} failed")

    return BatchScoreResponse(
        total=len(request.paper_ids),
        successful=successful,
        failed=failed,
        results=results
    )


@app.get("/api/score/{paper_id}", response_model=PaperScore)
async def get_score(
    paper_id: str,
    session: AsyncSession = Depends(get_session)
):
    """
    Get the latest score for a paper (supports arXiv ID or upload_id)

    Args:
        paper_id: arXiv paper ID or upload_id

    Returns:
        PaperScore with detailed scores (100-point scale)
    """
    try:
        stmt = select(PaperScoreDB).where(
            PaperScoreDB.arxiv_id == paper_id
        ).order_by(PaperScoreDB.created_at.desc())

        result = await session.execute(stmt)
        db_score = result.scalar_one_or_none()

        if not db_score:
            raise HTTPException(
                status_code=404,
                detail=f"No score found for paper {paper_id}"
            )

        # 兼容旧数据：自动转换5分制到100分制
        score_data = db_score.scores
        schema_version = score_data.get("schema_version", "1.0")

        if schema_version != "2.0":
            logger.info(f"Converting score from 5-scale to 100-scale for {paper_id}")
            score_data = convert_5_to_100_scale(score_data)
            # 重新计算加权总分
            weighted_total = 0.0
            for dimension, weight in db_score.weights.items():
                if dimension in score_data["scores"]:
                    dim_score = score_data["scores"][dimension].get("score", 0)
                    weighted_total += dim_score * weight
            weighted_total = round(weighted_total, 1)
        else:
            weighted_total = db_score.weighted_total

        return PaperScore(
            id=db_score.id,
            arxiv_id=db_score.arxiv_id,
            scores=score_data,
            weights=db_score.weights,
            weighted_total=weighted_total,
            created_at=db_score.created_at
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving score: {e}")
        raise HTTPException(status_code=500, detail=f"Error retrieving score: {str(e)}")


@app.post("/api/summarize", response_model=SummarizeResponse)
async def summarize_paper_endpoint(request: SummarizeRequest):
    """
    Generate Chinese summary for a paper

    Args:
        request: SummarizeRequest with title and abstract

    Returns:
        SummarizeResponse with Chinese summary (4-6 sentences)
    """
    try:
        # Validate inputs
        if not request.title or not request.abstract:
            raise HTTPException(
                status_code=400,
                detail="Both title and abstract are required"
            )

        # Generate summary with timeout
        summary = await generate_chinese_summary(
            title=request.title,
            abstract=request.abstract
        )

        if not summary:
            raise HTTPException(
                status_code=502,
                detail="Failed to generate summary from GLM API"
            )

        logger.info(f"Generated Chinese summary for: {request.title[:50]}...")
        return SummarizeResponse(summary_zh=summary)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in summarize endpoint: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error generating summary: {str(e)}"
        )


@app.get("/api/papers/trending/24h")
async def get_trending_papers_24h(
    limit: int = 20,
    session: AsyncSession = Depends(get_session)
):
    """
    Get trending papers from the last 24 hours (pre-scored, 100-point scale)

    Args:
        limit: Maximum number of papers to return (default: 20)

    Returns:
        List of scored papers with their details
    """
    try:
        # Calculate 24 hours ago
        time_threshold = datetime.utcnow() - timedelta(hours=24)

        # Query papers scored in last 24 hours, ordered by score
        stmt = select(PaperScoreDB).where(
            PaperScoreDB.created_at >= time_threshold
        ).order_by(desc(PaperScoreDB.weighted_total)).limit(limit)

        result = await session.execute(stmt)
        scored_papers = result.scalars().all()

        # Fetch paper details
        arxiv_service = get_arxiv_service()
        papers_with_scores = []

        for db_score in scored_papers:
            # 自动转换旧数据
            score_data = db_score.scores
            if score_data.get("schema_version") != "2.0":
                score_data = convert_5_to_100_scale(score_data)
                weighted_total = db_score.weighted_total * 20
            else:
                weighted_total = db_score.weighted_total

            # Fetch paper from arXiv (skip uploads)
            if not db_score.arxiv_id.startswith("upload_"):
                paper = await arxiv_service.fetch_paper_by_id(db_score.arxiv_id)
                if paper:
                    papers_with_scores.append({
                        "paper": paper,
                        "score": {
                            "id": db_score.id,
                            "arxiv_id": db_score.arxiv_id,
                            "scores": score_data,
                            "weights": db_score.weights,
                            "weighted_total": weighted_total,
                            "created_at": db_score.created_at.isoformat()
                        }
                    })

        logger.info(f"Returning {len(papers_with_scores)} trending papers (24h, 100-scale)")
        return {
            "time_range": "24h",
            "count": len(papers_with_scores),
            "papers": papers_with_scores
        }

    except Exception as e:
        logger.error(f"Error getting trending papers: {e}")
        raise HTTPException(status_code=500, detail=f"Error getting trending papers: {str(e)}")


@app.get("/api/papers/top/7d")
async def get_top_papers_7d(
    limit: int = 20,
    session: AsyncSession = Depends(get_session)
):
    """
    Get top papers from the last 7 days (pre-scored, 100-point scale)

    Args:
        limit: Maximum number of papers to return (default: 20)

    Returns:
        List of top-scored papers with their details
    """
    try:
        # Calculate 7 days ago
        time_threshold = datetime.utcnow() - timedelta(days=7)

        # Query papers scored in last 7 days, ordered by score
        stmt = select(PaperScoreDB).where(
            PaperScoreDB.created_at >= time_threshold
        ).order_by(desc(PaperScoreDB.weighted_total)).limit(limit)

        result = await session.execute(stmt)
        scored_papers = result.scalars().all()

        # Fetch paper details
        arxiv_service = get_arxiv_service()
        papers_with_scores = []

        for db_score in scored_papers:
            # 自动转换旧数据
            score_data = db_score.scores
            if score_data.get("schema_version") != "2.0":
                score_data = convert_5_to_100_scale(score_data)
                weighted_total = db_score.weighted_total * 20
            else:
                weighted_total = db_score.weighted_total

            # Fetch paper from arXiv (skip uploads)
            if not db_score.arxiv_id.startswith("upload_"):
                paper = await arxiv_service.fetch_paper_by_id(db_score.arxiv_id)
                if paper:
                    papers_with_scores.append({
                        "paper": paper,
                        "score": {
                            "id": db_score.id,
                            "arxiv_id": db_score.arxiv_id,
                            "scores": score_data,
                            "weights": db_score.weights,
                            "weighted_total": weighted_total,
                            "created_at": db_score.created_at.isoformat()
                        }
                    })

        logger.info(f"Returning {len(papers_with_scores)} top papers (7d, 100-scale)")
        return {
            "time_range": "7d",
            "count": len(papers_with_scores),
            "papers": papers_with_scores
        }

    except Exception as e:
        logger.error(f"Error getting top papers: {e}")
        raise HTTPException(status_code=500, detail=f"Error getting top papers: {str(e)}")


@app.get("/api/score/trends/data", response_model=TrendResponse)
async def get_score_trends(
    days: int = 7,
    category: Optional[str] = None,
    session: AsyncSession = Depends(get_session)
):
    """
    Get scoring trends over time (100-point scale)

    Args:
        days: Number of days to look back (default: 7)
        category: Optional category filter

    Returns:
        Trend data with daily average scores (100-point scale)
    """
    try:
        # Calculate date range
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=days)

        # Query scores in date range
        stmt = select(PaperScoreDB).where(
            PaperScoreDB.created_at >= start_date
        ).order_by(PaperScoreDB.created_at)

        result = await session.execute(stmt)
        scores = result.scalars().all()

        # Group by date and calculate averages (convert to 100-scale)
        daily_scores = defaultdict(list)
        for score in scores:
            date_key = score.created_at.date().isoformat()
            # 自动转换旧数据
            if score.scores.get("schema_version") != "2.0":
                weighted_total = score.weighted_total * 20
            else:
                weighted_total = score.weighted_total
            daily_scores[date_key].append(weighted_total)

        # Build trend data
        trend_data = []
        for date_key in sorted(daily_scores.keys()):
            scores_list = daily_scores[date_key]
            trend_data.append(
                TrendDataPoint(
                    date=date_key,
                    average_score=round(sum(scores_list) / len(scores_list), 1),
                    count=len(scores_list)
                )
            )

        return TrendResponse(
            category=category,
            period_days=days,
            data=trend_data
        )

    except Exception as e:
        logger.error(f"Error retrieving trends: {e}")
        raise HTTPException(status_code=500, detail=f"Error retrieving trends: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
