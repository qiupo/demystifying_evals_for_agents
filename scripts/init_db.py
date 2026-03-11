#!/usr/bin/env python3
"""
数据库初始化脚本
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine
from config.settings import settings
from src.models.base import Base


def init_database():
    """初始化数据库，创建所有表"""
    print(f"Initializing database: {settings.database_url}")
    
    engine = create_engine(
        settings.database_url,
        connect_args={"check_same_thread": False} if "sqlite" in settings.database_url else {}
    )
    
    Base.metadata.create_all(bind=engine)
    
    print("Database initialized successfully!")
    print("Created tables:")
    for table in Base.metadata.tables.keys():
        print(f"  - {table}")


if __name__ == "__main__":
    init_database()
