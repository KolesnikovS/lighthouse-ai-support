import streamlit as st
import requests
import pandas as pd
from datetime import datetime
import time
from PIL import Image
import os
import json

# Конфигурация
BACKEND_URL = "http://backend:8000"  # В Docker сети
# Для локальной разработки: "http://localhost:8000"

st.set_page_config(
    page_title="Поддержка Лайтхаус",
    page_icon="🏮",
    layout="wide"
)

# Цветовая схема на основе логотипа
COLORS = {
    'primary': '#D84545',      # Красный маяк
    'secondary': '#E8E4DB',    # Бежевый луч
    'dark': '#1A1A1A',         # Тёмный фон
    'light_bg': '#F5F3EF',     # Светлый фон
    'accent': '#C13838',       # Тёмно-красный акцент
    'text_light': '#2D2D2D',   # Текст для светлой темы
    'text_dark': '#E8E4DB',    # Текст для тёмной темы
}

# Применение кастомного CSS
st.markdown(f"""
<style>
    /* Общие стили - Светлая тема */
    .stApp {{
        background-color: {COLORS['light_bg']};
        color: {COLORS['text_light']};
    }}
    
    /* Тёмная тема */
    @media (prefers-color-scheme: dark) {{
        .stApp {{
            background-color: {COLORS['dark']} !important;
            color: {COLORS['text_dark']} !important;
        }}
        
        /* Текст в тёмной теме */
        .stMarkdown, p, span, div {{
            color: {COLORS['text_dark']} !important;
        }}
    }}
    
    /* Кнопки */
    .stButton > button {{
        background-color: {COLORS['primary']};
        color: white;
        border: none;
        border-radius: 8px;
        padding: 0.5rem 1rem;
        font-weight: 500;
        transition: all 0.3s ease;
    }}
    
    .stButton > button:hover {{
        background-color: {COLORS['accent']};
        box-shadow: 0 4px 12px rgba(216, 69, 69, 0.3);
    }}
    
    /* Заголовки */
    h1, h2, h3 {{
        color: {COLORS['primary']};
    }}
    
    @media (prefers-color-scheme: dark) {{
        h1, h2, h3 {{
            color: {COLORS['secondary']};
        }}
    }}
    
    /* Боковая панель */
    [data-testid="stSidebar"] {{
        background-color: {COLORS['secondary']};
    }}
    
    @media (prefers-color-scheme: dark) {{
        [data-testid="stSidebar"] {{
            background-color: #2D2D2D;
        }}
    }}
    
    /* Карточки и контейнеры */
    .stAlert {{
        border-radius: 8px;
    }}
    
    /* Инпуты */
    .stTextInput > div > div > input,
    .stTextArea > div > div > textarea {{
        border-color: {COLORS['secondary']};
        border-radius: 8px;
    }}
    
    .stTextInput > div > div > input:focus,
    .stTextArea > div > div > textarea:focus {{
        border-color: {COLORS['primary']};
        box-shadow: 0 0 0 0.2rem rgba(216, 69, 69, 0.25);
    }}
    
    /* Selectbox */
    .stSelectbox > div > div {{
        border-color: {COLORS['secondary']};
        border-radius: 8px;
    }}
    
    /* Метрики */
    [data-testid="stMetricValue"] {{
        color: {COLORS['primary']};
    }}
    
    /* Таблицы */
    .dataframe {{
        border-radius: 8px;
        overflow: hidden;
    }}
    
    /* Логотип в шапке */
    .logo-header {{
        display: flex;
        align-items: center;
        gap: 1rem;
        margin-bottom: 1rem;
    }}
    
    .logo-header img {{
        filter: drop-shadow(0 4px 8px rgba(0, 0, 0, 0.1));
    }}
    
    /* Вкладки */
    .stTabs [data-baseweb="tab-list"] {{
        gap: 8px;
    }}
    
    .stTabs [data-baseweb="tab"] {{
        background-color: {COLORS['secondary']};
        border-radius: 8px 8px 0 0;
        padding: 0.5rem 1rem;
        border: none;
    }}
    
    .stTabs [aria-selected="true"] {{
        background-color: {COLORS['primary']};
        color: white !important;
    }}
    
    @media (prefers-color-scheme: dark) {{
        .stTabs [data-baseweb="tab"] {{
            background-color: #2D2D2D;
        }}
        
        .stTabs [aria-selected="true"] {{
            background-color: {COLORS['primary']};
        }}
    }}
    
    /* Информационные блоки */
    .stInfo {{
        background-color: rgba(216, 69, 69, 0.1);
        border-left: 4px solid {COLORS['primary']};
    }}
    
    .stSuccess {{
        background-color: rgba(76, 175, 80, 0.1);
        border-left: 4px solid #4CAF50;
    }}
    
    .stWarning {{
        background-color: rgba(255, 152, 0, 0.1);
        border-left: 4px solid #FF9800;
    }}
    
    .stError {{
        background-color: rgba(244, 67, 54, 0.1);
        border-left: 4px solid #F44336;
    }}
</style>
""", unsafe_allow_html=True)

def init_session_state():
    if 'user_id' not in st.session_state:
        st.session_state.user_id = "test_user_1"
    if 'messages' not in st.session_state:
        st.session_state.messages = []
    if 'current_ticket_id' not in st.session_state:
        st.session_state.current_ticket_id = None
    if 'feedback_sent' not in st.session_state:
        st.session_state.feedback_sent = {}
    if 'pending_question' not in st.session_state:
        st.session_state.pending_question = None

def create_ticket(problem_text):
    """Создать новую заявку"""
    payload = {
        "user_id": st.session_state.user_id,
        "text": problem_text,
        "title": problem_text[:50] + "..." if len(problem_text) > 50 else problem_text
    }
    
    try:
        response = requests.post(f"{BACKEND_URL}/tickets/", json=payload)
        if response.status_code == 200:
            return response.json()
        else:
            st.error(f"Ошибка при создании заявки: {response.text}")
            return None
    except Exception as e:
        st.error(f"Ошибка соединения с сервером: {e}")
        return None

def get_ticket_details(ticket_id):
    """Получить детали заявки"""
    try:
        response = requests.get(f"{BACKEND_URL}/tickets/{ticket_id}")
        if response.status_code == 200:
            return response.json()
        return None
    except:
        return None

def get_all_tickets():
    """Получить все заявки"""
    try:
        response = requests.get(f"{BACKEND_URL}/tickets/")
        if response.status_code == 200:
            return response.json()
        return []
    except:
        return []

def send_feedback(ticket_id, rating, comment=""):
    """Отправить обратную связь"""
    payload = {
        "ticket_id": ticket_id,
        "rating": rating,
        "comment": comment
    }
    try:
        response = requests.post(f"{BACKEND_URL}/api/v1/feedback", json=payload)
        return response.status_code == 200
    except:
        return False

def update_chat_display(ticket_id):
    """Обновить отображение чата"""
    # Показываем pending вопрос если он есть
    if hasattr(st.session_state, 'pending_question') and st.session_state.pending_question:
        with st.chat_message("user"):
            st.write(st.session_state.pending_question)
            st.caption("⏳ Обрабатывается...")
    
    ticket_details = get_ticket_details(ticket_id)
    
    if not ticket_details:
        st.warning("Не удалось загрузить историю сообщений")
        return
    
    # Отображаем сообщения
    for message in ticket_details.get('messages', []):
        is_user = message['sender'] == 'user'
        is_system = message['sender'] == 'system'
        
        with st.chat_message("user" if is_user else "assistant"):
            message_text = message['text']
            
            # Для системных RAG ответов показываем источники красиво
            if is_system and '📚 **Источники:**' in message_text:
                # Разделяем ответ и источники
                parts = message_text.split('📚 **Источники:**')
                answer_text = parts[0].strip()
                sources_text = parts[1].strip() if len(parts) > 1 else ""
                
                # Показываем ответ
                st.markdown(answer_text)
                
                # Показываем источники в раскрывающемся блоке
                if sources_text:
                    with st.expander("📚 Показать источники и фрагменты документов", expanded=False):
                        st.markdown(sources_text)
            else:
                # Обычное отображение
                st.markdown(message_text)
            
            # Кнопки обратной связи для ответов агента
            if message['sender'] == 'agent':
                message_id = message.get('id', 'unknown')
                feedback_key = f"{ticket_id}_{message_id}"
                
                # Проверяем, не был ли уже отправлен отзыв для этого сообщения
                if feedback_key not in st.session_state.feedback_sent:
                    col1, col2 = st.columns(2)
                    with col1:
                        if st.button("👍 Помогло", key=f"helpful_{feedback_key}"):
                            if send_feedback(ticket_id, 1, "Помогло"):
                                st.session_state.feedback_sent[feedback_key] = True
                                st.success("Спасибо за отзыв!")
                                time.sleep(1)
                                st.rerun()
                    with col2:
                        if st.button("👎 Не помогло", key=f"not_helpful_{feedback_key}"):
                            if send_feedback(ticket_id, 0, "Не помогло"):
                                st.session_state.feedback_sent[feedback_key] = True
                                st.success("Спасибо за отзыв!")
                                time.sleep(1)
                                st.rerun()
                else:
                    st.caption("✓ Отзыв отправлен")

def main():
    init_session_state()
    
    # Отображение логотипа и заголовка
    col1, col2 = st.columns([1, 5])
    with col1:
        try:
            logo = Image.open("loghthouse logo.png")
            st.image(logo, width=100)
        except:
            st.markdown("🏮")
    with col2:
        st.markdown(f"""
        <div style="padding-top: 1rem;">
            <h1 style="margin: 0; color: {COLORS['primary']};">Поддержка Лайтхаус</h1>
            <p style="color: {COLORS['text_light']}; margin: 0;">Интеллектуальная система технической поддержки</p>
        </div>
        """, unsafe_allow_html=True)
    
    st.markdown("---")
    
    # Боковая панель для переключения между режимами
    with st.sidebar:
        st.markdown(f"<h2 style='color: {COLORS['primary']};'>🧭 Навигация</h2>", unsafe_allow_html=True)
        app_mode = st.radio(
            "Режим просмотра:",
            ["👤 Пользователь", "👀 Наблюдаемость"]
        )
        
        st.markdown("---")
        st.subheader("Текущий пользователь")
        st.info(f"ID: {st.session_state.user_id}")
        
        if st.button("🔄 Обновить данные"):
            st.rerun()

    if app_mode == "👤 Пользователь":
        render_user_interface()
    else:
        render_observability_interface()

def render_user_interface():
    """Интерфейс пользователя"""
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.markdown(f"<h3 style='color: {COLORS['primary']};'>💬 Новое обращение</h3>", unsafe_allow_html=True)
        
        # Выбор пользователя для демо
        st.caption("Выберите пользователя для демонстрации:")
        user_options = {
            "test_user_1": "Иван Иванов (Бухгалтерия, стандартный доступ)",
            "test_user_2": "Мария Сидорова (Финансы, VIP, расширенный доступ)", 
            "test_user_3": "Петр Петров (Партнеры, внешний пользователь)",
            "admin_user": "Администратор Системы (IT, полный доступ)"
        }
        
        selected_user = st.selectbox(
            "Пользователь:",
            options=list(user_options.keys()),
            format_func=lambda x: user_options[x],
            index=0
        )
        
        if selected_user != st.session_state.user_id:
            st.session_state.user_id = selected_user
            st.session_state.current_ticket_id = None
            st.session_state.messages = []
            st.session_state.feedback_sent = {}
            st.rerun()
        
        # Форма создания заявки
        with st.form("ticket_form", clear_on_submit=True):
            problem_text = st.text_area(
                "Опишите вашу проблему:",
                placeholder="Например: Не могу войти в систему, забыл пароль...",
                height=150,
                key="problem_text_input"
            )
            
            submitted = st.form_submit_button("📨 Отправить в поддержку")
            
            if submitted and problem_text:
                # Сохраняем текст вопроса в session_state ДО отправки
                st.session_state.pending_question = problem_text
                
                with st.spinner("Обрабатываем ваш запрос..."):
                    ticket = create_ticket(problem_text)
                    
                    if ticket:
                        st.session_state.current_ticket_id = ticket['id']
                        st.session_state.pending_question = None  # Очищаем после успешной отправки
                        st.success("✅ Заявка создана! Обработка запущена.")
                    else:
                        st.error("❌ Ошибка при создании заявки")

    with col2:
        st.subheader("📊 Статус")
        if st.session_state.current_ticket_id:
            ticket_details = get_ticket_details(st.session_state.current_ticket_id)
            if ticket_details:
                st.info(f"**Текущая заявка:** #{ticket_details['id']}")
                st.metric("Статус", ticket_details['status'])
                st.metric("Категория", ticket_details.get('category', 'Обработка...'))
                st.metric("Приоритет", ticket_details.get('priority', 'Обработка...'))
                
                # Показываем назначенного оператора если есть
                if ticket_details.get('assigned_agent_id'):
                    st.metric("Оператор", f"ID: {ticket_details['assigned_agent_id']}")
            else:
                st.warning("Загружаем данные заявки...")
        else:
            st.info("Создайте новую заявку для начала работы")
        
        # Информация о текущем пользователе
        st.subheader("👤 Текущий пользователь")
        user_info = user_options.get(st.session_state.user_id, "Неизвестно")
        st.info(user_info)

    # Отображение чата текущей заявки (ВНЕ формы!)
    if st.session_state.current_ticket_id:
        st.markdown("---")
        st.subheader("💭 История диалога")
        update_chat_display(st.session_state.current_ticket_id)

def render_observability_interface():
    """Интерфейс наблюдаемости для жюри"""
    st.markdown(f"<h3 style='color: {COLORS['primary']};'>👀 Панель наблюдаемости</h3>", unsafe_allow_html=True)
    
    # Вкладки для разных разделов
    tab1, tab2, tab3, tab4, tab5 = st.tabs(["📋 Заявки", "👥 Операторы", "📊 Аналитика", "📚 База знаний", "🔍 RAG Поиск"])
    
    with tab1:
        render_tickets_tab()
    
    with tab2:
        render_agents_tab()
    
    with tab3:
        render_analytics_tab()
    
    with tab4:
        render_knowledge_tab()
    
    with tab5:
        render_rag_search_tab()

def render_tickets_tab():
    """Вкладка с заявками"""
    # Загружаем все заявки
    with st.spinner("Загружаем данные..."):
        tickets = get_all_tickets()
    
    if not tickets:
        st.info("Нет заявок для отображения")
        return
    
    # Таблица заявок
    st.subheader("📋 Все заявки")
    df = pd.DataFrame([{
        'ID': t['id'],
        'Пользователь': t['user_id'],
        'Статус': t['status'],
        'Категория': t.get('category', 'N/A'),
        'Приоритет': t.get('priority', 'N/A'),
        'Оператор': t.get('assigned_agent_id', 'Не назначен'),
        'Создана': t['created_at'],
        'Обновлена': t['updated_at']
    } for t in tickets])
    
    st.dataframe(df, use_container_width=True)
    
    # Детали выбранной заявки
    st.subheader("🔍 Детали заявки")
    selected_ticket_id = st.selectbox(
        "Выберите заявку для просмотра деталей:",
        [t['id'] for t in tickets],
        format_func=lambda x: f"Заявка #{x}"
    )
    
    if selected_ticket_id:
        ticket_details = get_ticket_details(selected_ticket_id)
        
        if ticket_details:
            col1, col2 = st.columns(2)
            
            with col1:
                st.write("**Сообщения:**")
                for msg in ticket_details.get('messages', []):
                    with st.container():
                        st.write(f"**{msg['sender']}** ({msg['timestamp']}):")
                        st.write(msg['text'])
                        st.markdown("---")
            
            with col2:
                st.write("**История действий агента:**")
                if ticket_details.get('history'):
                    for history in ticket_details['history']:
                        with st.expander(f"{history['timestamp']} - {history['action']}"):
                            st.write(f"**Детали:** {history.get('details', 'N/A')}")
                            st.write(f"**Сервис:** {history.get('service_called', 'N/A')}")
                else:
                    st.info("История действий недоступна")

def render_agents_tab():
    """Вкладка с операторами поддержки"""
    try:
        response = requests.get(f"{BACKEND_URL}/api/support/agents")
        if response.status_code == 200:
            agents = response.json()
            
            st.subheader("👥 Операторы поддержки")
            
            for agent in agents:
                with st.expander(f"{agent['name']} - {agent['support_group']}"):
                    col1, col2 = st.columns(2)
                    
                    with col1:
                        st.write(f"**Email:** {agent['email']}")
                        st.write(f"**Группа:** {agent['support_group']}")
                        st.write(f"**Статус:** {'🟢 Онлайн' if agent['is_online'] else '🔴 Офлайн'}")
                    
                    with col2:
                        st.write(f"**Текущие заявки:** {agent['current_tickets']}/{agent['max_tickets']}")
                        st.write(f"**Навыки:** {agent.get('skills', 'Не указаны')}")
                        st.write(f"**Последняя активность:** {agent.get('last_activity', 'N/A')}")
            
            # Статистика операторов
            st.subheader("📊 Статистика операторов")
            try:
                stats_response = requests.get(f"{BACKEND_URL}/api/support/statistics")
                if stats_response.status_code == 200:
                    stats = stats_response.json()
                    
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.metric("Всего операторов", stats.get('total_agents', 0))
                    with col2:
                        st.metric("Онлайн", stats.get('online_agents', 0))
                    with col3:
                        st.metric("Групп поддержки", len(stats.get('by_group', {})))
                    
                    # Нагрузка по операторам
                    if 'workload' in stats:
                        st.subheader("⚖️ Нагрузка операторов")
                        workload_df = pd.DataFrame([
                            {
                                'Оператор': name,
                                'Текущие заявки': data['current_tickets'],
                                'Максимум': data['max_tickets'],
                                'Загрузка %': round(data['utilization'] * 100, 1)
                            }
                            for name, data in stats['workload'].items()
                        ])
                        st.dataframe(workload_df, use_container_width=True)        
                else:
                    st.error("Ошибка загрузки статистики операторов")
            except Exception as stats_error:
                st.error(f"Ошибка загрузки статистики: {stats_error}")
        else:
            st.error("Ошибка загрузки операторов")
    except Exception as e:
        st.error(f"Ошибка: {e}")

def render_analytics_tab():
    """Вкладка с аналитикой"""
    st.subheader("📊 Аналитика и отчеты")
    
    # Статистика фидбэка
    try:
        feedback_stats = requests.get(f"{BACKEND_URL}/api/v1/feedback/statistics").json()
        
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Всего отзывов", feedback_stats.get('total_feedback', 0))
        with col2:
            st.metric("Положительных", feedback_stats.get('positive_feedback', 0))
        with col3:
            st.metric("Процент положительных", f"{feedback_stats.get('overall_positive_rate', 0) * 100:.1f}%")
        
        # Статистика по категориям
        if 'by_category' in feedback_stats:
            st.subheader("📈 Статистика по категориям")
            category_df = pd.DataFrame([
                {
                    'Категория': category,
                    'Всего заявок': data['total'],
                    'Положительных': data['positive'],
                    'Процент положительных': f"{data['positive_rate'] * 100:.1f}%"
                }
                for category, data in feedback_stats['by_category'].items()
            ])
            st.dataframe(category_df, use_container_width=True)
        
        # Проблемный контент
        st.subheader("⚠️ Контент для улучшения")
        try:
            problematic = requests.get(f"{BACKEND_URL}/api/v1/feedback/problematic-content").json()
            
            if problematic:
                for item in problematic[:3]:  # Показываем топ-3
                    with st.expander(f"Сообщение #{item['message_id']} (рейтинг: {item['avg_rating']})"):
                        st.write(f"**Содержание:** {item['content']}")
                        st.write(f"**Количество отзывов:** {item['feedback_count']}")
                        if item['comments']:
                            st.write("**Комментарии:**")
                            for comment in item['comments']:
                                st.write(f"- {comment}")
            else:
                st.info("Проблемный контент не найден")
        except:
            st.warning("Не удалось загрузить проблемный контент")
            
    except Exception as e:
        st.error(f"Ошибка загрузки аналитики: {e}")

def render_knowledge_tab():
    """Вкладка с базой знаний"""
    st.subheader("📚 База знаний")
    
    try:
        # Статистика базы знаний
        stats_response = requests.get(f"{BACKEND_URL}/api/knowledge/statistics")
        if stats_response.status_code == 200:
            stats = stats_response.json()
            
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("Всего документов", stats.get('total_documents', 0))
            with col2:
                st.metric("Активных", stats.get('active_documents', 0))
            with col3:
                st.metric("Устаревших", stats.get('deprecated_documents', 0))
            with col4:
                st.metric("Чанков", stats.get('total_chunks', 0))
            
            # Статистика по типам документов
            if 'by_document_type' in stats:
                st.subheader("📄 По типам документов")
                type_df = pd.DataFrame([
                    {'Тип': doc_type, 'Количество': count}
                    for doc_type, count in stats['by_document_type'].items()
                ])
                st.dataframe(type_df, use_container_width=True)
            
            # Статистика по уровням доступа
            if 'by_access_level' in stats:
                st.subheader("🔐 По уровням доступа")
                access_df = pd.DataFrame([
                    {'Уровень доступа': level, 'Количество': count}
                    for level, count in stats['by_access_level'].items()
                ])
                st.dataframe(access_df, use_container_width=True)
        
        # Кнопка для создания примеров документов
        if st.button("📝 Создать примеры документов"):
            with st.spinner("Создаем примеры..."):
                response = requests.post(f"{BACKEND_URL}/api/knowledge/sample-data")
                if response.status_code == 200:
                    result = response.json()
                    st.success(f"Создано {result['created_count']} документов")
                    st.rerun()
                else:
                    st.error("Ошибка создания документов")
                    
    except Exception as e:
        st.error(f"Ошибка загрузки базы знаний: {e}")

def render_rag_search_tab():
    """Вкладка с RAG поиском"""
    st.subheader("🔍 RAG Поиск в базе знаний")
    
    # Выбор пользователя для поиска
    user_options = {
        "test_user_1": "Иван Иванов (Бухгалтерия)",
        "test_user_2": "Мария Сидорова (Финансы, VIP)", 
        "test_user_3": "Петр Петров (Партнеры)",
        "admin_user": "Администратор Системы"
    }
    
    search_user = st.selectbox(
        "Пользователь для поиска:",
        options=list(user_options.keys()),
        format_func=lambda x: user_options[x]
    )
    
    # Поле поиска
    search_query = st.text_input("Поисковый запрос:", placeholder="Например: как сбросить пароль")
    
    if st.button("🔍 Поиск") and search_query:
        try:
            with st.spinner("Ищем в базе знаний..."):
                response = requests.get(
                    f"{BACKEND_URL}/api/knowledge/search",
                    params={"query": search_query, "user_id": search_user, "limit": 5}
                )
                
                if response.status_code == 200:
                    results = response.json()
                    
                    if results:
                        st.success(f"Найдено {len(results)} релевантных документов")
                        
                        for i, result in enumerate(results, 1):
                            with st.expander(f"Результат {i} (схожесть: {result['similarity']:.2f})"):
                                st.write(f"**Документ:** {result['document']['title']}")
                                st.write(f"**Источник:** {result['document']['source']}")
                                st.write(f"**Уровень доступа:** {result['document']['access_level']}")
                                st.write(f"**Фрагмент:** {result['chunk_text']}")
                                
                                if 'metadata' in result and result['metadata']:
                                    st.write(f"**Теги:** {', '.join(result['metadata'].get('tags', []))}")
                    else:
                        st.warning("Релевантные документы не найдены")
                else:
                    st.error("Ошибка поиска")
        except Exception as e:
            st.error(f"Ошибка: {e}")

if __name__ == "__main__":
    main()
