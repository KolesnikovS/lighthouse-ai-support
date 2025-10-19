# user_service.py
import json
import logging
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_
from datetime import datetime
import models

logger = logging.getLogger(__name__)

class UserService:
    def __init__(self, db: Session):
        self.db = db
    
    def get_user_by_id(self, user_id: str) -> Optional[models.User]:
        """Получить пользователя по ID"""
        try:
            return self.db.query(models.User).filter(models.User.id == user_id).first()
        except Exception as e:
            logger.error(f"Ошибка получения пользователя: {e}")
            return None
    
    def create_user(self, user_data: Dict[str, Any]) -> models.User:
        """Создать нового пользователя"""
        try:
            user = models.User(
                id=user_data["id"],
                name=user_data["name"],
                role=user_data["role"],
                department=user_data["department"],
                access_level=user_data.get("access_level", "standard"),
                permissions=json.dumps(user_data.get("permissions", [])),
                is_active=user_data.get("is_active", True)
            )
            
            self.db.add(user)
            self.db.commit()
            self.db.refresh(user)
            
            return user
        except Exception as e:
            logger.error(f"Ошибка создания пользователя: {e}")
            self.db.rollback()
            raise
    
    def update_user_permissions(self, user_id: str, permissions: List[str]) -> bool:
        """Обновить разрешения пользователя"""
        try:
            user = self.get_user_by_id(user_id)
            if not user:
                return False
            
            user.permissions = json.dumps(permissions)
            self.db.commit()
            
            return True
        except Exception as e:
            logger.error(f"Ошибка обновления разрешений: {e}")
            self.db.rollback()
            return False
    
    def check_user_access(self, user_id: str, resource: str) -> bool:
        """Проверить доступ пользователя к ресурсу"""
        try:
            user = self.get_user_by_id(user_id)
            if not user or not user.is_active:
                return False
            
            # Админы имеют доступ ко всему
            if user.access_level == "admin":
                return True
            
            # VIP пользователи имеют расширенный доступ
            if user.role == "vip" and user.access_level in ["elevated", "admin"]:
                return True
            
            # Проверяем конкретные разрешения
            permissions = json.loads(user.permissions) if user.permissions else []
            
            # Базовые разрешения для всех активных пользователей
            basic_permissions = ["create_ticket", "view_own_tickets", "provide_feedback"]
            
            # Расширенные разрешения
            if user.access_level == "elevated":
                basic_permissions.extend(["view_department_tickets", "escalate_tickets"])
            
            all_permissions = basic_permissions + permissions
            
            return resource in all_permissions
            
        except Exception as e:
            logger.error(f"Ошибка проверки доступа: {e}")
            return False
    
    def get_user_context(self, user_id: str) -> Dict[str, Any]:
        """Получить контекст пользователя для ML"""
        try:
            user = self.get_user_by_id(user_id)
            if not user:
                return {}
            
            permissions = json.loads(user.permissions) if user.permissions else []
            
            return {
                "id": user.id,
                "name": user.name,
                "role": user.role,
                "department": user.department,
                "access_level": user.access_level,
                "permissions": permissions,
                "is_vip": user.role == "vip",
                "is_admin": user.access_level == "admin"
            }
        except Exception as e:
            logger.error(f"Ошибка получения контекста: {e}")
            return {}
    
    def filter_documents_by_access(self, user_context: Dict[str, Any], documents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Фильтрует документы по уровню доступа пользователя"""
        try:
            filtered_docs = []
            
            for doc in documents:
                doc_access_level = doc.get("access_level", "standard")
                doc_departments = doc.get("departments", [])
                
                # Проверяем уровень доступа
                if doc_access_level == "admin" and not user_context.get("is_admin"):
                    continue
                
                if doc_access_level == "elevated" and user_context.get("access_level") not in ["elevated", "admin"]:
                    continue
                
                # Проверяем доступ по отделам
                if doc_departments and user_context.get("department") not in doc_departments:
                    if not user_context.get("is_admin"):  # Админы видят все
                        continue
                
                filtered_docs.append(doc)
            
            return filtered_docs
        except Exception as e:
            logger.error(f"Ошибка фильтрации документов: {e}")
            return documents
    
    def get_user_statistics(self) -> Dict[str, Any]:
        """Получить статистику пользователей"""
        try:
            users = self.db.query(models.User).all()
            
            stats = {
                "total_users": len(users),
                "active_users": len([u for u in users if u.is_active]),
                "by_role": {},
                "by_department": {},
                "by_access_level": {}
            }
            
            for user in users:
                # По ролям
                role = user.role
                if role not in stats["by_role"]:
                    stats["by_role"][role] = 0
                stats["by_role"][role] += 1
                
                # По отделам
                dept = user.department
                if dept not in stats["by_department"]:
                    stats["by_department"][dept] = 0
                stats["by_department"][dept] += 1
                
                # По уровням доступа
                access = user.access_level
                if access not in stats["by_access_level"]:
                    stats["by_access_level"][access] = 0
                stats["by_access_level"][access] += 1
            
            return stats
        except Exception as e:
            logger.error(f"Ошибка получения статистики: {e}")
            return {}
    
    def update_last_login(self, user_id: str) -> bool:
        """Обновить время последнего входа"""
        try:
            user = self.get_user_by_id(user_id)
            if not user:
                return False
            
            user.last_login = datetime.utcnow()
            self.db.commit()
            
            return True
        except Exception as e:
            logger.error(f"Ошибка обновления времени входа: {e}")
            return False
    
    def get_users_by_department(self, department: str) -> List[models.User]:
        """Получить пользователей по отделу"""
        try:
            return self.db.query(models.User).filter(
                and_(
                    models.User.department == department,
                    models.User.is_active == True
                )
            ).all()
        except Exception as e:
            logger.error(f"Ошибка получения пользователей по отделу: {e}")
            return []
    
    def create_test_users(self) -> List[models.User]:
        """Создать тестовых пользователей"""
        try:
            test_users = [
                {
                    "id": "test_user_1",
                    "name": "Иван Иванов",
                    "role": "internal",
                    "department": "Бухгалтерия",
                    "access_level": "standard",
                    "permissions": ["create_ticket", "view_own_tickets"]
                },
                {
                    "id": "test_user_2",
                    "name": "Мария Сидорова",
                    "role": "vip",
                    "department": "Финансы",
                    "access_level": "elevated",
                    "permissions": ["create_ticket", "view_own_tickets", "view_department_tickets", "escalate_tickets"]
                },
                {
                    "id": "test_user_3",
                    "name": "Петр Петров",
                    "role": "external",
                    "department": "Партнеры",
                    "access_level": "standard",
                    "permissions": ["create_ticket", "view_own_tickets"]
                },
                {
                    "id": "admin_user",
                    "name": "Администратор Системы",
                    "role": "internal",
                    "department": "IT",
                    "access_level": "admin",
                    "permissions": ["admin_access", "view_all_tickets", "manage_users"]
                }
            ]
            
            created_users = []
            for user_data in test_users:
                existing_user = self.get_user_by_id(user_data["id"])
                if not existing_user:
                    user = self.create_user(user_data)
                    created_users.append(user)
            
            return created_users
        except Exception as e:
            logger.error(f"Ошибка создания тестовых пользователей: {e}")
            return []
