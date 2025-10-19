FROM python:3.9-slim

WORKDIR /app

# Копируем зависимости
COPY requirements.txt .

# Устанавливаем зависимости
RUN pip install --no-cache-dir -r requirements.txt

# Копируем ВСЕ файлы из app в корень рабочей директории
COPY app/*.py ./
COPY init_db.py ./
COPY test_system.py ./
COPY app/example_RAG ./example_RAG

EXPOSE 8000

# Теперь модули в корне, запускаем main напрямую
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
