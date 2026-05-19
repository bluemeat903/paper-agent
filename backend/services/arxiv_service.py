"""
arXiv paper fetching service using the official arxiv library
"""
import arxiv
import logging
from datetime import datetime, time, timedelta
from typing import Optional
from zoneinfo import ZoneInfo
from schemas import Paper
from settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class ArxivService:
    """Service for fetching papers from arXiv with caching"""

    def __init__(self):
        self.timezone = ZoneInfo(settings.timezone)
        # Create arxiv client with optimized settings
        self.client = arxiv.Client(
            page_size=100,
            delay_seconds=0.5,  # Faster than default 3 seconds
            num_retries=3
        )
        # Simple in-memory cache with expiry
        self._cache = {}
        self._cache_duration = timedelta(minutes=5)  # Cache for 5 minutes

    def _result_to_paper(self, result: arxiv.Result) -> Paper:
        """Convert arxiv.Result to Paper schema"""
        return Paper(
            arxiv_id=result.get_short_id(),
            title=result.title,
            authors=[author.name for author in result.authors],
            summary=result.summary,
            primary_category=result.primary_category,
            categories=result.categories,
            pdf_url=result.pdf_url or f"https://arxiv.org/pdf/{result.get_short_id()}.pdf",
            link=result.entry_id,
            published=result.published.isoformat(),
            updated=result.updated.isoformat()
        )

    def _get_cache_key(self, prefix: str, categories: Optional[list[str]], max_results: int) -> str:
        """Generate cache key"""
        cat_str = ",".join(sorted(categories)) if categories else "default"
        return f"{prefix}:{cat_str}:{max_results}"

    def _get_cached(self, key: str) -> Optional[list[Paper]]:
        """Get cached results if still valid"""
        if key in self._cache:
            cached_time, cached_data = self._cache[key]
            if datetime.now() - cached_time < self._cache_duration:
                logger.info(f"Using cached results for {key}")
                return cached_data
            else:
                # Remove expired cache
                del self._cache[key]
        return None

    def _set_cache(self, key: str, data: list[Paper]):
        """Store results in cache"""
        self._cache[key] = (datetime.now(), data)

    def _is_today(self, dt: datetime) -> bool:
        """Check if datetime is within today's range in configured timezone"""
        # Convert to local timezone
        local_dt = dt.astimezone(self.timezone)

        # Get today's date range in local timezone
        now = datetime.now(self.timezone)
        today_start = datetime.combine(now.date(), time.min, tzinfo=self.timezone)
        today_end = datetime.combine(now.date(), time.max, tzinfo=self.timezone)

        return today_start <= local_dt <= today_end

    async def fetch_today_papers(
        self,
        categories: Optional[list[str]] = None,
        max_results: int = 100
    ) -> list[Paper]:
        """
        Fetch papers from arXiv that were published or updated today

        Args:
            categories: List of arXiv categories to filter (e.g., ["cs.AI", "cs.LG"])
            max_results: Maximum number of results to fetch

        Returns:
            List of Paper objects filtered to today's date
        """
        # Build query
        if categories:
            cat_query = " OR ".join([f"cat:{cat}" for cat in categories])
            query = cat_query
        else:
            # Default to popular CS categories
            default_cats = ["cs.AI", "cs.LG", "cs.CV", "cs.CL", "cs.NE", "cs.RO"]
            cat_query = " OR ".join([f"cat:{cat}" for cat in default_cats])
            query = cat_query

        logger.info(f"Fetching today's arXiv papers with query: {query}")

        # Create search with more results since we'll filter by date
        search = arxiv.Search(
            query=query,
            max_results=max_results * 2,
            sort_by=arxiv.SortCriterion.LastUpdatedDate,
            sort_order=arxiv.SortOrder.Descending
        )

        # Fetch and filter papers
        papers = []
        try:
            for result in self.client.results(search):
                # Check if published or updated today
                if self._is_today(result.published) or self._is_today(result.updated):
                    paper = self._result_to_paper(result)
                    papers.append(paper)

                    if len(papers) >= max_results:
                        break
        except Exception as e:
            logger.error(f"Error fetching today's papers: {e}")

        logger.info(f"Found {len(papers)} papers for today ({settings.timezone})")
        return papers

    async def fetch_recent_papers(
        self,
        categories: Optional[list[str]] = None,
        max_results: int = 100
    ) -> list[Paper]:
        """
        Fetch recent papers from arXiv without date filtering (with caching)

        Args:
            categories: List of arXiv categories to filter (e.g., ["cs.AI", "cs.LG"])
            max_results: Maximum number of results to return

        Returns:
            List of Paper objects sorted by update date
        """
        # Check cache first
        cache_key = self._get_cache_key("recent", categories, max_results)
        cached_result = self._get_cached(cache_key)
        if cached_result is not None:
            return cached_result

        # Build query
        if categories:
            cat_query = " OR ".join([f"cat:{cat}" for cat in categories])
            query = cat_query
        else:
            # Default to popular CS categories
            default_cats = ["cs.AI", "cs.LG", "cs.CV", "cs.CL", "cs.NE", "cs.RO"]
            cat_query = " OR ".join([f"cat:{cat}" for cat in default_cats])
            query = cat_query

        logger.info(f"Fetching recent arXiv papers with query: {query}")

        # Create search
        search = arxiv.Search(
            query=query,
            max_results=max_results,
            sort_by=arxiv.SortCriterion.LastUpdatedDate,
            sort_order=arxiv.SortOrder.Descending
        )

        # Fetch papers
        papers = []
        try:
            for result in self.client.results(search):
                paper = self._result_to_paper(result)
                papers.append(paper)

                if len(papers) >= max_results:
                    break
        except Exception as e:
            logger.error(f"Error fetching recent papers: {e}")

        logger.info(f"Found {len(papers)} recent papers")

        # Cache the result
        self._set_cache(cache_key, papers)

        return papers

    async def fetch_paper_by_id(self, arxiv_id: str) -> Optional[Paper]:
        """
        Fetch a single paper by its arXiv ID

        Args:
            arxiv_id: The arXiv paper ID (e.g., "2510.09608v1" or "2510.09608")

        Returns:
            Paper object if found, None otherwise
        """
        logger.info(f"Fetching paper by ID: {arxiv_id}")

        try:
            # Create search by ID
            search = arxiv.Search(id_list=[arxiv_id])

            # Fetch the paper
            result = next(self.client.results(search), None)

            if result:
                paper = self._result_to_paper(result)
                logger.info(f"Found paper: {paper.title}")
                return paper
            else:
                logger.warning(f"Paper {arxiv_id} not found")
                return None

        except Exception as e:
            logger.error(f"Error fetching paper {arxiv_id}: {e}")
            return None


# Global service instance
_service: Optional[ArxivService] = None


def get_arxiv_service() -> ArxivService:
    """Get or create global arXiv service instance"""
    global _service
    if _service is None:
        _service = ArxivService()
    return _service
