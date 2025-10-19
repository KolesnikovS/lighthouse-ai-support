#!/usr/bin/env python3
"""
Тесты для системы поддержки
"""
import requests
import json
import time
import sys
import os

# Добавляем путь к модулям
sys.path.append('/app')

from database import engine, Base
from models import *
from sqlalchemy.orm import sessionmaker

# URL для тестирования (из контейнера backend)
BACKEND_URL = "http://127.0.0.1:8000"
FRONTEND_URL = "http://frontend:8501"
OLLAMA_URL = "http://ollama:11434"

class TestDatabase:
    """Тесты базы данных"""
    
    def setup_method(self):
        """Настройка перед каждым тестом"""
        self.Session = sessionmaker(bind=engine)
        self.session = self.Session()
    
    def teardown_method(self):
        """Очистка после каждого теста"""
        self.session.close()
    
    def test_database_connection(self):
        """Тест подключения к базе данных"""
        try:
            # Проверяем подключение
            from sqlalchemy import text
            result = self.session.execute(text("SELECT 1")).fetchone()
            assert result[0] == 1
            print("✅ Тест подключения к БД пройден")
        except Exception as e:
            print(f"❌ Ошибка подключения к БД: {e}")
            return False
        return True
    
    def test_tables_exist(self):
        """Тест существования всех таблиц"""
        inspector = Base.metadata
        tables = inspector.tables.keys()
        
        required_tables = {
            'users', 'tickets', 'ticket_messages', 'ticket_history',
            'user_feedback', 'routing_rules', 'support_agents',
            'knowledge_documents', 'document_chunks', 'notifications'
        }
        
        for table in required_tables:
            if table not in tables:
                print(f"❌ Таблица {table} не найдена")
                return False
        
        print("✅ Тест существования таблиц пройден")
        return True

class TestBackendAPI:
    """Тесты Backend API"""
    
    def test_health_endpoint(self):
        """Тест health endpoint"""
        try:
            response = requests.get(f"{BACKEND_URL}/health")
            if response.status_code != 200:
                print(f"❌ Health endpoint вернул код {response.status_code}")
                return False
            data = response.json()
            if data["status"] != "healthy" or data["database"] != "connected":
                print(f"❌ Health endpoint вернул неожиданные данные: {data}")
                return False
            print("✅ Тест health endpoint пройден")
            return True
        except Exception as e:
            print(f"❌ Ошибка теста health endpoint: {e}")
            return False
    
    def test_classify_endpoint(self):
        """Тест классификации"""
        try:
            test_data = {
                "text": "Забыл пароль от системы"
            }
            
            response = requests.post(f"{BACKEND_URL}/api/ml/classify", json=test_data)
            if response.status_code != 200:
                print(f"❌ Classify endpoint вернул код {response.status_code}: {response.text}")
                return False
            data = response.json()
            if "category" not in data or "priority" not in data:
                print(f"❌ Classify endpoint вернул неожиданные данные: {data}")
                return False
            print("✅ Тест классификации пройден")
            return True
        except Exception as e:
            print(f"❌ Ошибка теста классификации: {e}")
            return False
    
    def test_ticket_creation(self):
        """Тест создания заявки"""
        try:
            # Сначала создаем тестовых пользователей
            try:
                requests.post(f"{BACKEND_URL}/api/users/test-data")
            except:
                pass  # Пользователи могут уже существовать
            
            test_data = {
                "user_id": "test_user_1",
                "title": "Тестовая заявка",
                "status": "new",
                "text": "Это тестовое сообщение для создания заявки"
            }
            
            response = requests.post(f"{BACKEND_URL}/tickets/", json=test_data)
            if response.status_code != 200:
                print(f"❌ Ticket creation вернул код {response.status_code}: {response.text}")
                return False
            data = response.json()
            if "id" not in data:
                print(f"❌ Ticket creation вернул неожиданные данные: {data}")
                return False
            print("✅ Тест создания заявки пройден")
            return True
        except Exception as e:
            print(f"❌ Ошибка теста создания заявки: {e}")
            return False
    
    def test_support_agents_endpoint(self):
        """Тест endpoint операторов"""
        try:
            response = requests.get(f"{BACKEND_URL}/api/support/agents")
            if response.status_code != 200:
                print(f"❌ Support agents endpoint вернул код {response.status_code}")
                return False
            data = response.json()
            if not isinstance(data, list):
                print(f"❌ Support agents endpoint вернул неожиданные данные: {data}")
                return False
            print("✅ Тест операторов пройден")
            return True
        except Exception as e:
            print(f"❌ Ошибка теста операторов: {e}")
            return False
    
    def test_knowledge_search(self):
        """Тест поиска в базе знаний"""
        try:
            response = requests.get(f"{BACKEND_URL}/api/knowledge/search?query=пароль&user_id=test_user_1")
            if response.status_code != 200:
                print(f"❌ Knowledge search вернул код {response.status_code}: {response.text}")
                return False
            data = response.json()
            if not isinstance(data, list):
                print(f"❌ Knowledge search вернул неожиданные данные: {data}")
                return False
            print("✅ Тест поиска в базе знаний пройден")
            return True
        except Exception as e:
            print(f"❌ Ошибка теста поиска в базе знаний: {e}")
            return False
    
    def test_rag_v2_search(self):
        """Тест RAG v2 поиска с LanceDB"""
        try:
            response = requests.get(f"{BACKEND_URL}/api/rag/search?query=хакатон&top_k=3")
            if response.status_code != 200:
                print(f"❌ RAG v2 search вернул код {response.status_code}: {response.text}")
                return False
            data = response.json()
            if not isinstance(data, list):
                print(f"❌ RAG v2 search вернул неожиданные данные: {data}")
                return False
            print("✅ Тест RAG v2 поиска пройден")
            return True
        except Exception as e:
            print(f"❌ Ошибка теста RAG v2 поиска: {e}")
            return False
    
    def test_rag_v2_answer(self):
        """Тест RAG v2 генерации ответа"""
        try:
            response = requests.get(f"{BACKEND_URL}/api/rag/answer?query=когда дедлайн хакатона&user_id=test_user_1")
            if response.status_code != 200:
                print(f"❌ RAG v2 answer вернул код {response.status_code}: {response.text}")
                return False
            data = response.json()
            if "answer" not in data or "sources" not in data:
                print(f"❌ RAG v2 answer вернул неожиданные данные: {data}")
                return False
            print("✅ Тест RAG v2 генерации ответа пройден")
            return True
        except Exception as e:
            print(f"❌ Ошибка теста RAG v2 ответа: {e}")
            return False

class TestOllamaService:
    """Тесты Ollama сервиса"""
    
    def test_ollama_health(self):
        """Тест доступности Ollama"""
        try:
            response = requests.get(f"{OLLAMA_URL}/api/tags")
            if response.status_code != 200:
                print(f"❌ Ollama health вернул код {response.status_code}")
                return False
            data = response.json()
            if "models" not in data:
                print(f"❌ Ollama health вернул неожиданные данные: {data}")
                return False
            print("✅ Тест Ollama пройден")
            return True
        except Exception as e:
            print(f"❌ Ошибка теста Ollama: {e}")
            return False
    
    def test_model_loaded(self):
        """Тест загруженной модели"""
        try:
            response = requests.get(f"{OLLAMA_URL}/api/tags")
            data = response.json()
            models = [model["name"] for model in data["models"]]
            if "qwen2.5:7b-instruct-q4_K_M" not in models:
                print(f"❌ Модель qwen2.5:7b-instruct-q4_K_M не найдена в списке: {models}")
                return False
            print("✅ Тест модели LLM пройден")
            return True
        except Exception as e:
            print(f"❌ Ошибка теста модели LLM: {e}")
            return False

class TestFrontend:
    """Тесты Frontend"""
    
    def test_frontend_accessible(self):
        """Тест доступности frontend"""
        try:
            response = requests.get(FRONTEND_URL)
            if response.status_code != 200:
                print(f"❌ Frontend вернул код {response.status_code}")
                return False
            if "Streamlit" not in response.text:
                print(f"❌ Frontend не содержит Streamlit")
                return False
            print("✅ Тест frontend пройден")
            return True
        except Exception as e:
            print(f"❌ Ошибка теста frontend: {e}")
            return False

def run_all_tests():
    """Запуск всех тестов"""
    print("🧪 Запуск тестов системы поддержки...")
    
    all_passed = True
    
    # Тесты базы данных
    print("\n📊 Тестирование базы данных...")
    db_tests = TestDatabase()
    db_tests.setup_method()
    try:
        if not db_tests.test_database_connection():
            all_passed = False
        if not db_tests.test_tables_exist():
            all_passed = False
    finally:
        db_tests.teardown_method()
    
    # Тесты Backend API
    print("\n🔧 Тестирование Backend API...")
    api_tests = TestBackendAPI()
    if not api_tests.test_health_endpoint():
        all_passed = False
    if not api_tests.test_classify_endpoint():
        all_passed = False
    if not api_tests.test_ticket_creation():
        all_passed = False
    if not api_tests.test_support_agents_endpoint():
        all_passed = False
    if not api_tests.test_knowledge_search():
        all_passed = False
    
    # RAG v2 тесты (опционально - требуют времени на инициализацию)
    print("\n📚 Тестирование RAG v2 (опционально)...")
    try:
        if not api_tests.test_rag_v2_search():
            print("⚠️ RAG v2 search не прошел (возможно, индекс не создан)")
        if not api_tests.test_rag_v2_answer():
            print("⚠️ RAG v2 answer не прошел (возможно, индекс не создан)")
    except Exception as e:
        print(f"⚠️ RAG v2 тесты пропущены: {e}")
    
    # Тесты Ollama
    print("\n🤖 Тестирование Ollama...")
    ollama_tests = TestOllamaService()
    if not ollama_tests.test_ollama_health():
        all_passed = False
    if not ollama_tests.test_model_loaded():
        all_passed = False
    
    # Тесты Frontend
    print("\n🌐 Тестирование Frontend...")
    frontend_tests = TestFrontend()
    if not frontend_tests.test_frontend_accessible():
        all_passed = False
    
    if all_passed:
        print("\n🎉 Все тесты пройдены успешно!")
        return True
    else:
        print("\n❌ Некоторые тесты не прошли!")
        return False

if __name__ == "__main__":
    run_all_tests()
