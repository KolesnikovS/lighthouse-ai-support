# ✅ Чеклист готовности системы к запуску

## 📦 Файлы и конфигурация

### Основные файлы
- [x] `docker-compose.yml` - конфигурация с GPU
- [x] `docker-compose.cpu.yml` - конфигурация без GPU
- [x] `backend/requirements.txt` - обновленные зависимости Python
- [x] `frontend/requirements.txt` - зависимости frontend

### Скрипты запуска
- [x] `launch.sh` - интерактивный выбор режима
- [x] `launch_gpu.sh` - запуск с GPU
- [x] `launch_optimized.sh` - оптимизированный перезапуск
- [x] `rebuild_system.sh` - полная пересборка

### Документация
- [x] `START_HERE.md` - точка входа для пользователя
- [x] `README.md` - полное описание проекта
- [x] `QUICK_START.md` - быстрый старт
- [x] `LAUNCH_INSTRUCTIONS.md` - детальные инструкции
- [x] `CHANGES.md` - технические детали изменений
- [x] `SUMMARY.txt` - краткая сводка

---

## 🔧 Технические изменения

### Backend зависимости
- [x] `numpy` обновлен до 1.26.4
- [x] `sentence-transformers` обновлен до 2.7.0
- [x] `torch` добавлен версии 2.3.1
- [x] `transformers` добавлен версии 4.41.2

### Docker Compose - Backend
- [x] Переменная `PYTORCH_ENABLE_MPS_FALLBACK=1`
- [x] Переменная `PYTORCH_CUDA_ALLOC_CONF=max_split_size_mb:512`
- [x] Переменная `TRANSFORMERS_OFFLINE=0`
- [x] Секция `deploy` с GPU ресурсами

### Docker Compose - Ollama
- [x] Переменная `NVIDIA_VISIBLE_DEVICES=all`
- [x] Переменная `NVIDIA_DRIVER_CAPABILITIES=compute,utility`
- [x] Секция `deploy` с GPU ресурсами

---

## 🧪 Проверка перед запуском

### На хосте (для GPU режима)
```bash
# Проверить наличие NVIDIA GPU
[ ] nvidia-smi работает
[ ] Видны GPU устройства
[ ] Драйвер версии 450+ установлен

# Проверить Docker
[ ] docker --version (20.10+)
[ ] docker compose version (2.0+)

# Проверить NVIDIA Container Toolkit
[ ] dpkg -l | grep nvidia-container-toolkit
[ ] docker run --rm --gpus all nvidia/cuda:11.8.0-base-ubuntu22.04 nvidia-smi
```

### Системные требования
```bash
[ ] 16+ GB RAM доступно
[ ] 20+ GB свободного места на диске
[ ] Порты 8000, 8501, 5432, 11434 свободны
```

### Проверка портов
```bash
# Убедиться, что порты свободны
[ ] lsof -i :8000 (должен быть пустой)
[ ] lsof -i :8501 (должен быть пустой)
[ ] lsof -i :5432 (должен быть пустой)
[ ] lsof -i :11434 (должен быть пустой или системный Ollama)
```

---

## 🚀 Процесс запуска

### Шаг 1: Выбор режима
```bash
[ ] Определен режим запуска (GPU/CPU/Host Ollama)
[ ] Выбран соответствующий скрипт или команда
```

### Шаг 2: Запуск
```bash
[ ] Выполнена команда запуска
[ ] Контейнеры запускаются без ошибок
[ ] База данных инициализирована
[ ] Модель LLM загружена (или пропущена если уже есть)
```

### Шаг 3: Проверка
```bash
[ ] docker compose ps показывает все контейнеры как "Up"
[ ] http://localhost:8501 открывается
[ ] http://localhost:8000/docs открывается
[ ] http://localhost:11434 отвечает
```

---

## 🔍 Проверка после запуска

### Базовая функциональность
```bash
[ ] Frontend загружается
[ ] Можно выбрать пользователя
[ ] Можно отправить вопрос
[ ] Получен ответ от системы
[ ] RAG поиск работает (для вопросов про хакатон)
```

### GPU функциональность (если используется)
```bash
[ ] docker compose exec ollama nvidia-smi показывает GPU
[ ] docker compose exec backend python -c "import torch; print(torch.cuda.is_available())" возвращает True
[ ] В логах Ollama видно использование GPU
[ ] Ответы генерируются быстро (~2-5 сек)
```

### Логи без ошибок
```bash
[ ] docker compose logs backend | grep -i error (минимум ошибок)
[ ] docker compose logs frontend | grep -i error (минимум ошибок)
[ ] docker compose logs ollama | grep -i error (минимум ошибок)
```

---

## 📊 Тестирование функций

### Основные функции
```bash
[ ] Создание тикета
[ ] Классификация обращения
[ ] RAG поиск по базе знаний
[ ] Генерация ответа LLM
[ ] Отображение источников
```

### UI вкладки
```bash
[ ] Вкладка "Заявки" работает
[ ] Вкладка "Операторы" работает
[ ] Вкладка "Аналитика" работает
[ ] Вкладка "База знаний" работает
[ ] Вкладка "RAG Поиск" работает
```

### API эндпоинты
```bash
[ ] GET /health возвращает 200
[ ] POST /api/v1/classify работает
[ ] POST /api/v1/ticket работает
[ ] GET /api/knowledge/search работает
[ ] GET /api/rag/stats работает
```

---

## 🐛 Решение проблем

### Если что-то не работает

#### Контейнеры не запускаются
```bash
[ ] Проверить docker compose logs
[ ] Проверить доступность портов
[ ] Попробовать docker compose down && docker compose up -d --build
```

#### GPU не определяется
```bash
[ ] Проверить nvidia-smi на хосте
[ ] Проверить NVIDIA Container Toolkit
[ ] Перезапустить Docker: sudo systemctl restart docker
[ ] Попробовать CPU режим: docker compose -f docker-compose.cpu.yml up -d
```

#### Ошибка "meta tensor"
```bash
[ ] Проверить версии в requirements.txt
[ ] Пересобрать образы: docker compose build --no-cache
[ ] Проверить переменные окружения в docker-compose.yml
```

#### Порт 11434 занят
```bash
[ ] Остановить системный Ollama: sudo systemctl stop ollama
[ ] ИЛИ использовать вариант 3 в ./launch.sh
```

---

## ✅ Финальная проверка

### Система готова, если:
- [x] Все контейнеры запущены (docker compose ps)
- [x] Frontend доступен (http://localhost:8501)
- [x] Backend API доступен (http://localhost:8000/docs)
- [x] Можно задать вопрос и получить ответ
- [x] RAG поиск работает
- [x] (Для GPU) GPU используется и ответы быстрые

### Документация готова:
- [x] START_HERE.md - точка входа
- [x] README.md - полное описание
- [x] QUICK_START.md - быстрый старт
- [x] LAUNCH_INSTRUCTIONS.md - детальные инструкции
- [x] CHANGES.md - технические детали
- [x] SUMMARY.txt - краткая сводка

---

## 🎯 Готово к демонстрации!

Если все пункты отмечены, система полностью готова к использованию на сервере с NVIDIA V100 или любой другой системе.

**Команда для запуска:**
```bash
./launch.sh
```

**Или для прямого запуска с GPU:**
```bash
./launch_gpu.sh
```

Удачи! 🚀

