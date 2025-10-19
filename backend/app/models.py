# app/models.py
from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime
from database import Base

class User(Base):
    __tablename__ = "users"
    
    id = Column(String, primary_key=True, index=True)  # user_id из внешней системы
    name = Column(String, nullable=False)
    role = Column(String, nullable=False)  # 'internal', 'external', 'vip'
    department = Column(String, nullable=False)
    access_level = Column(String, default="standard")  # 'standard', 'elevated', 'admin'
    permissions = Column(Text)  # JSON список разрешений
    last_login = Column(DateTime)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=func.now())
    
    # Relationships
    tickets = relationship("Ticket", back_populates="user")

class Ticket(Base):
    __tablename__ = "tickets"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(String, ForeignKey('users.id'), nullable=False)
    assigned_agent_id = Column(Integer, ForeignKey('support_agents.id'), nullable=True)
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    status = Column(String, nullable=False, default='new')  # 'new', 'in_progress', 'awaiting_feedback', 'closed', 'escalated'
    category = Column(String)  # из ML-классификации
    priority = Column(String)  # 'low', 'medium', 'high'
    title = Column(String)  # заголовок обращения
    escalation_reason = Column(String)  # причина эскалации
    escalation_time = Column(DateTime)  # время эскалации
    auto_resolved = Column(Boolean, default=False)  # решено ли автоматически
    
    # Relationships
    user = relationship("User", back_populates="tickets")
    assigned_agent = relationship("SupportAgent", back_populates="assigned_tickets")
    messages = relationship("TicketMessage", back_populates="ticket", cascade="all, delete-orphan")
    history = relationship("TicketHistory", back_populates="ticket", cascade="all, delete-orphan")
    feedback = relationship("UserFeedback", back_populates="ticket", cascade="all, delete-orphan")

class TicketMessage(Base):
    __tablename__ = "ticket_messages"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    ticket_id = Column(Integer, ForeignKey('tickets.id'), nullable=False)
    timestamp = Column(DateTime, default=func.now(), nullable=False)
    sender = Column(String, nullable=False)  # 'user' or 'agent'
    text = Column(Text, nullable=False)
    is_auto_response = Column(Boolean, default=False)
    
    # Relationships
    ticket = relationship("Ticket", back_populates="messages")

class TicketHistory(Base):
    __tablename__ = "ticket_history"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    ticket_id = Column(Integer, ForeignKey('tickets.id'), nullable=False)
    timestamp = Column(DateTime, default=func.now(), nullable=False)
    action = Column(String, nullable=False)  # 'classification', 'escalation', 'auto_resolution', 'status_change', 'agent_assigned', 'ticket_closed'
    details = Column(Text)  # детали действия
    service_called = Column(String)  # какой сервис вызывался
    response_data = Column(Text)  # сырой ответ от сервиса
    user_id = Column(String)  # Кто выполнил действие
    agent_id = Column(Integer, ForeignKey('support_agents.id'), nullable=True)  # Оператор если применимо
    execution_time_ms = Column(Integer)  # Время выполнения в миллисекундах
    success = Column(Boolean, default=True)  # Успешность выполнения
    error_message = Column(Text)  # Сообщение об ошибке если есть
    extra_data = Column(Text)  # JSON дополнительная информация
    
    # Relationships
    ticket = relationship("Ticket", back_populates="history")
    agent = relationship("SupportAgent")

class RoutingRules(Base):
    __tablename__ = "routing_rules"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    category = Column(String, nullable=False)
    department = Column(String)
    support_group = Column(String, nullable=False)  # 'L1', 'L2-SAP', 'L2-Hardware'
    priority_threshold = Column(String, default="medium")  # Минимальный приоритет для эскалации
    auto_resolve = Column(Boolean, default=False)  # Можно ли решить автоматически
    escalation_timeout = Column(Integer, default=24)  # Часы до эскалации
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    # Индекс для быстрого поиска правил
    __table_args__ = (
        {'sqlite_autoincrement': True},
    )

class SupportAgent(Base):
    __tablename__ = "support_agents"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String, nullable=False)
    email = Column(String, nullable=False, unique=True)
    support_group = Column(String, nullable=False)  # 'L1', 'L2-SAP', 'L2-Hardware'
    is_online = Column(Boolean, default=False)
    current_tickets = Column(Integer, default=0)
    max_tickets = Column(Integer, default=5)
    skills = Column(Text)  # JSON список навыков
    created_at = Column(DateTime, default=func.now())
    last_activity = Column(DateTime, default=func.now())
    
    # Relationships
    assigned_tickets = relationship("Ticket", back_populates="assigned_agent")

class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    title = Column(String, nullable=False)
    content = Column(Text, nullable=False)
    source = Column(String)  # Путь к файлу или URL
    document_type = Column(String, default="markdown")  # 'markdown', 'pdf', 'html'
    access_level = Column(String, default="standard")  # 'standard', 'elevated', 'admin'
    departments = Column(Text)  # JSON список отделов
    tags = Column(Text)  # JSON список тегов
    is_deprecated = Column(Boolean, default=False)
    valid_until = Column(DateTime)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    last_accessed = Column(DateTime)
    
    # Relationships
    chunks = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan")

class DocumentChunk(Base):
    __tablename__ = "document_chunks"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    document_id = Column(Integer, ForeignKey('knowledge_documents.id'), nullable=False)
    chunk_text = Column(Text, nullable=False)
    chunk_index = Column(Integer, nullable=False)  # Порядок чанка в документе
    embedding_vector = Column(Text)  # JSON вектор эмбеддинга
    extra_data = Column(Text)  # JSON дополнительная информация
    created_at = Column(DateTime, default=func.now())
    
    # Relationships
    document = relationship("KnowledgeDocument", back_populates="chunks")

class Notification(Base):
    __tablename__ = "notifications"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    ticket_id = Column(Integer, ForeignKey('tickets.id'), nullable=True)
    user_id = Column(String, ForeignKey('users.id'), nullable=True)
    agent_id = Column(Integer, ForeignKey('support_agents.id'), nullable=True)
    notification_type = Column(String, nullable=False)  # 'reminder', 'escalation', 'feedback_request', 'timeout'
    title = Column(String, nullable=False)
    message = Column(Text, nullable=False)
    is_read = Column(Boolean, default=False)
    is_sent = Column(Boolean, default=False)
    scheduled_at = Column(DateTime, nullable=False)
    sent_at = Column(DateTime)
    created_at = Column(DateTime, default=func.now())
    
    # Relationships
    ticket = relationship("Ticket")
    user = relationship("User")
    agent = relationship("SupportAgent")

class UserFeedback(Base):
    __tablename__ = "user_feedback"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    ticket_id = Column(Integer, ForeignKey('tickets.id'), nullable=False)
    message_id = Column(Integer, ForeignKey('ticket_messages.id'), nullable=True)  # Конкретное сообщение
    rating = Column(Integer, nullable=False)  # 1 или 0
    comment = Column(Text)
    feedback_type = Column(String, default="helpfulness")  # 'helpfulness', 'accuracy', 'speed'
    user_satisfaction = Column(Integer)  # 1-5 шкала удовлетворенности
    would_recommend = Column(Boolean)  # Рекомендовал бы ли сервис
    created_at = Column(DateTime, default=func.now())
    
    # Relationships
    ticket = relationship("Ticket", back_populates="feedback")
    message = relationship("TicketMessage")
