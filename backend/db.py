"""
Database initialization and session management
"""
from sqlmodel import SQLModel, create_engine
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from settings import get_settings

settings = get_settings()

# Create async engine
engine: AsyncEngine = create_async_engine(
    settings.database_url,
    echo=False,
    future=True
)

# Create async session factory
async_session_maker = sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)


async def init_db():
    """Initialize database tables and FTS5 virtual table"""
    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)

        # Create FTS5 virtual table for full-text search
        # Note: SQLModel doesn't support virtual tables, so we use raw SQL
        await conn.execute(text("""
            CREATE VIRTUAL TABLE IF NOT EXISTS papers_fts USING fts5(
                title,
                abstract,
                authors,
                content='papers',
                content_rowid='id'
            )
        """))

        # Create triggers to keep FTS5 in sync with papers table
        await conn.execute(text("""
            CREATE TRIGGER IF NOT EXISTS papers_fts_insert AFTER INSERT ON papers BEGIN
                INSERT INTO papers_fts(rowid, title, abstract, authors)
                VALUES (new.id, new.title, new.abstract, new.authors);
            END
        """))

        await conn.execute(text("""
            CREATE TRIGGER IF NOT EXISTS papers_fts_update AFTER UPDATE ON papers BEGIN
                UPDATE papers_fts SET
                    title = new.title,
                    abstract = new.abstract,
                    authors = new.authors
                WHERE rowid = new.id;
            END
        """))

        await conn.execute(text("""
            CREATE TRIGGER IF NOT EXISTS papers_fts_delete AFTER DELETE ON papers BEGIN
                DELETE FROM papers_fts WHERE rowid = old.id;
            END
        """))


async def get_session() -> AsyncSession:
    """Get database session"""
    async with async_session_maker() as session:
        yield session
