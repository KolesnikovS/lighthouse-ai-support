# 🎯 НАЧНИТЕ ОТСЮДА

## Система готова к запуску! ✅

Все изменения для поддержки GPU внесены. Выберите способ запуска:

---

## 🚀 Вариант 1: Простой запуск (РЕКОМЕНДУЕТСЯ)

```bash
./launch.sh
```

Скрипт спросит, какой режим использовать:
- **1** - GPU (для серверов с NVIDIA V100, A100, RTX и т.д.)
- **2** - CPU (для обычных серверов без GPU)
- **3** - Системный Ollama (если Ollama уже запущен на хосте)

---

## 🎮 Вариант 2: Для сервера с GPU (V100)

```bash
./launch_gpu.sh
```

Этот скрипт:
- ✅ Проверит наличие GPU
- ✅ Настроит Docker для использования GPU
- ✅ Запустит все сервисы
- ✅ Инициализирует базу данных
- ✅ Загрузит модель LLM (если нужно)

---

## 💻 Вариант 3: Для систем без GPU

```bash
docker compose -f docker-compose.cpu.yml up -d --build
sleep 15
docker compose -f docker-compose.cpu.yml exec backend python init_db.py
```

---

## 📋 Что было изменено

### 1. Обновлены зависимости (`backend/requirements.txt`)
- `numpy`: 1.24.3 → 1.26.4
- `sentence-transformers`: 2.3.1 → 2.7.0
- `torch`: добавлен 2.3.1
- `transformers`: добавлен 4.41.2

### 2. Настроен Docker Compose (`docker-compose.yml`)
**Backend:**
- ✅ `PYTORCH_ENABLE_MPS_FALLBACK=1`
- ✅ `PYTORCH_CUDA_ALLOC_CONF=max_split_size_mb:512`
- ✅ GPU ресурсы (NVIDIA)

**Ollama:**
- ✅ `NVIDIA_VISIBLE_DEVICES=all`
- ✅ `NVIDIA_DRIVER_CAPABILITIES=compute,utility`
- ✅ GPU ресурсы (NVIDIA)

### 3. Созданы скрипты запуска
- `launch.sh` - интерактивный выбор режима
- `launch_gpu.sh` - запуск с GPU
- `launch_optimized.sh` - быстрый перезапуск

### 4. Создана документация
- `README.md` - полное описание проекта
- `QUICK_START.md` - быстрый старт
- `LAUNCH_INSTRUCTIONS.md` - детальные инструкции
- `CHANGES.md` - список всех изменений

---

## 🔍 Проверка после запуска

### 1. Откройте браузер
- **UI**: http://localhost:8501
- **API Docs**: http://localhost:8000/docs

### 2. Проверьте GPU (если используется)
```bash
# В Ollama
docker compose exec ollama nvidia-smi

# В Backend
docker compose exec backend python -c "import torch; print(f'CUDA: {torch.cuda.is_available()}')"
```

### 3. Проверьте логи
```bash
docker compose logs -f backend
```

---

## ⚠️ Решение проблем

### Проблема: "address already in use" (порт 11434)

**Причина:** Ollama уже запущен на хосте

**Решение:**
```bash
# Вариант 1: Остановить системный Ollama
sudo systemctl stop ollama

# Вариант 2: Использовать системный Ollama
./launch.sh  # выбрать вариант 3
```

---

### Проблема: "Cannot copy out of meta tensor"

**Решение:** Уже исправлено! Просто пересоберите:
```bash
docker compose down
docker compose up -d --build
```

---

### Проблема: GPU не определяется

**Проверка:**
```bash
# На хосте
nvidia-smi

# В Docker
docker run --rm --gpus all nvidia/cuda:11.8.0-base-ubuntu22.04 nvidia-smi
```

**Если не работает:**
```bash
# Установить NVIDIA Container Toolkit
distribution=$(. /etc/os-release;echo $ID$VERSION_ID)
curl -s -L https://nvidia.github.io/nvidia-docker/gpgkey | sudo apt-key add -
curl -s -L https://nvidia.github.io/nvidia-docker/$distribution/nvidia-docker.list | sudo tee /etc/apt/sources.list.d/nvidia-docker.list

sudo apt-get update
sudo apt-get install -y nvidia-container-toolkit
sudo systemctl restart docker
```

---

## 📚 Дополнительная информация

- [README.md](README.md) - Полное описание проекта и архитектуры
- [QUICK_START.md](QUICK_START.md) - Краткое руководство
- [LAUNCH_INSTRUCTIONS.md](LAUNCH_INSTRUCTIONS.md) - Детальные инструкции по запуску
- [CHANGES.md](CHANGES.md) - Технические детали всех изменений

---

## ✅ Чеклист перед запуском

- [ ] Docker установлен и запущен
- [ ] (Для GPU) NVIDIA драйверы установлены
- [ ] (Для GPU) NVIDIA Container Toolkit установлен
- [ ] Порты 8000, 8501, 5432, 11434 свободны
- [ ] Минимум 16 GB RAM
- [ ] Минимум 20 GB свободного места

---

## 🎯 Готовы? Запускайте!

```bash
./launch.sh
```

**Или для сервера с V100:**

```bash
./launch_gpu.sh
```

---

## 💡 Подсказка

После запуска откройте http://localhost:8501 и:
1. Выберите пользователя (например, test_user_1)
2. Задайте вопрос про хакатон (например, "Как зарегистрироваться на хакатон?")
3. Система автоматически использует RAG и вернет ответ из базы знаний
4. Посмотрите источники в развернутом блоке "📚 Источники"

Удачи! 🚀

