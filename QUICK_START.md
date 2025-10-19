# 🚀 Быстрый старт

## Выбор режима запуска

### 1️⃣ У вас есть NVIDIA GPU (V100, A100, RTX и т.д.)

```bash
./launch.sh
# Выберите вариант 1 (GPU)
```

**Или напрямую:**

```bash
./launch_gpu.sh
```

**Что делает:**
- Автоматически определяет GPU
- Настраивает CUDA для PyTorch
- Использует GPU для LLM (Ollama) и RAG (embeddings)
- Значительно быстрее работает

---

### 2️⃣ У вас НЕТ GPU (обычный сервер/ноутбук)

```bash
./launch.sh
# Выберите вариант 2 (CPU)
```

**Или напрямую:**

```bash
docker compose -f docker-compose.cpu.yml up -d --build
docker compose -f docker-compose.cpu.yml exec backend python init_db.py
```

**Что делает:**
- Запускает всё на CPU
- Медленнее, но работает везде
- Не требует NVIDIA драйверов

---

### 3️⃣ У вас уже запущен Ollama на хосте

Если вы видите ошибку `address already in use` для порта 11434:

```bash
./launch.sh
# Выберите вариант 3 (Системный Ollama)
```

**Что делает:**
- Использует ваш существующий Ollama
- Не создает отдельный контейнер Ollama
- Backend подключается к хосту через `host-gateway`

---

## ⚡ Оптимизированный запуск (повторный)

Если вы уже запускали систему и модель LLM загружена:

```bash
./launch_optimized.sh
```

**Что делает:**
- Не скачивает модель повторно (экономит время)
- Пересоздает только БД
- Запускает тесты

---

## 🔍 Проверка после запуска

### Проверить, что всё работает:

```bash
# Статус контейнеров
docker compose ps

# Логи
docker compose logs -f backend

# Проверка GPU (если используется)
docker compose exec ollama nvidia-smi
docker compose exec backend python -c "import torch; print(f'CUDA: {torch.cuda.is_available()}')"
```

### Открыть в браузере:

- **UI**: http://localhost:8501
- **API**: http://localhost:8000/docs

---

## 🛑 Остановка

```bash
docker compose down
```

---

## 🔧 Решение проблем

### Проблема: Порт 11434 занят

**Решение 1** - Остановить системный Ollama:
```bash
sudo systemctl stop ollama
./launch_gpu.sh
```

**Решение 2** - Использовать системный Ollama:
```bash
./launch.sh
# Выбрать вариант 3
```

---

### Проблема: Ошибка "Cannot copy out of meta tensor"

**Решение** - Уже исправлено в коде:
- Обновлены версии PyTorch, transformers, sentence-transformers
- Добавлены переменные окружения `PYTORCH_ENABLE_MPS_FALLBACK=1`

Просто пересоберите:
```bash
docker compose down
docker compose up -d --build
```

---

### Проблема: Медленно работает

**Если есть GPU:**
```bash
# Проверьте, что GPU используется
docker compose exec ollama nvidia-smi
docker compose exec backend python -c "import torch; print(torch.cuda.is_available())"
```

**Если нет GPU:**
- Это нормально, CPU режим медленнее
- Рассмотрите использование облачного сервера с GPU

---

## 📊 Что дальше?

1. Откройте UI: http://localhost:8501
2. Выберите пользователя (test_user_1, test_user_2, admin_user)
3. Задайте вопрос про хакатон - система использует RAG
4. Посмотрите вкладки "Аналитика", "База знаний", "RAG Поиск"

---

## 📚 Полная документация

- [README.md](README.md) - Полное описание проекта
- [LAUNCH_INSTRUCTIONS.md](LAUNCH_INSTRUCTIONS.md) - Детальные инструкции

