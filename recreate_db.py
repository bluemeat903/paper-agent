"""
重新创建数据库
"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from db import engine, init_db
from sqlmodel import SQLModel

async def main():
    """主函数"""
    print("正在创建数据库表...")
    await init_db()
    print("✅ 数据库创建成功！")

if __name__ == "__main__":
    asyncio.run(main())
