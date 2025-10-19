from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import text, func
from typing import List, Dict, Any
import random
import logging
import json
import database
import models
import schemas
from ml_service import ollama_service
from logging_service import support_logger, log_ticket_created, log_ticket_classified, log_answer_generated, log_ticket_escalated, log_feedback_received, log_agent_assigned, log_notification_sent

# Таблицы будут созданы через init_db.py

app = FastAPI(
    title="Поддержка Лайтхаус",
    description="Интеллектуальная система технической поддержки",
    version="1.0.0"
)

@app.on_event("startup")
async def startup_event():
    """Инициализация начальных данных при старте"""
    try:
        # Создаем таблицы если их нет
        models.Base.metadata.create_all(bind=database.engine)
        print("✅ Таблицы созданы")
        
        db = database.SessionLocal()
        
        # Создаем тестового пользователя если нет пользователей
        if db.query(models.User).count() == 0:
            from user_service import UserService
            user_service = UserService(db)
            created_users = user_service.create_test_users()
            print(f"✅ Создано {len(created_users)} тестовых пользователей")
        
        # Создаем правила маршрутизации если их нет
        if db.query(models.RoutingRules).count() == 0:
            rules = [
                models.RoutingRules(
                    category="Password Reset", 
                    department=None, 
                    support_group="L1",
                    priority_threshold="high",
                    auto_resolve=True,
                    escalation_timeout=2
                ),
                models.RoutingRules(
                    category="Hardware Failure", 
                    department=None, 
                    support_group="L2-Hardware",
                    priority_threshold="medium",
                    auto_resolve=False,
                    escalation_timeout=24
                ),
                models.RoutingRules(
                    category="Software Issue", 
                    department="Бухгалтерия", 
                    support_group="L2-SAP",
                    priority_threshold="medium",
                    auto_resolve=False,
                    escalation_timeout=12
                ),
                models.RoutingRules(
                    category="How-to", 
                    department=None, 
                    support_group="L1",
                    priority_threshold="low",
                    auto_resolve=True,
                    escalation_timeout=48
                ),
            ]
            db.add_all(rules)
            db.commit()
            print("✅ Созданы правила маршрутизации")
            
        # Создаем тестовых операторов поддержки если их нет
        if db.query(models.SupportAgent).count() == 0:
            agents = [
                models.SupportAgent(
                    name="Анна Петрова",
                    email="anna.petrova@company.com",
                    support_group="L1",
                    is_online=True,
                    skills='["password_reset", "basic_support"]'
                ),
                models.SupportAgent(
                    name="Михаил Сидоров",
                    email="mikhail.sidorov@company.com",
                    support_group="L2-Hardware",
                    is_online=True,
                    skills='["hardware", "printers", "network"]'
                ),
                models.SupportAgent(
                    name="Елена Козлова",
                    email="elena.kozlova@company.com",
                    support_group="L2-SAP",
                    is_online=True,
                    skills='["sap", "finance", "accounting"]'
                ),
            ]
            db.add_all(agents)
            db.commit()
            print("✅ Созданы тестовые операторы поддержки")
        
        # Создаем примеры документов для базы знаний если их нет
        if db.query(models.KnowledgeDocument).count() == 0:
            from rag_service import RAGService
            rag_service = RAGService(db)
            created_docs = rag_service.create_sample_documents()
            print(f"✅ Создано {len(created_docs)} примеров документов для базы знаний")
        
        # RAG v2 будет инициализирован при первом использовании (lazy loading)
        print("📚 RAG v2 будет инициализирован при первом запросе")
        
        db.close()
        print("✅ Инициализация завершена успешно")
            
    except Exception as e:
        print(f"❌ Ошибка при инициализации: {e}")
        import traceback
        traceback.print_exc()

# === ВНУТРЕННИЕ ФУНКЦИИ ДЛЯ РАБОТЫ С ДАННЫМИ ===

async def get_user_data(user_id: str) -> schemas.UserInfoResponse:
    """Внутренняя функция для получения данных пользователя (без HTTP)"""
    # Используем реальный сервис пользователей
    from user_service import UserService
    from database import SessionLocal
    
    db = SessionLocal()
    try:
        user_service = UserService(db)
        user = user_service.get_user_by_id(user_id)
        
        if user:
            return schemas.UserInfoResponse(
                id=user.id,
                name=user.name,
                role=user.role,
                department=user.department
            )
        else:
            # Fallback к mock данным
    mock_users = {
        "test_user_1": schemas.UserInfoResponse(
            id="test_user_1",
            name="Иван Иванов",
            role="internal",
            department="Бухгалтерия"
        ),
        "user_2": schemas.UserInfoResponse(
            id="user_2",
            name="Мария Сидорова",
            role="vip", 
            department="Финансы"
        ),
        "user_3": schemas.UserInfoResponse(
            id="user_3",
            name="Петр Петров",
            role="external",
            department="Партнеры"
        )
    }
    
    user_data = mock_users.get(user_id, schemas.UserInfoResponse(
        id=user_id,
        name=f"Пользователь {user_id}",
        role="internal",
        department="Общий"
    ))
    
    return user_data
    finally:
        db.close()

# Эндпоинт остаётся для внешних вызовов, но использует внутреннюю функцию
@app.get("/api/internal/user/{user_id}", response_model=schemas.UserInfoResponse)
async def get_user_info_endpoint(user_id: str):
    """Эмуляция HR-системы - возвращает данные пользователя"""
    return await get_user_data(user_id)



# Обновляем функцию execute_action чтобы использовать внутреннюю функцию
@app.post("/api/internal/execute_action", response_model=schemas.ExecuteActionResponse)
async def execute_action(action_data: schemas.ExecuteActionRequest):
    """Эмуляция выполнения автоматического действия"""
    print("Эмуляция выполнения автоматического действия")
    if action_data.action_type == "reset_password":
        # Используем внутреннюю функцию вместо HTTP-вызова
        user_info = await get_user_info_endpoint(action_data.user_id)
        print(f"got user {user_info.dict()} from hr system")
        
        resp = schemas.ExecuteActionResponse(
            status="success", 
            message=f"Пароль для пользователя {user_info.name} сброшен. Новый пароль отправлен на email."
        )
        print(resp)
        return resp
    elif action_data.action_type == "create_user":
        resp = schemas.ExecuteActionResponse(
            status="success",
            message=f"Создана учетная запись для пользователя {action_data.user_id}"
        )
        print(resp)
        return resp
    else:
        resp = schemas.ExecuteActionResponse(
            status="error", 
            message=f"Неизвестный тип действия: {action_data.action_type}"
        )
        print(resp)
        return resp


@app.post("/api/internal/create_ticket_for_human", response_model=schemas.CreateHumanTicketResponse)
async def create_human_ticket(escalation_data: schemas.CreateHumanTicketRequest):
    """Эмуляция создания заявки для человеческой поддержки"""
    ticket_id = f"ITSM-{random.randint(10000, 99999)}"
    
    return {
        "status": "success",
        "ticket_id": ticket_id
    }

# === ЗАГЛУШКИ ML-СЕРВИСОВ ===
# === ВНУТРЕННИЕ ФУНКЦИИ ДЛЯ ML-СЕРВИСОВ ===

async def classify_ticket_internal(text: str) -> schemas.ClassificationResponse:
    """Внутренняя функция классификации заявки через ML"""
    try:
        # Используем реальный ML-сервис
        async with ollama_service as service:
            result = await service.classify_text(text)
            
        support_logger.log_ml_event(
            event="classification",
            model="qwen2.5:7b-instruct-q4_K_M",
            confidence=result.get("confidence", 0.8),
            category=result["category"],
            priority=result["priority"]
        )
            
        return schemas.ClassificationResponse(
            category=result["category"],
            priority=result["priority"],
            entities=result["entities"]
        )
    except Exception as e:
        support_logger.log_error(e, service="ML Service", action="classify")
        logging.error(f"Ошибка ML классификации: {e}")
        # Fallback к простой логике
    text_lower = text.lower()
    
    if any(word in text_lower for word in ['парол', 'password', 'логин', 'войти', 'учетн']):
        category = "Password Reset"
        priority = "high"
        entities = ["user_account"]
    elif any(word in text_lower for word in ['принтер', 'компьютер', 'мыш', 'клавиатур', 'монитор']):
        category = "Hardware Failure" 
        priority = "medium"
        entities = ["hardware"]
    elif any(word in text_lower for word in ['как', 'настроить', 'инструкц', 'сделать', 'найти']):
        category = "How-to"
        priority = "low" 
        entities = ["procedure"]
    elif any(word in text_lower for word in ['счет', 'отчет', 'бухгалтер', 'финанс']):
        category = "Software Issue"
        priority = "medium"
        entities = ["software", "finance"]
    else:
        category = "Other"
        priority = "low"
        entities = ["general"]
        
    return schemas.ClassificationResponse(
        category=category,
        priority=priority,
        entities=entities
    )

async def generate_answer_internal(query: str, user_context: Dict[str, Any]) -> schemas.MLAnswerResponse:
    """Внутренняя функция генерации ответа через RAG"""
    try:
        # Используем новый RAG сервис v2 с LanceDB
        from rag_service_v2 import rag_service_v2
        import asyncio
        from concurrent.futures import ThreadPoolExecutor
        
        # Получаем ответ с RAG (синхронная функция в async контексте)
        loop = asyncio.get_event_loop()
        with ThreadPoolExecutor() as executor:
            rag_result = await loop.run_in_executor(
                executor,
                rag_service_v2.get_answer_with_rag,
                query,
                user_context
            )
        
        answer = rag_result.get("answer", "")
        confidence_score = rag_result.get("confidence", 0.5)
        
        # Определяем уровень уверенности
        if confidence_score >= 0.7:
            confidence = "high"
        elif confidence_score >= 0.5:
            confidence = "medium"
        else:
            confidence = "low"
        
        support_logger.log_ml_event(
            event="answer_generated",
            model="qwen2.5:7b-instruct-q4_K_M",
            user_id=user_context.get("id"),
            answer_length=len(answer),
            documents_used=len(rag_result.get("sources", []))
        )
            
        return schemas.MLAnswerResponse(
            answer=answer,
            confidence=confidence
        )
    except Exception as e:
        support_logger.log_error(e, service="ML Service", action="generate_answer", user_id=user_context.get("id"))
        logging.error(f"Ошибка генерации ответа: {e}")
        # Fallback к простым ответам
    simple_responses = {
        "Password Reset": "Для сброса пароля перейдите на страницу восстановления пароля и следуйте инструкциям. Если проблемы сохраняются, обратитесь в службу поддержки.",
        "Hardware Failure": "Проверьте подключение оборудования. Если проблема не решена, создана заявка для технического специалиста.",
        "How-to": "Инструкция по решению вашей проблемы доступна в базе знаний. Вы также можете обратиться к руководству пользователя.",
        "Software Issue": "Проблема зафиксирована. Наши разработчики работают над решением. Ожидайте обновления.",
        "Other": "Ваш запрос получен. Специалист свяжется с вами в ближайшее время для уточнения деталей."
    }
    
    # Определяем категорию по тексту запроса
    query_lower = query.lower()
    if any(word in query_lower for word in ['парол', 'password']):
        category = "Password Reset"
    elif any(word in query_lower for word in ['принтер', 'компьютер']):
        category = "Hardware Failure"
    elif any(word in query_lower for word in ['как', 'настроить']):
        category = "How-to" 
    elif any(word in query_lower for word in ['счет', 'отчет']):
        category = "Software Issue"
    else:
        category = "Other"
    
    answer = simple_responses.get(category, "Спасибо за обращение! Мы работаем над вашим запросом.")
    
    # Добавляем персонализацию на основе контекста пользователя
    if user_context:
        dept = user_context.get('department', '')
        if dept:
            answer = f"Учитывая, что вы из отдела {dept}: {answer}"
    
    return schemas.MLAnswerResponse(
        answer=answer,
            confidence="medium"
    )

async def check_confidence_internal(query: str, answer: str) -> schemas.MLAnswerResponse:
    """Внутренняя функция проверки уверенности ответа через ML"""
    try:
        # Используем реальный ML-сервис
        async with ollama_service as service:
            result = await service.check_answer_confidence(query, answer)
            
        confidence_score = result.get("confidence", 0.5)
        confidence_level = "high" if confidence_score > 0.8 else "medium" if confidence_score > 0.5 else "low"
        
        return schemas.MLAnswerResponse(
            answer=answer,
            confidence=confidence_level
        )
    except Exception as e:
        logging.error(f"Ошибка проверки уверенности: {e}")
        # Fallback к простой эвристике
    query_lower = query.lower()
    answer_lower = answer.lower()
    
    if len(answer) > 20 and any(keyword in answer_lower for keyword in ['парол', 'инструкц', 'настрой', 'провер']):
        confidence = "high"
    else:
        confidence = "low"
        
    return schemas.MLAnswerResponse(
        answer=answer,
        confidence=confidence
    )

# Эндпоинты остаются для внешних вызовов, но используют внутренние функции
@app.post("/api/ml/classify", response_model=schemas.ClassificationResponse)
async def classify_ticket_endpoint(request: schemas.ClassificationRequest):
    """Заглушка классификации заявки"""
    return await classify_ticket_internal(request.text)

@app.post("/api/ml/generate_answer", response_model=schemas.MLAnswerResponse)
async def generate_answer_endpoint(request: schemas.MLAnswerRequest):
    """Заглушка генерации ответа через RAG"""
    return await generate_answer_internal(request.query, request.user_context)

@app.post("/api/ml/check_confidence", response_model=schemas.MLAnswerResponse)
async def check_confidence_endpoint(request: dict):
    """Заглушка проверки уверенности ответа"""
    return await check_confidence_internal(
        request.get("query", ""), 
        request.get("answer", "")
    )


# === ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ДЛЯ RAG ===

async def get_relevant_documents(query: str, user_context: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Получает релевантные документы для RAG с учетом доступа пользователя"""
    from rag_service import RAGService
    from database import SessionLocal
    
    db = SessionLocal()
    try:
        rag_service = RAGService(db)
        
        # Ищем релевантные документы через RAG
        search_results = rag_service.search_documents(query, user_context, limit=3)
        
        if search_results:
            # Преобразуем результаты поиска в формат для ML
            documents = []
            for result in search_results:
                documents.append({
                    "title": result["document"]["title"],
                    "content": result["chunk_text"],
                    "source": result["document"]["source"],
                    "similarity": result["similarity"],
                    "extra_data": result["extra_data"]
                })
            return documents
        else:
            # Fallback к базовым документам если поиск не дал результатов
            return await _get_fallback_documents(user_context)
            
    finally:
        db.close()

async def _get_fallback_documents(user_context: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Fallback документы если RAG поиск не работает"""
    from user_service import UserService
    from database import SessionLocal
    
    # Базовые документы с разными уровнями доступа
    all_docs = [
        {
            "title": "Руководство по сбросу пароля",
            "content": "Для сброса пароля перейдите в раздел 'Безопасность' в личном кабинете и нажмите 'Забыли пароль?'",
            "source": "kb_password_reset.md",
            "access_level": "standard",
            "departments": []
        },
        {
            "title": "Устранение проблем с принтером", 
            "content": "Проверьте подключение USB кабеля, убедитесь что принтер включен и есть бумага",
            "source": "kb_printer_troubleshooting.md",
            "access_level": "standard",
            "departments": []
        },
        {
            "title": "Настройка SAP для бухгалтерии",
            "content": "Для настройки SAP перейдите в модуль FI и создайте новую компанию",
            "source": "kb_sap_setup.md",
            "access_level": "elevated",
            "departments": ["Бухгалтерия", "Финансы"]
        },
        {
            "title": "Административные функции системы",
            "content": "Доступ к административным функциям только для пользователей с правами администратора",
            "source": "kb_admin_functions.md",
            "access_level": "admin",
            "departments": []
        }
    ]
    
    # Фильтруем документы по доступу пользователя
    db = SessionLocal()
    try:
        user_service = UserService(db)
        filtered_docs = user_service.filter_documents_by_access(user_context, all_docs)
        return filtered_docs
    finally:
        db.close()

def determine_support_group(category: str, department: str) -> str:
    """Определение группы поддержки на основе правил маршрутизации"""
    # Расширенная логика маршрутизации
    rules = {
        "Password Reset": "L1",
        "Hardware Failure": "L2-Hardware", 
        "Software Issue": "L2-Software",
        "How-to": "L1",
        "Other": "L1"
    }
    
    # Специальные правила для отделов
    if category == "Software Issue" and department == "Бухгалтерия":
        return "L2-SAP"
    
    # Правила на основе приоритета
    if category == "Password Reset":
        return "L1"  # Высокий приоритет - быстрый ответ
    
    return rules.get(category, "L1")



# === ВНУТРЕННИЕ ФУНКЦИИ ДЛЯ ВНЕШНИХ СЕРВИСОВ ===

async def create_human_ticket_internal(escalation_data: schemas.CreateHumanTicketRequest) -> schemas.CreateHumanTicketResponse:
    """Внутренняя функция создания заявки для человеческой поддержки"""
    ticket_id = f"ITSM-{random.randint(10000, 99999)}"
    
    return schemas.CreateHumanTicketResponse(
        status="success",
        ticket_id=ticket_id
    )

# Эндпоинт остается для внешних вызовов
@app.post("/api/internal/create_ticket_for_human", response_model=schemas.CreateHumanTicketResponse)
async def create_human_ticket_endpoint(escalation_data: schemas.CreateHumanTicketRequest):
    """Эмуляция создания заявки для человеческой поддержки"""
    return await create_human_ticket_internal(escalation_data)



async def escalate_to_human(ticket: models.Ticket, classification: schemas.ClassificationResponse, 
                          reason: str, db: Session) -> str:
    print("Эскалация заявки к человеческой поддержке")

    # Определяем группу поддержки на основе категории и отдела
    support_group = determine_support_group(ticket.category, "")
    print("Определение группы поддержки:")
    print(support_group)
    escalation_data = schemas.CreateHumanTicketRequest(
        support_group=support_group,
        details=f"Категория: {ticket.category}. Приоритет: {classification.priority}. {ticket.title}"
    ) 
    print('Эскалационные данные:')
    print(escalation_data)
    escalation_result = await create_human_ticket_internal(escalation_data)
    print('Escalation res:', escalation_result)    
    
    # Логируем эскалацию
    escalation_history = models.TicketHistory(
        ticket_id=ticket.id,
        action="escalation",
        details=f"Эскалировано в группу: {support_group}. Причина: {reason}. Тикет: {escalation_result.ticket_id}",
        service_called="External Service /create_ticket_for_human"
    )
    db.add(escalation_history)
    print('история добавлена', escalation_history)
    
    return f"🔄 Создана заявка для специалистов ({support_group}): {escalation_result.ticket_id}. С вами свяжутся в ближайшее время."



async def orchestrate_ticket_processing(ticket: models.Ticket, classification: schemas.ClassificationResponse, 
                                      user_info: schemas.UserInfoResponse, db: Session) -> str:
    """Бизнес-логика оркестрации заявки"""
    
    category = classification.category
    
    # Сценарий А: Автоматическое действие (Password Reset)
    if category == "Password Reset":
        print("🔧 Сценарий А: Автоматическое действие - сброс пароля")
        
        action_result = await execute_action(schemas.ExecuteActionRequest(
            action_type="reset_password",
            user_id=ticket.user_id
        ))
        
        # Логируем выполнение действия
        action_history = models.TicketHistory(
            ticket_id=ticket.id,
            action="auto_action_executed",
            details=f"Выполнено: {action_result.message}",
            service_called="External Service /execute_action"
        )
        db.add(action_history)
        
        return f"✅ {action_result.message}. Рекомендуем установить новый пароль при следующем входе в систему."
    
    # Сценарий Б: RAG-ответ (How-to вопросы)
    elif category == "How-to":
        print("🤖 Сценарий Б: RAG-ответ")
        
        # Используем внутреннюю функцию вместо HTTP-вызова
        rag_response = await generate_answer_internal(
            query=ticket.title or "",
            user_context={"role": user_info.role, "department": user_info.department}
        )
        
        # Логируем генерацию ответа
        rag_history = models.TicketHistory(
            ticket_id=ticket.id,
            action="rag_response_generated",
            details=f"Сгенерирован ответ через RAG",
            service_called="ML Service /generate_answer"
        )
        db.add(rag_history)
        
        # ШАГ 6: Контроль - проверка уверенности
        # Используем внутреннюю функцию вместо HTTP-вызова
        confidence_check = await check_confidence_internal(
            query=ticket.title or "",
            answer=rag_response.answer
        )
        
        # Логируем проверку уверенности
        confidence_history = models.TicketHistory(
            ticket_id=ticket.id,
            action="confidence_check",
            details=f"Уверенность ответа: {confidence_check.confidence}",
            service_called="ML Service /check_confidence"
        )
        db.add(confidence_history)
        
        # Если уверенность низкая - переходим к эскалации
        if confidence_check.confidence == "low":
            print("⚠️  Низкая уверенность - переход к эскалации")
            return await escalate_to_human(ticket, classification, "low_confidence", db)
        
        return rag_response.answer
    
    # Сценарий В: Эскалация (Hardware Failure или другие случаи)
    else:
        print("👥 Сценарий В: Эскалация")
        return await escalate_to_human(ticket, classification, "category_based", db)


def check_if_use_rag(text: str, category: str = None) -> tuple[bool, bool]:
    """
    Определить, нужно ли использовать RAG для ответа
    
    Returns:
        (use_rag: bool, force_answer: bool) - использовать RAG и обязательно ли отвечать
    """
    # Ключевые слова для хакатона - ВСЕГДА отвечаем через RAG
    hackathon_keywords = ['хакатон', 'hackathon', 'дедлайн', 'регистрация', 'площадка', 
                          'моспром', 'росатом', 'кейс', 'защита', 'мастер-класс',
                          'открой', 'откр', 'расписание', 'чек-пойнт', 'команд']
    
    # Технические ключевые слова - пробуем RAG, но не обязательно отвечаем
    tech_keywords = ['kubernetes', 'docker', 'postgres', 'redis', 'vpn', 'wifi', 
                     'sso', 'vault', 'jenkins', 'gitlab', 'jira', 'confluence',
                     'grafana', 'prometheus', '1c', 'edi']
    
    text_lower = text.lower()
    
    # Проверяем ключевые слова хакатона - ВСЕГДА отвечаем
    if any(keyword in text_lower for keyword in hackathon_keywords):
        return (True, True)  # Использовать RAG И обязательно ответить
    
    # Проверяем технические ключевые слова - пробуем RAG
    if any(keyword in text_lower for keyword in tech_keywords):
        return (True, False)  # Использовать RAG, но проверить уверенность
    
    # Для категорий "How-to" всегда используем RAG
    if category == "How-to":
        return (True, False)
    
    # Для "Software Issue" тоже пробуем RAG
    if category == "Software Issue":
        return (True, False)
    
    return (False, False)

async def process_ticket_pipeline(ticket_data: schemas.TicketCreate, db: Session) -> models.Ticket:
    """Полный пайплайн обработки заявки с трассировкой и умным RAG"""
    from tracing_service import TracingService
    from rag_service_v2 import rag_service_v2
    import asyncio
    from concurrent.futures import ThreadPoolExecutor
    
    tracing_service = TracingService(db)
    
    # ШАГ 1: Прием заявки (уже выполнено)
    print("🎯 ШАГ 1: Заявка принята")
    
    # ШАГ 2: Обогащение - получение данных пользователя
    user_info = await get_user_data(ticket_data.user_id)
    user_context = {
        "id": ticket_data.user_id,
        "name": user_info.name,
        "department": user_info.department,
        "role": user_info.role
    }
    print(f"✅ ШАГ 2: Обогащение - пользователь {user_info.name} ({user_info.department})")
    
    # ШАГ 3: Классификация
    print('starting step3')
    classification = await classify_ticket_internal(ticket_data.text)
    print(f"✅ ШАГ 3: Классификация - {classification.category} ({classification.priority})")
    
    # ШАГ 3.5: Проверка, можно ли ответить через RAG
    should_use_rag, force_answer = check_if_use_rag(ticket_data.text, classification.category)
    
    if should_use_rag:
        print(f"🔍 ШАГ 3.5: Попытка ответить через RAG... (force_answer={force_answer})")
        try:
            loop = asyncio.get_event_loop()
            with ThreadPoolExecutor() as executor:
                rag_result = await loop.run_in_executor(
                    executor,
                    rag_service_v2.get_answer_with_rag,
                    ticket_data.text,
                    user_context
                )
            
            # Для вопросов про хакатон ВСЕГДА отвечаем, для остальных проверяем уверенность
            should_auto_resolve = force_answer or (rag_result.get('confidence', 0) >= 0.5)
            
            if should_auto_resolve and rag_result.get('answer'):
                confidence = rag_result.get('confidence', 0)
                print(f"✅ ШАГ 3.5: RAG ответил (уверенность: {confidence}, принудительно: {force_answer}), создаём resolved тикет")
                
                # Создаем заявку со статусом resolved
                db_ticket = models.Ticket(
                    user_id=ticket_data.user_id,
                    title=ticket_data.title,
                    status="resolved",
                    category=classification.category,
                    priority=classification.priority
                )
                db.add(db_ticket)
                db.commit()
                db.refresh(db_ticket)
                
                # Сохраняем вопрос пользователя
                user_message = models.TicketMessage(
                    ticket_id=db_ticket.id,
                    sender="user",
                    text=ticket_data.text
                )
                db.add(user_message)
                
                # Форматируем ответ RAG с источниками
                answer_with_sources = rag_result['answer']
                sources = rag_result.get('sources', [])
                
                # Добавляем информацию об источниках в читаемом формате
                if sources:
                    answer_with_sources += "\n\n📚 **Источники:**\n"
                    for idx, source in enumerate(sources, 1):
                        answer_with_sources += f"\n**[{idx}] {source['title']}**\n"
                        answer_with_sources += f"Источник: `{source['source']}`\n"
                        answer_with_sources += f"Релевантность: {source['similarity']:.1%}\n"
                        if 'text_preview' in source:
                            answer_with_sources += f"```\n{source['text_preview']}\n```\n"
                
                # Сохраняем ответ RAG
                rag_message = models.TicketMessage(
                    ticket_id=db_ticket.id,
                    sender="system",
                    text=answer_with_sources
                )
                db.add(rag_message)
                db.commit()
                
                # Логируем RAG ответ
                tracing_service.log_action(
                    ticket_id=db_ticket.id,
                    action="rag_auto_resolved",
                    details=f"Заявка автоматически решена через RAG (уверенность: {confidence}, принудительно: {force_answer})",
                    service_called="RAG Service v2",
                    user_id=ticket_data.user_id,
                    extra_data={
                        "confidence": confidence,
                        "force_answer": force_answer,
                        "sources_count": len(rag_result.get('sources', []))
                    }
                )
                
                print(f"✅ Заявка автоматически решена через RAG (ID: {db_ticket.id})")
                return db_ticket
            else:
                print(f"⚠️ Уверенность RAG низкая ({rag_result.get('confidence', 0)}), создаём тикет в очереди")
        except Exception as e:
            print(f"⚠️ Ошибка RAG: {e}, создаём обычный тикет")
    
    # Создаем заявку с полученными данными
    db_ticket = models.Ticket(
        user_id=ticket_data.user_id,
        title=ticket_data.title,
        status="in_progress",
        category=classification.category,
        priority=classification.priority
    )
    db.add(db_ticket)
    db.commit()
    db.refresh(db_ticket)
    
    # Логируем создание заявки
    tracing_service.log_action(
        ticket_id=db_ticket.id,
        action="ticket_created",
        details="Заявка создана и сохранена в БД",
        service_called="Ticket Service",
        user_id=ticket_data.user_id,
        extra_data={"category": classification.category, "priority": classification.priority}
    )
    
    print('logging began')
    # Логируем обогащение и классификацию с правильным ticket_id
    enrichment_history = models.TicketHistory(
        ticket_id=db_ticket.id,
        action="enrichment",
        details=f"Получены данные пользователя: {user_info.role}, {user_info.department}",
        service_called="Internal Service /user/{user_id}",
        user_id=ticket_data.user_id
    )
    db.add(enrichment_history)
    
    classification_history = models.TicketHistory(
        ticket_id=db_ticket.id,
        action="classification", 
        details=f"Категория: {classification.category}, Приоритет: {classification.priority}",
        service_called="ML Service /classify",
        user_id=ticket_data.user_id,
        extra_data=json.dumps({"category": classification.category, "priority": classification.priority, "entities": classification.entities})
    )
    db.add(classification_history)
    
    creation_history = models.TicketHistory(
        ticket_id=db_ticket.id,
        action="ticket_created",
        details="Заявка создана и сохранена в БД",
        service_called="Database"
    )
    db.add(creation_history)
    print('logging end')
    
    # Сохраняем первоначальное сообщение пользователя
    db_message = models.TicketMessage(
        ticket_id=db_ticket.id,
        sender="user",
        text=ticket_data.text
    )
    db.add(db_message)
    
    # ШАГ 4: Сохранение (уже выполнено)
    print("✅ ШАГ 4: Заявка сохранена в БД")
    
    # ШАГ 5: Оркестрация - принятие решения на основе категории
    print("🎯 ШАГ 5: Оркестрация - принятие решения")
    
    final_response = await orchestrate_ticket_processing(
        db_ticket, classification, user_info, db
    )
    print('final resp', final_response)
    
    # ШАГ 6: Сохранение ответа агента
    if final_response:
        db_agent_message = models.TicketMessage(
            ticket_id=db_ticket.id,
            sender="agent",
            text=final_response,
            is_auto_response=True
        )
        db.add(db_agent_message)
        
        # Обновляем статус заявки
        db_ticket.status = "closed" if db_ticket.category == "Password Reset" else "awaiting_feedback"
    
    db.commit()
    db.refresh(db_ticket)
    
    print(f"✅ ШАГ 6-7: Ответ сформирован и отправлен")
    
    return db_ticket








# === ОСНОВНЫЕ ЭНДПОИНТЫ API ===

@app.get("/")
async def root():
    return {"message": "Поддержка Лайтхаус API"}

@app.get("/health")
async def health_check(db: Session = Depends(database.get_db)):
    """Проверка здоровья сервиса и БД"""
    try:
        # Исправлено для SQLAlchemy 2.0
        db.execute(text("SELECT 1"))
        return {
            "status": "healthy",
            "database": "connected",
            "service": "Поддержка Лайтхаус"
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database connection failed: {str(e)}"
        )

# Эндпоинты для управления пользователями
@app.get("/api/users/{user_id}/context")
async def get_user_context(user_id: str, db: Session = Depends(database.get_db)):
    """Получить контекст пользователя для ML"""
    from user_service import UserService
    service = UserService(db)
    
    context = service.get_user_context(user_id)
    return context

@app.get("/api/users/{user_id}/permissions")
async def get_user_permissions(user_id: str, db: Session = Depends(database.get_db)):
    """Получить разрешения пользователя"""
    from user_service import UserService
    service = UserService(db)
    
    user = service.get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    permissions = json.loads(user.permissions) if user.permissions else []
    return {
        "user_id": user_id,
        "access_level": user.access_level,
        "permissions": permissions
    }

@app.post("/api/users/{user_id}/permissions")
async def update_user_permissions(user_id: str, permissions_data: dict, db: Session = Depends(database.get_db)):
    """Обновить разрешения пользователя"""
    from user_service import UserService
    service = UserService(db)
    
    success = service.update_user_permissions(user_id, permissions_data["permissions"])
    
    if success:
        return {"status": "success", "message": "Разрешения обновлены"}
    else:
        raise HTTPException(status_code=400, detail="Не удалось обновить разрешения")

@app.get("/api/users/statistics")
async def get_user_statistics(db: Session = Depends(database.get_db)):
    """Получить статистику пользователей"""
    from user_service import UserService
    service = UserService(db)
    
    return service.get_user_statistics()

@app.post("/api/users/test-data")
async def create_test_users(db: Session = Depends(database.get_db)):
    """Создать тестовых пользователей"""
    from user_service import UserService
    service = UserService(db)
    
    created_users = service.create_test_users()
    return {"status": "success", "created_count": len(created_users)}

# Эндпоинты для операторов поддержки
@app.get("/api/support/agents")
async def get_support_agents(db: Session = Depends(database.get_db)):
    """Получить список операторов поддержки"""
    agents = db.query(models.SupportAgent).all()
    return agents

@app.post("/api/support/agents")
async def create_support_agent(agent_data: dict, db: Session = Depends(database.get_db)):
    """Создать нового оператора поддержки"""
    from support_service import SupportService
    service = SupportService(db)
    
    agent = service.create_support_agent(
        name=agent_data["name"],
        email=agent_data["email"],
        support_group=agent_data["support_group"],
        skills=agent_data.get("skills", [])
    )
    
    return agent

@app.post("/api/support/assign/{ticket_id}")
async def assign_ticket_to_agent(ticket_id: int, agent_id: int, db: Session = Depends(database.get_db)):
    """Назначить заявку оператору"""
    from support_service import SupportService
    service = SupportService(db)
    
    success = service.assign_ticket_to_agent(ticket_id, agent_id)
    
    if success:
        return {"status": "success", "message": "Заявка назначена оператору"}
    else:
        raise HTTPException(status_code=400, detail="Не удалось назначить заявку")

@app.post("/api/support/escalate/{ticket_id}")
async def escalate_ticket(ticket_id: int, escalation_data: dict, db: Session = Depends(database.get_db)):
    """Эскалировать заявку"""
    from support_service import SupportService
    service = SupportService(db)
    
    success = service.escalate_ticket(
        ticket_id=ticket_id,
        reason=escalation_data["reason"],
        target_group=escalation_data.get("target_group")
    )
    
    if success:
        return {"status": "success", "message": "Заявка эскалирована"}
    else:
        raise HTTPException(status_code=400, detail="Не удалось эскалировать заявку")

@app.get("/api/support/statistics")
async def get_support_statistics(db: Session = Depends(database.get_db)):
    """Получить статистику операторов поддержки"""
    from support_service import SupportService
    service = SupportService(db)
    
    return service.get_agent_statistics()

@app.post("/api/support/auto-assign")
async def auto_assign_tickets(db: Session = Depends(database.get_db)):
    """Автоматически назначить заявки операторам"""
    from support_service import SupportService
    service = SupportService(db)
    
    assigned_count = service.auto_assign_tickets()
    return {"status": "success", "assigned_count": assigned_count}

# Эндпоинты для пользователей
@app.get("/users/{user_id}", response_model=schemas.UserResponse)
async def get_user(user_id: str, db: Session = Depends(database.get_db)):
    """Получить информацию о пользователе"""
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user

@app.post("/users/", response_model=schemas.UserResponse)
async def create_user(user: schemas.UserCreate, db: Session = Depends(database.get_db)):
    """Создать нового пользователя"""
    # Проверяем, существует ли пользователь
    existing_user = db.query(models.User).filter(models.User.id == user.id).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="User already exists")
    
    db_user = models.User(**user.dict())
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

# Эндпоинты для заявок
@app.get("/tickets/", response_model=List[schemas.TicketResponse])
async def get_tickets(skip: int = 0, limit: int = 100, db: Session = Depends(database.get_db)):
    """Получить список заявок"""
    tickets = db.query(models.Ticket).offset(skip).limit(limit).all()
    return tickets

@app.post("/tickets/", response_model=schemas.TicketResponse)
async def create_ticket(ticket_data: schemas.TicketCreate, db: Session = Depends(database.get_db)):
    """Создать новую заявку и запустить полный цикл обработки"""
    try:
        # Запускаем полный пайплайн обработки
        processed_ticket = await process_ticket_pipeline(ticket_data, db)
        return processed_ticket
        
    except Exception as e:
        # В случае ошибки логируем и возвращаем ошибку
        # Создаем временную заявку для логирования ошибки
        db_ticket = models.Ticket(
            user_id=ticket_data.user_id,
            title=ticket_data.title,
            status="error",
            category="System Error"
        )
        db.add(db_ticket)
        db.commit()
        db.refresh(db_ticket)
        
        error_history = models.TicketHistory(
            ticket_id=db_ticket.id,
            action="pipeline_error",
            details=f"Ошибка в пайплайне обработки: {str(e)}",
            service_called="System"
        )
        db.add(error_history)
        db.commit()
        
        raise HTTPException(
            status_code=500,
            detail=f"Ошибка обработки заявки: {str(e)}"
        )

@app.get("/tickets/{ticket_id}")
async def get_ticket(ticket_id: int, db: Session = Depends(database.get_db)):
    """Получить детальную информацию о заявке"""
    ticket = db.query(models.Ticket).filter(models.Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    
    # Получаем связанные данные
    user = db.query(models.User).filter(models.User.id == ticket.user_id).first()
    messages = db.query(models.TicketMessage).filter(models.TicketMessage.ticket_id == ticket_id).all()
    history = db.query(models.TicketHistory).filter(models.TicketHistory.ticket_id == ticket_id).all()
    
    return {
        "id": ticket.id,
        "user_id": ticket.user_id,
        "status": ticket.status,
        "category": ticket.category,
        "priority": ticket.priority,
        "title": ticket.title,
        "created_at": ticket.created_at,
        "updated_at": ticket.updated_at,
        "user": user,
        "messages": messages,
        "history": history
    }



# Эндпоинты для управления жизненным циклом знаний
@app.post("/api/knowledge/{document_id}/mark-review")
async def mark_document_for_review(document_id: int, reason: str, reviewer_id: str = None, db: Session = Depends(database.get_db)):
    """Пометить документ для пересмотра"""
    from knowledge_aging_service import KnowledgeAgingService
    
    aging_service = KnowledgeAgingService(db)
    success = aging_service.mark_document_for_review(document_id, reason, reviewer_id)
    
    if success:
        return {"status": "success", "message": "Документ помечен для пересмотра"}
    else:
        raise HTTPException(status_code=404, detail="Документ не найден")

@app.post("/api/knowledge/{document_id}/set-expiry")
async def set_document_expiry(document_id: int, expiry_date: str, reason: str = None, db: Session = Depends(database.get_db)):
    """Установить дату истечения документа"""
    from knowledge_aging_service import KnowledgeAgingService
    from datetime import datetime
    
    try:
        expiry_datetime = datetime.fromisoformat(expiry_date)
    except ValueError:
        raise HTTPException(status_code=400, detail="Неверный формат даты")
    
    aging_service = KnowledgeAgingService(db)
    success = aging_service.set_document_expiry(document_id, expiry_datetime, reason)
    
    if success:
        return {"status": "success", "message": "Дата истечения установлена"}
    else:
        raise HTTPException(status_code=404, detail="Документ не найден")

@app.post("/api/knowledge/{document_id}/deprecate")
async def deprecate_document_with_reason(document_id: int, reason: str, replacement_doc_id: int = None, db: Session = Depends(database.get_db)):
    """Пометить документ как устаревший с указанием причины"""
    from knowledge_aging_service import KnowledgeAgingService
    
    aging_service = KnowledgeAgingService(db)
    success = aging_service.deprecate_document(document_id, reason, replacement_doc_id)
    
    if success:
        return {"status": "success", "message": "Документ помечен как устаревший"}
    else:
        raise HTTPException(status_code=404, detail="Документ не найден")

@app.get("/api/knowledge/needs-review")
async def get_documents_needing_review(db: Session = Depends(database.get_db)):
    """Получить документы, требующие пересмотра"""
    from knowledge_aging_service import KnowledgeAgingService
    
    aging_service = KnowledgeAgingService(db)
    documents = aging_service.get_documents_needing_review()
    
    return documents

@app.get("/api/knowledge/expiring")
async def get_expiring_documents(days_ahead: int = 30, db: Session = Depends(database.get_db)):
    """Получить документы с истекающим сроком действия"""
    from knowledge_aging_service import KnowledgeAgingService
    
    aging_service = KnowledgeAgingService(db)
    documents = aging_service.get_expiring_documents(days_ahead)
    
    return documents

@app.get("/api/knowledge/deprecated")
async def get_deprecated_documents(db: Session = Depends(database.get_db)):
    """Получить устаревшие документы"""
    from knowledge_aging_service import KnowledgeAgingService
    
    aging_service = KnowledgeAgingService(db)
    documents = aging_service.get_deprecated_documents()
    
    return documents

@app.get("/api/knowledge/{document_id}/usage-analysis")
async def analyze_document_usage(document_id: int, days: int = 90, db: Session = Depends(database.get_db)):
    """Анализировать использование документа"""
    from knowledge_aging_service import KnowledgeAgingService
    
    aging_service = KnowledgeAgingService(db)
    analysis = aging_service.analyze_document_usage(document_id, days)
    
    if not analysis:
        raise HTTPException(status_code=404, detail="Документ не найден")
    
    return analysis

@app.get("/api/knowledge/health-report")
async def get_knowledge_health_report(db: Session = Depends(database.get_db)):
    """Получить отчет о состоянии базы знаний"""
    from knowledge_aging_service import KnowledgeAgingService
    
    aging_service = KnowledgeAgingService(db)
    report = aging_service.get_knowledge_health_report()
    
    return report

@app.post("/api/knowledge/cleanup-expired")
async def cleanup_expired_documents(db: Session = Depends(database.get_db)):
    """Очистить истекшие документы"""
    from knowledge_aging_service import KnowledgeAgingService
    
    aging_service = KnowledgeAgingService(db)
    cleaned_count = aging_service.cleanup_expired_documents()
    
    return {"status": "success", "cleaned_count": cleaned_count}

# Эндпоинты для уведомлений
@app.post("/api/notifications")
async def create_notification(notification_data: dict, db: Session = Depends(database.get_db)):
    """Создать новое уведомление"""
    from notification_service import NotificationService
    
    notification_service = NotificationService(db)
    notification = notification_service.create_notification(notification_data)
    
    return {"status": "success", "notification_id": notification.id}

@app.post("/api/notifications/feedback-reminder")
async def schedule_feedback_reminder(ticket_id: int, user_id: str, hours: int = 24, db: Session = Depends(database.get_db)):
    """Запланировать напоминание о фидбэке"""
    from notification_service import NotificationService
    
    notification_service = NotificationService(db)
    notification = notification_service.schedule_feedback_reminder(ticket_id, user_id, hours)
    
    return {"status": "success", "notification_id": notification.id}

@app.post("/api/notifications/escalation-reminder")
async def schedule_escalation_reminder(ticket_id: int, agent_id: int, hours: int = 2, db: Session = Depends(database.get_db)):
    """Запланировать напоминание об эскалации"""
    from notification_service import NotificationService
    
    notification_service = NotificationService(db)
    notification = notification_service.schedule_escalation_reminder(ticket_id, agent_id, hours)
    
    return {"status": "success", "notification_id": notification.id}

@app.get("/api/notifications/user/{user_id}")
async def get_user_notifications(user_id: str, limit: int = 10, db: Session = Depends(database.get_db)):
    """Получить уведомления пользователя"""
    from notification_service import NotificationService
    
    notification_service = NotificationService(db)
    notifications = notification_service.get_user_notifications(user_id, limit)
    
    return notifications

@app.get("/api/notifications/agent/{agent_id}")
async def get_agent_notifications(agent_id: int, limit: int = 10, db: Session = Depends(database.get_db)):
    """Получить уведомления оператора"""
    from notification_service import NotificationService
    
    notification_service = NotificationService(db)
    notifications = notification_service.get_agent_notifications(agent_id, limit)
    
    return notifications

@app.post("/api/notifications/{notification_id}/read")
async def mark_notification_read(notification_id: int, db: Session = Depends(database.get_db)):
    """Пометить уведомление как прочитанное"""
    from notification_service import NotificationService
    
    notification_service = NotificationService(db)
    success = notification_service.mark_notification_read(notification_id)
    
    if success:
        return {"status": "success", "message": "Уведомление помечено как прочитанное"}
    else:
        raise HTTPException(status_code=404, detail="Уведомление не найдено")

@app.post("/api/notifications/process")
async def process_scheduled_notifications(db: Session = Depends(database.get_db)):
    """Обработать все запланированные уведомления"""
    from notification_service import NotificationService
    
    notification_service = NotificationService(db)
    sent_count = notification_service.process_scheduled_notifications()
    
    return {"status": "success", "sent_count": sent_count}

@app.post("/api/notifications/process-timeouts")
async def process_timeout_tickets(db: Session = Depends(database.get_db)):
    """Обработать заявки с истекшим временем ожидания"""
    from notification_service import NotificationService
    
    notification_service = NotificationService(db)
    closed_count = notification_service.process_timeout_tickets()
    
    return {"status": "success", "closed_count": closed_count}

@app.get("/api/notifications/statistics")
async def get_notification_statistics(days: int = 30, db: Session = Depends(database.get_db)):
    """Получить статистику уведомлений"""
    from notification_service import NotificationService
    
    notification_service = NotificationService(db)
    stats = notification_service.get_notification_statistics(days)
    
    return stats

# Эндпоинты для трассировки
@app.get("/api/tracing/ticket/{ticket_id}")
async def get_ticket_trace(ticket_id: int, db: Session = Depends(database.get_db)):
    """Получить полную трассировку заявки"""
    from tracing_service import TracingService
    
    tracing_service = TracingService(db)
    trace = tracing_service.get_ticket_trace(ticket_id)
    
    return trace

@app.get("/api/tracing/service-performance")
async def get_service_performance_stats(days: int = 30, db: Session = Depends(database.get_db)):
    """Получить статистику производительности сервисов"""
    from tracing_service import TracingService
    
    tracing_service = TracingService(db)
    stats = tracing_service.get_service_performance_stats(days)
    
    return stats

@app.get("/api/tracing/error-analysis")
async def get_error_analysis(days: int = 30, db: Session = Depends(database.get_db)):
    """Анализ ошибок в системе"""
    from tracing_service import TracingService
    
    tracing_service = TracingService(db)
    analysis = tracing_service.get_error_analysis(days)
    
    return analysis

@app.get("/api/tracing/agent/{agent_id}/activity")
async def get_agent_activity_trace(agent_id: int, days: int = 7, db: Session = Depends(database.get_db)):
    """Получить трассировку активности оператора"""
    from tracing_service import TracingService
    
    tracing_service = TracingService(db)
    trace = tracing_service.get_agent_activity_trace(agent_id, days)
    
    return trace

# Эндпоинты для аналитики и отчетности
@app.get("/api/analytics/tickets")
async def get_ticket_analytics(days: int = 30, db: Session = Depends(database.get_db)):
    """Получить аналитику по заявкам"""
    from analytics_service import AnalyticsService
    
    analytics_service = AnalyticsService(db)
    analytics = analytics_service.get_ticket_analytics(days)
    
    return analytics

@app.get("/api/analytics/agents")
async def get_agent_analytics(days: int = 30, db: Session = Depends(database.get_db)):
    """Получить аналитику производительности операторов"""
    from analytics_service import AnalyticsService
    
    analytics_service = AnalyticsService(db)
    analytics = analytics_service.get_agent_performance_analytics(days)
    
    return analytics

@app.get("/api/analytics/ml-insights")
async def get_ml_insights_report(days: int = 30, db: Session = Depends(database.get_db)):
    """Получить отчет с рекомендациями для ML"""
    from analytics_service import AnalyticsService
    
    analytics_service = AnalyticsService(db)
    report = analytics_service.generate_ml_insights_report(days)
    
    return report

# Эндпоинты для базы знаний (RAG)
@app.post("/api/knowledge/documents")
async def add_document(document_data: dict, db: Session = Depends(database.get_db)):
    """Добавить документ в базу знаний"""
    from rag_service import RAGService
    
    rag_service = RAGService(db)
    document = rag_service.add_document(
        title=document_data["title"],
        content=document_data["content"],
        source=document_data.get("source"),
        document_type=document_data.get("document_type", "markdown"),
        access_level=document_data.get("access_level", "standard"),
        departments=document_data.get("departments", []),
        tags=document_data.get("tags", [])
    )
    
    return {"status": "success", "document_id": document.id}

@app.get("/api/knowledge/search")
async def search_knowledge(query: str, user_id: str, limit: int = 5, db: Session = Depends(database.get_db)):
    """Поиск в базе знаний"""
    from rag_service import RAGService
    from user_service import UserService
    
    # Получаем контекст пользователя
    user_service = UserService(db)
    user_context = user_service.get_user_context(user_id)
    
    rag_service = RAGService(db)
    results = rag_service.search_documents(query, user_context, limit=limit)
    
    return results

@app.get("/api/knowledge/documents/{document_id}")
async def get_document(document_id: int, db: Session = Depends(database.get_db)):
    """Получить документ по ID"""
    from rag_service import RAGService
    
    rag_service = RAGService(db)
    document = rag_service.get_document_by_id(document_id)
    
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    return document

@app.put("/api/knowledge/documents/{document_id}")
async def update_document(document_id: int, update_data: dict, db: Session = Depends(database.get_db)):
    """Обновить документ"""
    from rag_service import RAGService
    
    rag_service = RAGService(db)
    success = rag_service.update_document(document_id, **update_data)
    
    if success:
        return {"status": "success", "message": "Документ обновлен"}
    else:
        raise HTTPException(status_code=400, detail="Не удалось обновить документ")

@app.post("/api/knowledge/documents/{document_id}/deprecate")
async def deprecate_document(document_id: int, reason: str = None, db: Session = Depends(database.get_db)):
    """Пометить документ как устаревший"""
    from rag_service import RAGService
    
    rag_service = RAGService(db)
    success = rag_service.mark_document_deprecated(document_id, reason)
    
    if success:
        return {"status": "success", "message": "Документ помечен как устаревший"}
    else:
        raise HTTPException(status_code=400, detail="Не удалось обновить документ")

@app.get("/api/knowledge/statistics")
async def get_knowledge_statistics(db: Session = Depends(database.get_db)):
    """Получить статистику базы знаний"""
    from rag_service import RAGService
    
    rag_service = RAGService(db)
    stats = rag_service.get_knowledge_statistics()
    
    return stats

@app.post("/api/knowledge/sample-data")
async def create_sample_documents(db: Session = Depends(database.get_db)):
    """Создать примеры документов для демонстрации"""
    from rag_service import RAGService
    
    rag_service = RAGService(db)
    created_docs = rag_service.create_sample_documents()
    
    return {"status": "success", "created_count": len(created_docs)}

# === RAG V2 ENDPOINTS (LanceDB + sentence-transformers) ===

@app.post("/api/rag/index")
async def index_rag_documents(force_reindex: bool = False):
    """Индексация документов и кейсов в векторную БД"""
    from rag_service_v2 import rag_service_v2
    
    try:
        result = rag_service_v2.index_documents(force_reindex=force_reindex)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка индексации: {str(e)}")

@app.get("/api/rag/search")
async def rag_search(query: str, top_k: int = 3):
    """Поиск в векторной БД"""
    from rag_service_v2 import rag_service_v2
    
    try:
        results = rag_service_v2.search_similar(query, top_k=top_k)
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка поиска: {str(e)}")

@app.get("/api/rag/answer")
async def rag_answer(query: str, user_id: str = "test_user_1"):
    """Получить ответ с использованием RAG"""
    from rag_service_v2 import rag_service_v2
    from user_service import UserService
    import asyncio
    from concurrent.futures import ThreadPoolExecutor
    
    db = database.SessionLocal()
    try:
        # Получаем контекст пользователя
        user_service = UserService(db)
        user_context = user_service.get_user_context(user_id)
        
        # Получаем ответ через RAG (синхронная функция в async контексте)
        loop = asyncio.get_event_loop()
        with ThreadPoolExecutor() as executor:
            result = await loop.run_in_executor(
                executor,
                rag_service_v2.get_answer_with_rag,
                query,
                user_context
            )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка генерации ответа: {str(e)}")
    finally:
        db.close()

@app.get("/api/rag/stats")
async def rag_stats():
    """Статистика RAG индекса"""
    from rag_service_v2 import rag_service_v2
    
    try:
        stats = rag_service_v2.get_index_stats()
        return stats
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка получения статистики: {str(e)}")

# эндпоинт для фидбека
@app.post("/api/v1/feedback", response_model=schemas.UserFeedbackResponse)
async def create_feedback(feedback: schemas.UserFeedbackCreate, db: Session = Depends(database.get_db)):
    """Создать отзыв пользователя"""
    from feedback_service import FeedbackService
    
    # Проверяем существование заявки
    ticket = db.query(models.Ticket).filter(models.Ticket.id == feedback.ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    
    # Проверяем допустимость рейтинга
    if feedback.rating not in [0, 1]:
        raise HTTPException(status_code=400, detail="Rating must be 0 or 1")
    
    # Создаем отзыв через сервис
    feedback_service = FeedbackService(db)
    feedback_data = {
        "ticket_id": feedback.ticket_id,
        "rating": feedback.rating,
        "comment": feedback.comment,
        "feedback_type": "helpfulness"
    }
    
    db_feedback = feedback_service.create_feedback(feedback_data)
    return db_feedback

@app.post("/api/v1/feedback/detailed")
async def create_detailed_feedback(feedback_data: dict, db: Session = Depends(database.get_db)):
    """Создать детальный отзыв пользователя"""
    from feedback_service import FeedbackService
    
    # Проверяем существование заявки
    ticket = db.query(models.Ticket).filter(models.Ticket.id == feedback_data["ticket_id"]).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    
    # Создаем детальный отзыв
    feedback_service = FeedbackService(db)
    db_feedback = feedback_service.create_feedback(feedback_data)
    
    return {"status": "success", "feedback_id": db_feedback.id}

@app.get("/api/v1/feedback/statistics")
async def get_feedback_statistics(days: int = 30, db: Session = Depends(database.get_db)):
    """Получить статистику фидбэка"""
    from feedback_service import FeedbackService
    
    feedback_service = FeedbackService(db)
    stats = feedback_service.get_feedback_statistics(days)
    
    return stats

@app.get("/api/v1/feedback/ticket/{ticket_id}")
async def get_ticket_feedback(ticket_id: int, db: Session = Depends(database.get_db)):
    """Получить отзывы по заявке"""
    from feedback_service import FeedbackService
    
    feedback_service = FeedbackService(db)
    feedbacks = feedback_service.get_ticket_feedback(ticket_id)
    
    return feedbacks

@app.get("/api/v1/feedback/agent/{agent_id}")
async def get_agent_feedback_stats(agent_id: int, days: int = 30, db: Session = Depends(database.get_db)):
    """Получить статистику фидбэка по оператору"""
    from feedback_service import FeedbackService
    
    feedback_service = FeedbackService(db)
    stats = feedback_service.get_agent_feedback_stats(agent_id, days)
    
    return stats

@app.get("/api/v1/feedback/problematic-content")
async def get_problematic_content(days: int = 30, db: Session = Depends(database.get_db)):
    """Получить контент с низким рейтингом для улучшения"""
    from feedback_service import FeedbackService
    
    feedback_service = FeedbackService(db)
    problematic = feedback_service.get_problematic_content(days)
    
    return problematic


# Эндпоинты для правил маршрутизации
@app.get("/routing-rules/")
async def get_routing_rules(db: Session = Depends(database.get_db)):
    """Получить все правила маршрутизации"""
    rules = db.query(models.RoutingRules).filter(models.RoutingRules.is_active == True).all()
    return rules

# Эндпоинт для наблюдения за работой системы
@app.get("/admin/dashboard")
async def admin_dashboard(db: Session = Depends(database.get_db)):
    """Дашборд для наблюдения за работой системы"""
    # Статистика по заявкам
    total_tickets = db.query(models.Ticket).count()
    tickets_by_status = db.query(
        models.Ticket.status, 
        func.count(models.Ticket.id)
    ).group_by(models.Ticket.status).all()
    
    tickets_by_category = db.query(
        models.Ticket.category,
        func.count(models.Ticket.id)  
    ).group_by(models.Ticket.category).all()
    
    # Последние действия
    recent_actions = db.query(models.TicketHistory).order_by(
        models.TicketHistory.timestamp.desc()
    ).limit(20).all()
    
    return {
        "statistics": {
            "total_tickets": total_tickets,
            "by_status": dict(tickets_by_status),
            "by_category": dict(tickets_by_category)
        },
        "recent_actions": recent_actions
    }

# Отладочный эндпоинт для проверки роутинга
@app.get("/debug/routes")
async def debug_routes():
    routes = []
    for route in app.routes:
        route_info = {
            "path": getattr(route, "path", None),
            "methods": getattr(route, "methods", None),
            "name": getattr(route, "name", None)
        }
        routes.append(route_info)
    return routes

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
