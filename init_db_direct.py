"""
直接创建数据库表
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from sqlmodel import SQLModel, create_engine
from models import (
    PaperScoreDB,
    PaperCache,
    User,
    Paper,
    PaperFile,
    PaperTag,
    PaperTagMap,
    Favorite,
    Vote,
    Comment,
    ScoreRun,
    DailyPaperCache
)

# 使用同步引擎创建表
DATABASE_URL = "sqlite:///backend/paper_agent.db"
engine = create_engine(DATABASE_URL, echo=True)

print("正在创建所有表...")
SQLModel.metadata.create_all(engine)
print("✅ 数据库表创建成功！")

# 验证表
from sqlalchemy import inspect
inspector = inspect(engine)
tables = inspector.get_table_names()
print(f"\n创建的表: {tables}")

# 验证 daily_paper_cache 的列
if 'daily_paper_cache' in tables:
    columns = inspector.get_columns('daily_paper_cache')
    print(f"\ndaily_paper_cache 的列:")
    for col in columns:
        print(f"  - {col['name']}: {col['type']}")
