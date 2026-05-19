"""
Tests for arXiv service
"""
import pytest
from datetime import datetime
from zoneinfo import ZoneInfo
from services.arxiv_service import ArxivService


@pytest.fixture
def arxiv_service():
    """Create arXiv service instance"""
    return ArxivService()


def test_is_today(arxiv_service):
    """Test today filtering logic"""
    # Get now in configured timezone
    now = datetime.now(arxiv_service.timezone)

    # Should be true for current time
    assert arxiv_service._is_today(now)

    # Should be true for time earlier today
    earlier_today = now.replace(hour=0, minute=0, second=0)
    assert arxiv_service._is_today(earlier_today)


@pytest.mark.asyncio
async def test_fetch_today_papers(arxiv_service):
    """Test fetching today's papers"""
    # Fetch papers (may be empty depending on time of day)
    papers = await arxiv_service.fetch_today_papers(
        categories=["cs.AI", "cs.LG"],
        max_results=5
    )

    # Should return a list (may be empty)
    assert isinstance(papers, list)

    # If papers found, validate structure
    if papers:
        paper = papers[0]
        assert hasattr(paper, 'arxiv_id')
        assert hasattr(paper, 'title')
        assert hasattr(paper, 'authors')
        assert hasattr(paper, 'summary')
        assert hasattr(paper, 'primary_category')
        assert hasattr(paper, 'categories')
        assert hasattr(paper, 'pdf_url')
        assert hasattr(paper, 'link')
        assert hasattr(paper, 'published')
        assert hasattr(paper, 'updated')

        # Validate types
        assert isinstance(paper.arxiv_id, str)
        assert isinstance(paper.authors, list)
        assert isinstance(paper.categories, list)
        assert isinstance(paper.published, datetime)
        assert isinstance(paper.updated, datetime)


@pytest.mark.asyncio
async def test_category_filtering(arxiv_service):
    """Test category filtering works"""
    papers = await arxiv_service.fetch_today_papers(
        categories=["cs.AI"],
        max_results=10
    )

    # All papers should have cs.AI in their categories
    for paper in papers:
        assert (
            paper.primary_category == "cs.AI" or
            "cs.AI" in paper.categories
        ), f"Paper {paper.arxiv_id} does not match category filter"
