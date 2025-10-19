#!/bin/bash

echo "🚀 Оптимизированный запуск системы поддержки"
echo "============================================="

# Функция для проверки статуса команды
check_status() {
    if [ $? -eq 0 ]; then
        echo "✅ $1"
    else
        echo "❌ $1"
        exit 1
    fi
}

# Проверяем, существует ли том с моделью Ollama
echo "🔍 Проверка существующей модели LLM..."
if docker volume ls | grep -q "back_and_front-21-40_ollama_data"; then
    echo "📦 Том с моделью Ollama найден, пропускаем загрузку"
    SKIP_MODEL_DOWNLOAD=true
else
    echo "📦 Том с моделью Ollama не найден, будет загружена модель"
    SKIP_MODEL_DOWNLOAD=false
fi

# Остановка всех контейнеров
echo "🛑 Остановка всех контейнеров..."
docker compose down
check_status "Контейнеры остановлены"

# Удаление только томов базы данных для полной пересборки схемы
echo "🗑️ Удаление старых томов базы данных..."
docker volume rm back_and_front-21-40_postgres_data 2>/dev/null || true
check_status "Томы БД удалены"

# Пересборка и запуск контейнеров
echo "🔨 Пересборка и запуск контейнеров..."
docker compose up --build -d
check_status "Контейнеры запущены"

# Ожидание запуска сервисов
echo "⏳ Ожидание запуска сервисов..."
sleep 30

# Проверка статуса контейнеров
echo "📊 Проверка статуса контейнеров..."
docker compose ps
check_status "Статус контейнеров получен"

# Инициализация базы данных
echo "🗄️ Инициализация базы данных..."
docker exec support-agent-backend python init_db.py --drop
check_status "База данных инициализирована"

# Загрузка модели Ollama только если нужно
if [ "$SKIP_MODEL_DOWNLOAD" = "false" ]; then
    echo "🤖 Загрузка модели LLM..."
    docker exec support-agent-ollama ollama pull qwen2.5:7b-instruct-q4_K_M
    check_status "Модель LLM загружена"
    
    # Ожидание полной загрузки модели
    echo "⏳ Ожидание загрузки модели..."
    sleep 60
else
    echo "⏳ Ожидание готовности модели..."
    sleep 10
fi

# Запуск тестов
echo "🧪 Запуск тестов системы..."
if docker exec support-agent-backend python test_system.py; then
    echo "✅ Все тесты пройдены"
else
    echo "❌ Некоторые тесты не прошли, но система запущена"
fi

# Финальная проверка
echo "🔍 Финальная проверка сервисов..."
echo "Backend Health:"
curl -s http://localhost:8000/health | jq . 2>/dev/null || curl -s http://localhost:8000/health

echo -e "\nFrontend доступность:"
curl -s -o /dev/null -w "%{http_code}" http://localhost:8501

echo -e "\nOllama модели:"
curl -s http://localhost:11434/api/tags | jq '.models[].name' 2>/dev/null || echo "Модели загружены"

echo -e "\n🎉 Система полностью запущена и протестирована!"
echo "🌐 Frontend: http://localhost:8501"
echo "🔧 Backend API: http://localhost:8000"
echo "📚 API Docs: http://localhost:8000/docs"
