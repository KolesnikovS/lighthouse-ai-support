#!/bin/bash

# Имя виртуального окружения
VENV_NAME="hack"

# Проверяем, существует ли виртуальное окружение
if [ -d "$VENV_NAME" ]; then
    echo "Виртуальное окружение '$VENV_NAME' уже существует. Активируем его."
else
    echo "Создаем виртуальное окружение '$VENV_NAME'."
    python3 -m venv "$VENV_NAME"
fi

# Активируем виртуальное окружение
source "$VENV_NAME/bin/activate"

# Устанавливаем зависимости
pip install --upgrade pip  # Обновляем pip до последней версии
pip install fastapi uvicorn sqlalchemy streamlit psycopg2 pydantic

# Выводим сообщение об успешной установке
echo "Зависимости успешно установлены в окружении '$VENV_NAME'!"

