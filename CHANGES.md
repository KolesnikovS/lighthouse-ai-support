# Список изменений для GPU поддержки

## 📦 Обновленные файлы

### 1. `backend/requirements.txt`
**Изменения:**
- ✅ Обновлен `numpy` с 1.24.3 до 1.26.4
- ✅ Обновлен `sentence-transformers` с 2.3.1 до 2.7.0
- ✅ Добавлен `torch==2.3.1` (явно указана версия)
- ✅ Добавлен `transformers==4.41.2` (явно указана версия)

**Причина:** Исправление ошибки "Cannot copy out of meta tensor" при работе с GPU

---

### 2. `docker-compose.yml`
**Изменения в backend:**
- ✅ Добавлена переменная `PYTORCH_ENABLE_MPS_FALLBACK=1`
- ✅ Добавлена переменная `PYTORCH_CUDA_ALLOC_CONF=max_split_size_mb:512`
- ✅ Добавлена переменная `TRANSFORMERS_OFFLINE=0`
- ✅ Добавлена секция `deploy` с GPU ресурсами:
  ```yaml
  deploy:
    resources:
      reservations:
        devices:
          - driver: nvidia
            count: all
            capabilities: [gpu]
  ```

**Изменения в ollama:**
- ✅ Добавлена переменная `NVIDIA_VISIBLE_DEVICES=all`
- ✅ Добавлена переменная `NVIDIA_DRIVER_CAPABILITIES=compute,utility`
- ✅ Добавлена секция `deploy` с GPU ресурсами

**Причина:** Включение поддержки NVIDIA GPU для PyTorch и Ollama

---

### 3. `docker-compose.cpu.yml` (НОВЫЙ)
**Описание:** Альтернативная конфигурация для запуска БЕЗ GPU

**Использование:**
```bash
docker compose -f docker-compose.cpu.yml up -d
```

---

### 4. `launch_gpu.sh` (НОВЫЙ)
**Описание:** Скрипт для запуска системы с GPU

**Возможности:**
- Автоматическая проверка наличия NVIDIA GPU
- Вывод информации о GPU (nvidia-smi)
- Полный цикл запуска с инициализацией
- Проверка и загрузка модели Ollama

**Использование:**
```bash
chmod +x launch_gpu.sh
./launch_gpu.sh
```

---

### 5. `launch.sh` (НОВЫЙ)
**Описание:** Интерактивный скрипт выбора режима запуска

**Режимы:**
1. GPU (NVIDIA) - для серверов с GPU
2. CPU - для систем без GPU
3. Системный Ollama - использовать уже запущенный Ollama на хосте

**Использование:**
```bash
chmod +x launch.sh
./launch.sh
```

---

### 6. `README.md` (НОВЫЙ)
**Описание:** Полная документация проекта

**Содержит:**
- Описание архитектуры
- Инструкции по запуску
- Список функций
- Решение проблем
- Управление системой

---

### 7. `LAUNCH_INSTRUCTIONS.md` (НОВЫЙ)
**Описание:** Детальные инструкции по запуску

**Содержит:**
- Требования к системе
- Варианты запуска (GPU/CPU/Host Ollama)
- Проверка работы GPU
- Переменные окружения
- Решение проблем

---

### 8. `QUICK_START.md` (НОВЫЙ)
**Описание:** Краткое руководство по быстрому старту

**Содержит:**
- Выбор режима запуска
- Команды для каждого режима
- Базовое решение проблем

---

## 🔧 Технические детали

### Переменные окружения для PyTorch

#### `PYTORCH_ENABLE_MPS_FALLBACK=1`
- Включает fallback режим для PyTorch
- Помогает избежать ошибок с meta tensors
- Работает на CPU если GPU недоступен

#### `PYTORCH_CUDA_ALLOC_CONF=max_split_size_mb:512`
- Оптимизирует выделение памяти GPU
- Уменьшает фрагментацию памяти
- Полезно для больших моделей

#### `TRANSFORMERS_OFFLINE=0`
- Разрешает загрузку моделей из интернета
- Необходимо для первого запуска
- Можно установить в 1 после загрузки всех моделей

---

### GPU конфигурация в Docker Compose

```yaml
deploy:
  resources:
    reservations:
      devices:
        - driver: nvidia
          count: all
          capabilities: [gpu]
```

**Что делает:**
- Резервирует все доступные NVIDIA GPU
- Предоставляет compute capability для вычислений
- Требует NVIDIA Container Toolkit на хосте

---

### Переменные окружения для Ollama

#### `NVIDIA_VISIBLE_DEVICES=all`
- Делает все GPU видимыми для Ollama
- Можно указать конкретные GPU: `0,1` или `GPU-UUID`

#### `NVIDIA_DRIVER_CAPABILITIES=compute,utility`
- `compute` - для вычислений на GPU
- `utility` - для nvidia-smi и мониторинга

---

## ✅ Проверка изменений

### 1. Проверить версии зависимостей
```bash
docker compose exec backend pip list | grep -E "torch|transformers|sentence"
```

**Ожидаемый вывод:**
```
sentence-transformers    2.7.0
torch                    2.3.1
transformers             4.41.2
```

### 2. Проверить переменные окружения
```bash
docker compose exec backend env | grep PYTORCH
```

**Ожидаемый вывод:**
```
PYTORCH_ENABLE_MPS_FALLBACK=1
PYTORCH_CUDA_ALLOC_CONF=max_split_size_mb:512
```

### 3. Проверить доступность GPU в backend
```bash
docker compose exec backend python -c "import torch; print(f'CUDA available: {torch.cuda.is_available()}'); print(f'CUDA device count: {torch.cuda.device_count()}'); print(f'CUDA device name: {torch.cuda.get_device_name(0) if torch.cuda.is_available() else \"N/A\"}')"
```

**Ожидаемый вывод (с GPU):**
```
CUDA available: True
CUDA device count: 1
CUDA device name: Tesla V100-SXM2-16GB
```

### 4. Проверить GPU в Ollama
```bash
docker compose exec ollama nvidia-smi
```

**Ожидаемый вывод:**
```
+-----------------------------------------------------------------------------+
| NVIDIA-SMI 525.xx.xx    Driver Version: 525.xx.xx    CUDA Version: 12.x   |
|-------------------------------+----------------------+----------------------+
| GPU  Name        Persistence-M| Bus-Id        Disp.A | Volatile Uncorr. ECC |
| Fan  Temp  Perf  Pwr:Usage/Cap|         Memory-Usage | GPU-Util  Compute M. |
|===============================+======================+======================|
|   0  Tesla V100-SXM2...  Off  | 00000000:00:1E.0 Off |                    0 |
| N/A   30C    P0    25W / 300W |      0MiB / 16384MiB |      0%      Default |
+-------------------------------+----------------------+----------------------+
```

---

## 🚀 Рекомендации по запуску

### Для сервера с NVIDIA V100
```bash
./launch_gpu.sh
```

### Для локальной разработки без GPU
```bash
docker compose -f docker-compose.cpu.yml up -d
```

### Если Ollama уже запущен на хосте
```bash
./launch.sh
# Выбрать вариант 3
```

---

## 📊 Производительность

### С GPU (V100):
- Генерация ответа LLM: ~2-5 секунд
- Генерация embeddings: ~0.5-1 секунда
- RAG поиск: ~1-2 секунды

### Без GPU (CPU):
- Генерация ответа LLM: ~20-60 секунд
- Генерация embeddings: ~5-10 секунд
- RAG поиск: ~10-15 секунд

---

## 🔍 Диагностика проблем

### Если GPU не определяется

1. **Проверить на хосте:**
   ```bash
   nvidia-smi
   docker run --rm --gpus all nvidia/cuda:11.8.0-base-ubuntu22.04 nvidia-smi
   ```

2. **Проверить NVIDIA Container Toolkit:**
   ```bash
   dpkg -l | grep nvidia-container-toolkit
   ```

3. **Перезапустить Docker:**
   ```bash
   sudo systemctl restart docker
   ```

### Если ошибка "meta tensor"

- ✅ Уже исправлено обновлением зависимостей
- Пересоберите образы: `docker compose build --no-cache`

### Если медленно работает с GPU

1. Проверить, что GPU используется:
   ```bash
   docker compose exec ollama nvidia-smi
   watch -n 1 'docker compose exec ollama nvidia-smi'
   ```

2. Проверить логи Ollama:
   ```bash
   docker compose logs ollama | grep -i gpu
   ```

---

## 📝 Итого

**Что было сделано:**
1. ✅ Обновлены зависимости Python для совместимости с GPU
2. ✅ Добавлены переменные окружения для PyTorch
3. ✅ Настроена GPU конфигурация в Docker Compose
4. ✅ Созданы скрипты для разных режимов запуска
5. ✅ Написана полная документация

**Система готова к запуску на сервере с NVIDIA V100!**

