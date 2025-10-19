#!/bin/bash

# Скрипт для инициализации Ollama модели
echo "🤖 Инициализация Ollama модели..."

# Ждем запуска Ollama
echo "⏳ Ожидание запуска Ollama..."
until curl -s http://localhost:11434/api/tags > /dev/null 2>&1; do
    echo "Ожидание Ollama..."
    sleep 5
done

echo "✅ Ollama запущен!"

# Загружаем модель
echo "📥 Загрузка модели qwen2.5:7b-instruct-q4_K_M..."
curl -X POST http://localhost:11434/api/pull -d '{
    "name": "qwen2.5:7b-instruct-q4_K_M"
}'

echo "✅ Модель загружена!"

# Проверяем доступность модели
echo "🔍 Проверка модели..."
curl -X POST http://localhost:11434/v1/chat/completions -H "Content-Type: application/json" -d '{
    "model": "qwen2.5:7b-instruct-q4_K_M",
    "messages": [{"role": "user", "content": "Привет! Ответь коротко."}],
    "stream": false
}' | jq '.choices[0].message.content'

echo "🎉 Инициализация завершена!"
