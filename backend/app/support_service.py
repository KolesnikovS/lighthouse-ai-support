# support_service.py
import json
import logging
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_
from datetime import datetime, timedelta
import models

logger = logging.getLogger(__name__)

class SupportService:
    def __init__(self, db: Session):
        self.db = db
    
    def get_available_agent(self, support_group: str, skills: List[str] = None) -> Optional[models.SupportAgent]:
        """Находит доступного оператора для группы поддержки"""
        try:
            query = self.db.query(models.SupportAgent).filter(
                and_(
                    models.SupportAgent.support_group == support_group,
                    models.SupportAgent.is_online == True,
                    models.SupportAgent.current_tickets < models.SupportAgent.max_tickets
                )
            )
            
            if skills:
                # Простая фильтрация по навыкам (в реальной системе можно использовать полнотекстовый поиск)
                for skill in skills:
                    query = query.filter(models.SupportAgent.skills.contains(skill))
            
            return query.first()
        except Exception as e:
            logger.error(f"Ошибка поиска оператора: {e}")
            return None
    
    def assign_ticket_to_agent(self, ticket_id: int, agent_id: int) -> bool:
        """Назначает заявку оператору"""
        try:
            ticket = self.db.query(models.Ticket).filter(models.Ticket.id == ticket_id).first()
            agent = self.db.query(models.SupportAgent).filter(models.SupportAgent.id == agent_id).first()
            
            if not ticket or not agent:
                return False
            
            # Проверяем, что оператор не перегружен
            if agent.current_tickets >= agent.max_tickets:
                return False
            
            ticket.assigned_agent_id = agent_id
            ticket.status = "in_progress"
            agent.current_tickets += 1
            agent.last_activity = datetime.utcnow()
            
            self.db.commit()
            
            # Логируем назначение
            history = models.TicketHistory(
                ticket_id=ticket_id,
                action="agent_assigned",
                details=f"Заявка назначена оператору {agent.name} ({agent.support_group})",
                service_called="Support Service"
            )
            self.db.add(history)
            self.db.commit()
            
            return True
        except Exception as e:
            logger.error(f"Ошибка назначения заявки: {e}")
            self.db.rollback()
            return False
    
    def escalate_ticket(self, ticket_id: int, reason: str, target_group: str = None) -> bool:
        """Эскалирует заявку"""
        try:
            ticket = self.db.query(models.Ticket).filter(models.Ticket.id == ticket_id).first()
            if not ticket:
                return False
            
            # Если указана целевая группа, ищем оператора в ней
            if target_group:
                agent = self.get_available_agent(target_group)
                if agent:
                    return self.assign_ticket_to_agent(ticket_id, agent.id)
            
            # Иначе просто помечаем как эскалированную
            ticket.status = "escalated"
            ticket.escalation_reason = reason
            ticket.escalation_time = datetime.utcnow()
            
            self.db.commit()
            
            # Логируем эскалацию
            history = models.TicketHistory(
                ticket_id=ticket_id,
                action="escalation",
                details=f"Эскалация: {reason}",
                service_called="Support Service"
            )
            self.db.add(history)
            self.db.commit()
            
            return True
        except Exception as e:
            logger.error(f"Ошибка эскалации: {e}")
            self.db.rollback()
            return False
    
    def create_support_agent(self, name: str, email: str, support_group: str, skills: List[str] = None) -> models.SupportAgent:
        """Создает нового оператора поддержки"""
        try:
            agent = models.SupportAgent(
                name=name,
                email=email,
                support_group=support_group,
                skills=json.dumps(skills) if skills else None
            )
            
            self.db.add(agent)
            self.db.commit()
            self.db.refresh(agent)
            
            return agent
        except Exception as e:
            logger.error(f"Ошибка создания оператора: {e}")
            self.db.rollback()
            raise
    
    def get_agent_statistics(self) -> Dict[str, Any]:
        """Получает статистику по операторам"""
        try:
            agents = self.db.query(models.SupportAgent).all()
            
            stats = {
                "total_agents": len(agents),
                "online_agents": len([a for a in agents if a.is_online]),
                "by_group": {},
                "workload": {}
            }
            
            for agent in agents:
                group = agent.support_group
                if group not in stats["by_group"]:
                    stats["by_group"][group] = {"total": 0, "online": 0}
                
                stats["by_group"][group]["total"] += 1
                if agent.is_online:
                    stats["by_group"][group]["online"] += 1
                
                stats["workload"][agent.name] = {
                    "current_tickets": agent.current_tickets,
                    "max_tickets": agent.max_tickets,
                    "utilization": agent.current_tickets / agent.max_tickets if agent.max_tickets > 0 else 0
                }
            
            return stats
        except Exception as e:
            logger.error(f"Ошибка получения статистики: {e}")
            return {}
    
    def auto_assign_tickets(self) -> int:
        """Автоматически назначает заявки операторам"""
        try:
            # Находим не назначенные заявки
            unassigned_tickets = self.db.query(models.Ticket).filter(
                and_(
                    models.Ticket.assigned_agent_id.is_(None),
                    models.Ticket.status.in_(["new", "in_progress"])
                )
            ).all()
            
            assigned_count = 0
            
            for ticket in unassigned_tickets:
                # Определяем группу поддержки на основе категории
                support_group = self._determine_support_group(ticket.category, ticket.user_id)
                
                # Ищем доступного оператора
                agent = self.get_available_agent(support_group)
                
                if agent:
                    if self.assign_ticket_to_agent(ticket.id, agent.id):
                        assigned_count += 1
            
            return assigned_count
        except Exception as e:
            logger.error(f"Ошибка автоматического назначения: {e}")
            return 0
    
    def _determine_support_group(self, category: str, user_id: str) -> str:
        """Определяет группу поддержки на основе категории и пользователя"""
        # Простая логика определения группы
        if category == "Password Reset":
            return "L1"
        elif category == "Hardware Failure":
            return "L2-Hardware"
        elif category == "Software Issue":
            return "L2-Software"
        elif category == "How-to":
            return "L1"
        else:
            return "L1"
    
    def check_escalation_timeouts(self) -> int:
        """Проверяет заявки на превышение времени ожидания"""
        try:
            # Находим заявки, которые ждут ответа более 24 часов
            timeout_threshold = datetime.utcnow() - timedelta(hours=24)
            
            timeout_tickets = self.db.query(models.Ticket).filter(
                and_(
                    models.Ticket.status == "awaiting_feedback",
                    models.Ticket.updated_at < timeout_threshold
                )
            ).all()
            
            escalated_count = 0
            
            for ticket in timeout_tickets:
                if self.escalate_ticket(ticket.id, "Превышено время ожидания ответа пользователя"):
                    escalated_count += 1
            
            return escalated_count
        except Exception as e:
            logger.error(f"Ошибка проверки таймаутов: {e}")
            return 0
