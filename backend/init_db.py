#!/usr/bin/env python3
"""
Скрипт для инициализации базы данных
"""
import os
import sys
sys.path.append('/app')

from database import engine, Base
from models import *
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def init_database():
    """Инициализация базы данных с созданием всех таблиц"""
    try:
        logger.info("Создание всех таблиц в базе данных...")
        Base.metadata.create_all(bind=engine)
        logger.info("✅ База данных успешно инициализирована")
        return True
    except Exception as e:
        logger.error(f"❌ Ошибка инициализации базы данных: {e}")
        return False

def drop_all_tables():
    """Удаление всех таблиц (для полной пересборки)"""
    try:
        logger.info("Удаление всех таблиц...")
        Base.metadata.drop_all(bind=engine)
        logger.info("✅ Все таблицы удалены")
        return True
    except Exception as e:
        logger.error(f"❌ Ошибка удаления таблиц: {e}")
        return False

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--drop":
        drop_all_tables()
    
    init_database()
