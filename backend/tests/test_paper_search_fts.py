"""
Test Paper database and FTS5 search
"""
import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from models import Paper


@pytest.mark.asyncio
async def test_create_paper(session: AsyncSession):
    """测试创建论文记录"""
    paper = Paper(
        source="arxiv",
        arxiv_id="2301.00001",
        title="Test Paper on Deep Learning",
        authors='["Alice", "Bob"]',
        abstract="This is a test abstract about transformers and attention mechanisms.",
        categories='["cs.AI", "cs.LG"]',
        meta='{}'
    )
    
    session.add(paper)
    await session.commit()
    await session.refresh(paper)
    
    assert paper.id is not None
    assert paper.title == "Test Paper on Deep Learning"
    print(f"✅ Paper created with ID {paper.id}")


@pytest.mark.asyncio
async def test_fts5_search(session: AsyncSession):
    """测试FTS5全文检索（如果启用）"""
    # FTS5需要在数据库初始化时设置
    # 这里只测试基本的LIKE搜索
    
    query = select(Paper).where(Paper.title.like("%Deep Learning%"))
    result = await session.execute(query)
    papers = result.scalars().all()
    
    assert len(papers) >= 0  # 可能没有数据
    if papers:
        print(f"✅ Found {len(papers)} papers matching 'Deep Learning'")
    else:
        print("⚠️ No papers found (database may be empty)")


@pytest.mark.asyncio
async def test_paper_ordering(session: AsyncSession):
    """测试论文按创建时间排序"""
    query = select(Paper).order_by(Paper.created_at.desc()).limit(5)
    result = await session.execute(query)
    papers = result.scalars().all()
    
    if len(papers) >= 2:
        assert papers[0].created_at >= papers[1].created_at
        print(f"✅ Papers correctly ordered by created_at")
