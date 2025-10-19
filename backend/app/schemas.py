from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List, Dict, Any

# User Schemas
class UserBase(BaseModel):
    id: str
    name: str
    role: str
    department: str

class UserCreate(UserBase):
    pass

class UserResponse(UserBase):
    created_at: datetime
    
    class Config:
        from_attributes = True

# Ticket Schemas
class TicketBase(BaseModel):
    user_id: str
    title: Optional[str] = None

class TicketCreate(TicketBase):
    text: str  # первое сообщение от пользователя

class TicketResponse(BaseModel):
    id: int
    user_id: str
    status: str
    category: Optional[str]
    priority: Optional[str]
    title: Optional[str]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

# Message Schemas
class MessageBase(BaseModel):
    text: str
    sender: str

class MessageCreate(MessageBase):
    ticket_id: int

class MessageResponse(MessageBase):
    id: int
    ticket_id: int
    timestamp: datetime
    is_auto_response: bool
    
    class Config:
        from_attributes = True

# History Schemas
class HistoryEntry(BaseModel):
    id: int
    ticket_id: int
    action: str
    details: Optional[str]
    service_called: Optional[str]
    timestamp: datetime
    
    class Config:
        from_attributes = True

# Routing Rules Schemas
class RoutingRuleBase(BaseModel):
    category: str
    department: Optional[str]
    support_group: str

class RoutingRuleResponse(RoutingRuleBase):
    id: int
    is_active: bool
    
    class Config:
        from_attributes = True

# API Response Schemas
class TicketDetailResponse(TicketResponse):
    user: UserResponse
    messages: List[MessageResponse]
    history: List[HistoryEntry]

# ML Service Schemas
class ClassificationRequest(BaseModel):
    text: str

class ClassificationResponse(BaseModel):
    category: str
    priority: str
    entities: List[str]

class MLAnswerRequest(BaseModel):
    query: str
    user_context: Dict[str, Any]

class MLAnswerResponse(BaseModel):
    answer: str
    confidence: str

# External Service Schemas
class ExecuteActionRequest(BaseModel):
    action_type: str
    user_id: str

class ExecuteActionResponse(BaseModel):
    status: str
    message: str

class CreateHumanTicketRequest(BaseModel):
    support_group: str
    details: str

class CreateHumanTicketResponse(BaseModel):
    status: str
    ticket_id: str

# Internal Service Schemas
class UserInfoResponse(BaseModel):
    id: str
    name: str
    role: str
    department: str

class UserFeedbackBase(BaseModel):
    ticket_id: int
    rating: int
    comment: Optional[str] = None
    message_id: Optional[int] = None
    feedback_type: Optional[str] = "helpfulness"
    user_satisfaction: Optional[int] = None
    would_recommend: Optional[bool] = None

class UserFeedbackCreate(UserFeedbackBase):
    pass

class UserFeedbackResponse(UserFeedbackBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True
