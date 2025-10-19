#!/bin/bash

echo "=== Запуск системы поддержки с GPU ==="

# Проверка наличия NVIDIA GPU
if command -v nvidia-smi &> /dev/null; then
    echo "✓ NVIDIA GPU обнаружена"
    nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv
else
    echo "⚠ NVIDIA GPU не обнаружена, будет использован CPU"
fi

# Проверка Docker Compose
if ! command -v docker &> /dev/null; then
    echo "✗ Docker не установлен"
    exit 1
fi

echo ""
echo "=== Остановка существующих контейнеров ==="
docker compose down

echo ""
echo "=== Очистка volumes базы данных (сохраняем ollama_data и rag_index) ==="
docker volume rm back_and_front-21-40_postgres_data 2>/dev/null || true

echo ""
echo "=== Сборка образов ==="
docker compose build --no-cache

echo ""
echo "=== Запуск контейнеров ==="
docker compose up -d

echo ""
echo "=== Ожидание запуска базы данных ==="
sleep 10

echo ""
echo "=== Инициализация базы данных ==="
docker compose exec -T backend python init_db.py

echo ""
echo "=== Проверка наличия модели Ollama ==="
MODEL_EXISTS=$(docker compose exec -T ollama ollama list | grep "qwen2.5:7b-instruct-q4_K_M" || echo "")

if [ -z "$MODEL_EXISTS" ]; then
    echo "Модель не найдена, загружаем..."
    docker compose exec -T ollama ollama pull qwen2.5:7b-instruct-q4_K_M
else
    echo "✓ Модель уже загружена"
fi

echo ""
echo "=== Ожидание готовности всех сервисов ==="
sleep 15

echo ""
echo "=== Статус контейнеров ==="
docker compose ps

echo ""
echo "=== Система запущена! ==="
echo "Frontend: http://localhost:8501"
echo "Backend API: http://localhost:8000"
echo "API Docs: http://localhost:8000/docs"
echo "Ollama: http://localhost:11434"
echo ""
echo "Для просмотра логов: docker compose logs -f [service_name]"
echo "Для остановки: docker compose down"

