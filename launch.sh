#!/bin/bash

echo "=== Система поддержки - Выбор режима запуска ==="
echo ""
echo "Выберите режим запуска:"
echo "1) GPU (NVIDIA) - рекомендуется для серверов с GPU"
echo "2) CPU - для систем без GPU"
echo "3) Использовать системный Ollama (уже запущен на хосте)"
echo ""
read -p "Ваш выбор (1/2/3): " choice

case $choice in
    1)
        echo ""
        echo "Запуск с GPU..."
        if command -v nvidia-smi &> /dev/null; then
            echo "✓ NVIDIA GPU обнаружена"
            ./launch_gpu.sh
        else
            echo "⚠ NVIDIA GPU не обнаружена!"
            read -p "Продолжить запуск с GPU конфигурацией? (y/n): " confirm
            if [ "$confirm" = "y" ]; then
                ./launch_gpu.sh
            else
                echo "Отменено"
                exit 1
            fi
        fi
        ;;
    2)
        echo ""
        echo "Запуск в CPU режиме..."
        echo "Используется docker-compose.cpu.yml"
        docker compose -f docker-compose.cpu.yml down
        docker volume rm back_and_front-21-40_postgres_data 2>/dev/null || true
        docker compose -f docker-compose.cpu.yml up -d --build
        
        echo "Ожидание запуска сервисов..."
        sleep 15
        
        echo "Инициализация базы данных..."
        docker compose -f docker-compose.cpu.yml exec -T backend python init_db.py
        
        echo "Проверка модели Ollama..."
        MODEL_EXISTS=$(docker compose -f docker-compose.cpu.yml exec -T ollama ollama list | grep "qwen2.5:7b-instruct-q4_K_M" || echo "")
        if [ -z "$MODEL_EXISTS" ]; then
            echo "Загрузка модели..."
            docker compose -f docker-compose.cpu.yml exec -T ollama ollama pull qwen2.5:7b-instruct-q4_K_M
        fi
        
        echo ""
        echo "✓ Система запущена в CPU режиме"
        ;;
    3)
        echo ""
        echo "Запуск с системным Ollama..."
        
        # Проверяем, что Ollama запущен
        if ! curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
            echo "✗ Ollama не доступен на localhost:11434"
            echo "Запустите Ollama: sudo systemctl start ollama"
            exit 1
        fi
        
        echo "✓ Ollama обнаружен на localhost:11434"
        
        # Создаем временный docker-compose без ollama сервиса
        cat > docker-compose.host-ollama.yml << 'EOF'
version: '3.8'

services:
  backend:
    build: 
      context: ./backend
      dockerfile: Dockerfile
    container_name: support-agent-backend
    ports:
      - "8000:8000"
    environment:
      - DB_HOST=db
      - DB_PORT=5432
      - DB_NAME=support_agent
      - DB_USER=postgres
      - DB_PASSWORD=password
      - USE_SQLITE=false
      - PYTHONPATH=/app
      - PYTORCH_ENABLE_MPS_FALLBACK=1
      - TRANSFORMERS_OFFLINE=0
    depends_on:
      db:
        condition: service_healthy
    volumes:
      - rag_index:/app/rag_index
    networks:
      - support-network
    extra_hosts:
      - "ollama:host-gateway"

  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    container_name: support-agent-frontend
    ports:
      - "8501:8501"
    environment:
      - BACKEND_URL=http://backend:8000
    depends_on:
      - backend
    networks:
      - support-network

  db:
    image: postgres:13
    container_name: support-agent-db
    environment:
      - POSTGRES_DB=support_agent
      - POSTGRES_USER=postgres
      - POSTGRES_PASSWORD=password
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
    networks:
      - support-network
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 10s
      timeout: 5s
      retries: 5

volumes:
  postgres_data:
  rag_index:

networks:
  support-network:
    driver: bridge
EOF
        
        docker compose -f docker-compose.host-ollama.yml down
        docker volume rm back_and_front-21-40_postgres_data 2>/dev/null || true
        docker compose -f docker-compose.host-ollama.yml up -d --build
        
        echo "Ожидание запуска сервисов..."
        sleep 15
        
        echo "Инициализация базы данных..."
        docker compose -f docker-compose.host-ollama.yml exec -T backend python init_db.py
        
        echo ""
        echo "✓ Система запущена с системным Ollama"
        ;;
    *)
        echo "Неверный выбор"
        exit 1
        ;;
esac

echo ""
echo "=== Система запущена! ==="
echo "Frontend: http://localhost:8501"
echo "Backend API: http://localhost:8000"
echo "API Docs: http://localhost:8000/docs"
echo ""
echo "Для просмотра логов: docker compose logs -f"
echo "Для остановки: docker compose down"

