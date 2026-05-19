"""
Database initialization script for Paper Agent v4.0

Creates all tables including:
- paper_scores (existing)
- users, papers, paper_files, paper_tags, paper_tag_map
- favorites, votes, comments
"""
import asyncio
import logging
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

from db import init_db

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def initialize_database():
    """Initialize all database tables"""
    try:
        logger.info("Starting database initialization...")
        
        # Call init_db which creates all tables
        await init_db()
        
        logger.info("✅ Database initialization completed successfully")
        logger.info("All tables created:")
        logger.info("  - paper_scores (scoring system)")
        logger.info("  - users (authentication)")
        logger.info("  - papers (paper database)")
        logger.info("  - paper_files (attachments)")
        logger.info("  - paper_tags (tags)")
        logger.info("  - paper_tag_map (paper-tag mapping)")
        logger.info("  - favorites (user favorites)")
        logger.info("  - votes (user votes)")
        logger.info("  - comments (user comments)")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Database initialization failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """CLI entry point"""
    print("=" * 60)
    print("Paper Agent v4.0 - Database Initialization")
    print("=" * 60)
    print()
    
    # Run initialization
    success = asyncio.run(initialize_database())
    
    if success:
        print()
        print("=" * 60)
        print("✅ Database is ready!")
        print("=" * 60)
        sys.exit(0)
    else:
        print()
        print("=" * 60)
        print("❌ Initialization failed. Check logs for details.")
        print("=" * 60)
        sys.exit(1)


if __name__ == "__main__":
    main()
