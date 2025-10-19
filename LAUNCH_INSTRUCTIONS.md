# Инструкции по запуску системы поддержки

## Требования

- Docker и Docker Compose
- Для GPU: NVIDIA GPU с драйверами и NVIDIA Container Toolkit

## Быстрый старт

### Вариант 1: Запуск с GPU (рекомендуется для серверов с NVIDIA GPU)

```bash
chmod +x launch_gpu.sh
./launch_gpu.sh
```

### Вариант 2: Запуск без GPU (CPU режим)

Если у вас нет GPU или вы хотите запустить на CPU, закомментируйте секции `deploy` в `docker-compose.yml`:

```yaml
# Закомментируйте эти строки в backend и ollama сервисах:
#    deploy:
#      resources:
#        reservations:
#          devices:
#            - driver: nvidia
#              count: all
#              capabilities: [gpu]
```

Затем запустите:

```bash
chmod +x launch_optimized.sh
./launch_optimized.sh
```

### Вариант 3: Использование системного Ollama

Если у вас уже запущен Ollama на хосте (порт 11434):

1. Закомментируйте сервис `ollama` в `docker-compose.yml`
2. Добавьте в backend секцию `extra_hosts`:

```yaml
  backend:
    # ... остальные настройки
    extra_hosts:
      - "ollama:host-gateway"
```

3. Запустите систему:

```bash
docker compose up -d --build
```

## Проверка работы GPU

### В контейнере Ollama:

```bash
docker compose exec ollama nvidia-smi
```

### В контейнере Backend:

```bash
docker compose exec backend python -c "import torch; print(f'CUDA available: {torch.cuda.is_available()}'); print(f'CUDA device: {torch.cuda.get_device_name(0) if torch.cuda.is_available() else \"N/A\"}')"
```

## Доступ к сервисам

- **Frontend (UI)**: http://localhost:8501
- **Backend API**: http://localhost:8000
- **API Documentation**: http://localhost:8000/docs
- **Ollama API**: http://localhost:11434

## Решение проблем

### Ошибка "address already in use" для порта 11434

Если у вас уже запущен Ollama на хосте:

```bash
# Остановите системный Ollama
sudo systemctl stop ollama

# ИЛИ используйте вариант 3 (системный Ollama)
```

### Ошибка "Cannot copy out of meta tensor"

Эта ошибка связана с PyTorch и GPU. Решения:

1. Убедитесь, что установлены правильные версии зависимостей (уже в requirements.txt)
2. Проверьте, что GPU доступна в контейнере
3. Переменные окружения `PYTORCH_ENABLE_MPS_FALLBACK=1` уже добавлены

### Медленная работа RAG

Если RAG работает медленно:

1. Проверьте, что GPU используется
2. Увеличьте `num_predict` в `rag_service_v2.py` для более длинных ответов
3. Рассмотрите использование более легкой модели эмбеддингов

## Переменные окружения

Основные переменные окружения в `docker-compose.yml`:

### Backend:
- `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` - настройки PostgreSQL
- `PYTHONPATH=/app` - путь к Python модулям
- `PYTORCH_ENABLE_MPS_FALLBACK=1` - fallback для PyTorch
- `PYTORCH_CUDA_ALLOC_CONF=max_split_size_mb:512` - оптимизация памяти GPU
- `TRANSFORMERS_OFFLINE=0` - разрешить загрузку моделей

### Ollama:
- `OLLAMA_HOST=0.0.0.0` - слушать на всех интерфейсах
- `NVIDIA_VISIBLE_DEVICES=all` - использовать все GPU
- `NVIDIA_DRIVER_CAPABILITIES=compute,utility` - возможности драйвера

## Логи

Просмотр логов всех сервисов:

```bash
docker compose logs -f
```

Просмотр логов конкретного сервиса:

```bash
docker compose logs -f backend
docker compose logs -f frontend
docker compose logs -f ollama
docker compose logs -f db
```

## Остановка системы

```bash
docker compose down
```

Полная очистка (включая volumes):

```bash
docker compose down -v
```

