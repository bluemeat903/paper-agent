"""
SQLModel database models - 扩展版（包含Users、Papers、PaperFiles等）
"""
from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field, Column, JSON, Relationship

# ========== 原有模型 ==========

class PaperScoreDB(SQLModel, table=True):
    """Database model for paper scores"""
    __tablename__ = "paper_scores"

    id: Optional[int] = Field(default=None, primary_key=True)
    arxiv_id: str = Field(index=True, unique=False)
    scores: dict = Field(sa_column=Column(JSON))
    weights: dict = Field(sa_column=Column(JSON))
    weighted_total: float
    created_at: datetime = Field(default_factory=datetime.utcnow)


class PaperCache(SQLModel, table=True):
    """Cache for fetched papers"""
    __tablename__ = "paper_cache"

    id: Optional[int] = Field(default=None, primary_key=True)
    arxiv_id: str = Field(index=True, unique=True)
    title: str
    authors: str = Field(sa_column=Column(JSON))
    summary: str
    primary_category: str
    categories: str = Field(sa_column=Column(JSON))
    pdf_url: str
    link: str
    published: datetime
    updated: datetime
    fetched_at: datetime = Field(default_factory=datetime.utcnow)


# ========== 新增：用户系统 ==========

class User(SQLModel, table=True):
    """User accounts"""
    __tablename__ = "users"

    id: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(index=True, unique=True)
    password_hash: str
    display_name: str
    role: str = Field(default="user")  # user | admin
    created_at: datetime = Field(default_factory=datetime.utcnow)


# ========== 新增：论文数据库 ==========

class Paper(SQLModel, table=True):
    """Papers database"""
    __tablename__ = "papers"

    id: Optional[int] = Field(default=None, primary_key=True)
    source: str  # arxiv | upload
    arxiv_id: Optional[str] = Field(default=None, index=True)
    title: str = Field(index=True)
    authors: str = Field(sa_column=Column(JSON))
    abstract: str
    categories: str = Field(sa_column=Column(JSON))
    pdf_path: Optional[str] = None
    tex_path: Optional[str] = None
    meta: str = Field(sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=datetime.utcnow)


class PaperFile(SQLModel, table=True):
    """Paper附加文件"""
    __tablename__ = "paper_files"

    id: Optional[int] = Field(default=None, primary_key=True)
    paper_id: int = Field(foreign_key="papers.id", index=True)
    kind: str  # pdf | tex | md | docx
    path: str
    pages: Optional[int] = None
    words: Optional[int] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class PaperTag(SQLModel, table=True):
    """Paper tags"""
    __tablename__ = "paper_tags"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(unique=True, index=True)


class PaperTagMap(SQLModel, table=True):
    """Paper-Tag mapping"""
    __tablename__ = "paper_tag_map"

    id: Optional[int] = Field(default=None, primary_key=True)
    paper_id: int = Field(foreign_key="papers.id", index=True)
    tag_id: int = Field(foreign_key="paper_tags.id", index=True)


# ========== 新增：用户互动 ==========

class Favorite(SQLModel, table=True):
    """User favorites"""
    __tablename__ = "favorites"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    paper_id: int = Field(foreign_key="papers.id", index=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Vote(SQLModel, table=True):
    """User votes (+1 / -1)"""
    __tablename__ = "votes"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    paper_id: int = Field(foreign_key="papers.id", index=True)
    value: int  # +1 or -1
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Comment(SQLModel, table=True):
    """User comments"""
    __tablename__ = "comments"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    paper_id: int = Field(foreign_key="papers.id", index=True)
    body: str  # Markdown, 清洗后的内容
    created_at: datetime = Field(default_factory=datetime.utcnow)


# ========== 新增：评分运行记录 ==========

class ScoreRun(SQLModel, table=True):
    """评分运行记录（多体系评分系统）"""
    __tablename__ = "score_runs"

    id: Optional[int] = Field(default=None, primary_key=True)
    mode: str = Field(index=True)  # SCORE | PD | MT | FINALIZE
    category: Optional[str] = Field(default=None, index=True)
    request_data: dict = Field(sa_column=Column(JSON))  # 原始请求JSON
    raw_scores: dict = Field(sa_column=Column(JSON))  # GLM原始返回
    consensus_scores: dict = Field(sa_column=Column(JSON))  # 共识分数
    calibrated_scores: dict = Field(sa_column=Column(JSON))  # 校准后分数
    consistency_flags: dict = Field(sa_column=Column(JSON))  # 一致性标记
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


# ========== 新增：每日论文缓存系统 ==========

class DailyPaperCache(SQLModel, table=True):
    """每日论文缓存表（用于自动获取和评分）"""
    __tablename__ = "daily_paper_cache"

    id: Optional[int] = Field(default=None, primary_key=True)
    arxiv_id: str = Field(index=True, unique=True)
    title: str
    authors: str = Field(sa_column=Column(JSON))
    abstract: str
    categories: str = Field(sa_column=Column(JSON))
    primary_category: str = Field(index=True)
    pdf_url: str
    published_date: datetime = Field(index=True)

    # 缓存元数据
    cached_at: datetime = Field(default_factory=datetime.utcnow, index=True)
    fetch_date: str = Field(index=True)  # YYYY-MM-DD format

    # 评分状态
    is_scored: bool = Field(default=False, index=True)
    score_id: Optional[int] = Field(default=None, foreign_key="paper_scores.id")
    scored_at: Optional[datetime] = None

    # 中文摘要
    chinese_summary: Optional[str] = None
