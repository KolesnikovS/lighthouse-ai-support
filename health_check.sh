#!/bin/bash

echo "🧪 ТЕСТИРОВАНИЕ СИСТЕМЫ SUPPORT AGENT"
echo "===================================="

BASE_URL="http://localhost:8000"

# Цвета для вывода
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Функции для красивого вывода
print_success() { echo -e "${GREEN}✅ $1${NC}"; }
print_error() { echo -e "${RED}❌ $1${NC}"; }
print_info() { echo -e "${BLUE}ℹ️  $1${NC}"; }
print_warning() { echo -e "${YELLOW}⚠️  $1${NC}"; }

# Функция для выполнения запросов и проверки ответов
make_request() {
    local description=$1
    local method=$2
    local url=$3
    local data=$4
    local expected_status=$5
    
    echo -n "Тест: $description... "
    
    if [ "$method" = "GET" ]; then
        response=$(curl -s -w "%{http_code}" "$url")
    elif [ "$method" = "POST" ]; then
        response=$(curl -s -w "%{http_code}" -X POST -H "Content-Type: application/json" -d "$data" "$url")
    fi
    
    http_code=${response: -3}
    response_body=${response%???}
    
    if [ "$http_code" -eq "$expected_status" ]; then
        print_success "HTTP $http_code"
        echo "$response_body" | head -c 200
        echo
        return 0
    else
        print_error "Ожидался HTTP $expected_status, получен $http_code"
        echo "Ответ: $response_body"
        return 1
    fi
}

# Функция для извлечения значения из JSON
extract_json_value() {
    local json=$1
    local key=$2
    echo "$json" | grep -o "\"$key\":\"[^\"]*\"" | cut -d'"' -f4
}

# Функция для проверки наличия строки в ответе
check_response_contains() {
    local response=$1
    local expected=$2
    if echo "$response" | grep -q "$expected"; then
        return 0
    else
        return 1
    fi
}

echo
print_info "1. ПРОВЕРКА ЗДОРОВЬЯ СИСТЕМЫ"
make_request "Health Check" "GET" "$BASE_URL/health" "" 200

echo
print_info "2. ПРОВЕРКА БАЗОВЫХ ЭНДПОИНТОВ"
make_request "Корневой эндпоинт" "GET" "$BASE_URL/" "" 200
make_request "Получение пользователя" "GET" "$BASE_URL/users/test_user_1" "" 200
make_request "Правила маршрутизации" "GET" "$BASE_URL/routing-rules/" "" 200

echo
print_info "3. ТЕСТИРОВАНИЕ ПАЙПЛАЙНА ОБРАБОТКИ ЗАЯВОК"

echo
print_info "3.1 ТЕСТ: СБРОС ПАРОЛЯ (Сценарий А)"
password_response=$(curl -s -X POST "$BASE_URL/tickets/" \
    -H "Content-Type: application/json" \
    -d '{
        "user_id": "test_user_1",
        "title": "Сброс пароля",
        "text": "Не могу войти в систему, забыл пароль от учетной записи"
    }')

if [ $? -eq 0 ] && echo "$password_response" | grep -q "id"; then
    print_success "Заявка создана успешно"
    password_ticket_id=$(echo "$password_response" | grep -o '"id":[0-9]*' | cut -d: -f2)
    echo "ID заявки: $password_ticket_id"
    
    # Проверяем детали заявки
    sleep 1
    ticket_details=$(curl -s "$BASE_URL/tickets/$password_ticket_id")
    if check_response_contains "$ticket_details" "Password Reset"; then
        print_success "Категория определена как Password Reset"
    else
        print_error "Неверная категория заявки"
    fi
    
    if check_response_contains "$ticket_details" "сброшен"; then
        print_success "Автоматическое действие выполнено"
    else
        print_error "Автоматическое действие не выполнено"
    fi
else
    print_error "Ошибка создания заявки на сброс пароля"
fi

echo
print_info "3.2 ТЕСТ: HOW-TO ВОПРОС (Сценарий Б)"
howto_response=$(curl -s -X POST "$BASE_URL/tickets/" \
    -H "Content-Type: application/json" \
    -d '{
        "user_id": "test_user_1", 
        "title": "Как создать отчет",
        "text": "Подскажите как создать ежемесячный финансовый отчет в системе"
    }')

if [ $? -eq 0 ] && echo "$howto_response" | grep -q "id"; then
    print_success "Заявка создана успешно"
    howto_ticket_id=$(echo "$howto_response" | grep -o '"id":[0-9]*' | cut -d: -f2)
    echo "ID заявки: $howto_ticket_id"
    
    # Проверяем детали заявки
    sleep 1
    ticket_details=$(curl -s "$BASE_URL/tickets/$howto_ticket_id")
    if check_response_contains "$ticket_details" "How-to"; then
        print_success "Категория определена как How-to"
    else
        print_error "Неверная категория заявки"
    fi
else
    print_error "Ошибка создания заявки How-to"
fi

echo
print_info "3.3 ТЕСТ: АППАРАТНАЯ ПРОБЛЕМА (Сценарий В)"
hardware_response=$(curl -s -X POST "$BASE_URL/tickets/" \
    -H "Content-Type: application/json" \
    -d '{
        "user_id": "test_user_1",
        "title": "Не работает принтер",
        "text": "Принтер в кабинете 305 не печатает, горит красная лампочка"
    }')

if [ $? -eq 0 ] && echo "$hardware_response" | grep -q "id"; then
    print_success "Заявка создана успешно"
    hardware_ticket_id=$(echo "$hardware_response" | grep -o '"id":[0-9]*' | cut -d: -f2)
    echo "ID заявки: $hardware_ticket_id"
    
    # Проверяем детали заявки
    sleep 1
    ticket_details=$(curl -s "$BASE_URL/tickets/$hardware_ticket_id")
    if check_response_contains "$ticket_details" "Hardware Failure"; then
        print_success "Категория определена как Hardware Failure"
    else
        print_error "Неверная категория заявки"
    fi
    
    if check_response_contains "$ticket_details" "ITSM-"; then
        print_success "Заявка эскалирована в ITSM систему"
    else
        print_error "Эскалация не выполнена"
    fi
else
    print_error "Ошибка создания заявки на аппаратную проблему"
fi

echo
print_info "4. ПРОВЕРКА ML-СЕРВИСОВ"

echo
print_info "4.1 ТЕСТ КЛАССИФИКАЦИИ"
classification_response=$(curl -s -X POST "$BASE_URL/api/ml/classify" \
    -H "Content-Type: application/json" \
    -d '{"text": "Не могу войти в систему, пароль не подходит"}')

if echo "$classification_response" | grep -q "Password Reset"; then
    print_success "Классификация работает корректно"
else
    print_error "Ошибка классификации"
fi

echo
print_info "4.2 ТЕСТ ГЕНЕРАЦИИ ОТВЕТА"
generation_response=$(curl -s -X POST "$BASE_URL/api/ml/generate_answer" \
    -H "Content-Type: application/json" \
    -d '{"query": "Как сбросить пароль?", "user_context": {"role": "internal", "department": "Бухгалтерия"}}')

if echo "$generation_response" | grep -q "answer"; then
    print_success "Генерация ответа работает"
else
    print_error "Ошибка генерации ответа"
fi

echo
print_info "5. ПРОВЕРКА ВНЕШНИХ СЕРВИСОВ"

echo
print_info "5.1 ТЕСТ ПОЛУЧЕНИЯ ДАННЫХ ПОЛЬЗОВАТЕЛЯ"
user_response=$(curl -s "$BASE_URL/api/internal/user/test_user_1")
if echo "$user_response" | grep -q "Бухгалтерия"; then
    print_success "Сервис пользователей работает"
else
    print_error "Ошибка сервиса пользователей"
fi

echo
print_info "5.2 ТЕСТ ВЫПОЛНЕНИЯ ДЕЙСТВИЙ"
action_response=$(curl -s -X POST "$BASE_URL/api/internal/execute_action" \
    -H "Content-Type: application/json" \
    -d '{"action_type": "reset_password", "user_id": "test_user_1"}')

if echo "$action_response" | grep -q "success"; then
    print_success "Сервис выполнения действий работает"
else
    print_error "Ошибка сервиса выполнения действий"
fi

echo
print_info "6. ПРОВЕРКА ДАШБОРДА И НАБЛЮДАЕМОСТИ"
dashboard_response=$(curl -s "$BASE_URL/admin/dashboard")
if echo "$dashboard_response" | grep -q "total_tickets"; then
    print_success "Дашборд администратора работает"
    total_tickets=$(echo "$dashboard_response" | grep -o '"total_tickets":[0-9]*' | cut -d: -f2)
    echo "Всего заявок в системе: $total_tickets"
else
    print_error "Ошибка дашборда администратора"
fi

echo
print_info "7. ПРОВЕРКА БАЗЫ ДАННЫХ"

echo
print_info "7.1 ПРОВЕРКА ТАБЛИЦ В БД"
db_check=$(docker exec support-agent-db psql -U postgres -d support_agent -t -c "SELECT COUNT(*) FROM tickets;" 2>/dev/null | tr -d ' ')

if [ -n "$db_check" ] && [ "$db_check" -gt 0 ]; then
    print_success "База данных работает, заявок: $db_check"
else
    print_error "Проблема с доступом к базе данных"
fi

echo
print_info "7.2 ПРОВЕРКА ИСТОРИИ ДЕЙСТВИЙ"
history_check=$(docker exec support-agent-db psql -U postgres -d support_agent -t -c "SELECT COUNT(*) FROM ticket_history;" 2>/dev/null | tr -d ' ')

if [ -n "$history_check" ] && [ "$history_check" -gt 0 ]; then
    print_success "Логирование работает, записей в истории: $history_check"
else
    print_error "Проблема с логированием в историю"
fi

echo
print_info "8. ФИНАЛЬНАЯ ПРОВЕРКА ВСЕХ СОЗДАННЫХ ЗАЯВОК"
all_tickets=$(curl -s "$BASE_URL/tickets/")
ticket_count=$(echo "$all_tickets" | grep -o '"id"' | wc -l)
echo "Всего заявок через API: $ticket_count"

echo
echo "===================================="
print_info "ТЕСТИРОВАНИЕ ЗАВЕРШЕНО"

# Сводка
echo
echo "📊 СВОДКА РЕЗУЛЬТАТОВ:"
echo "======================"

if [ -n "$password_ticket_id" ]; then
    echo "Сценарий А (Password Reset): ✅ Заявка #$password_ticket_id"
else
    echo "Сценарий А (Password Reset): ❌ Не выполнено"
fi

if [ -n "$howto_ticket_id" ]; then
    echo "Сценарий Б (How-to): ✅ Заявка #$howto_ticket_id"
else
    echo "Сценарий Б (How-to): ❌ Не выполнено"
fi

if [ -n "$hardware_ticket_id" ]; then
    echo "Сценарий В (Hardware): ✅ Заявка #$hardware_ticket_id"
else
    echo "Сценарий В (Hardware): ❌ Не выполнено"
fi

echo
print_info "Для просмотра деталей заявок откройте: http://localhost:8000/docs"
print_info "Для просмотра дашборда: http://localhost:8000/admin/dashboard"

echo
echo "🎉 СИСТЕМА ГОТОВА К РАБОТЕ!"
