"""
使用async引擎初始化数据库表
"""
import asyncio
import sys

sys.path.insert(0, 'backend')

from db import init_db

async def main():
    print("正在使用async引擎初始化数据库表...")
    await init_db()
    print("✓ 数据库表初始化完成！")

if __name__ == "__main__":
    asyncio.run(main())
