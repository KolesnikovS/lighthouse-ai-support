# ml_service.py
import httpx
import json
import logging
from typing import Dict, Any, List, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class OllamaConfig:
    base_url: str = "http://ollama:11434"
    model: str = "qwen2.5:7b-instruct-q4_K_M"
    timeout: int = 30

class OllamaService:
    def __init__(self, config: OllamaConfig = None):
        self.config = config or OllamaConfig()
        self.client = httpx.AsyncClient(timeout=self.config.timeout)
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.client.aclose()
    
    async def pull_model(self) -> bool:
        """Загружает модель в Ollama"""
        try:
            response = await self.client.post(
                f"{self.config.base_url}/api/pull",
                json={"name": self.config.model}
            )
            return response.status_code == 200
        except Exception as e:
            logger.error(f"Ошибка загрузки модели: {e}")
            return False
    
    async def generate_response(self, prompt: str, system: str = None, context: Dict[str, Any] = None) -> str:
        """Генерирует ответ через Ollama API"""
        try:
            messages = []
            
            if system:
                messages.append({"role": "system", "content": system})
            
            if context:
                context_str = f"Контекст пользователя: {json.dumps(context, ensure_ascii=False)}"
                messages.append({"role": "system", "content": context_str})
            
            messages.append({"role": "user", "content": prompt})
            
            payload = {
                "model": self.config.model,
                "messages": messages,
                "stream": False,
                "options": {
                    "temperature": 0.7,
                    "top_p": 0.9,
                    "max_tokens": 1000
                }
            }
            
            response = await self.client.post(
                f"{self.config.base_url}/v1/chat/completions",
                json=payload
            )
            
            if response.status_code == 200:
                result = response.json()
                return result["choices"][0]["message"]["content"]
            else:
                logger.error(f"Ошибка Ollama API: {response.status_code} - {response.text}")
                return "Извините, произошла ошибка при обработке запроса."
                
        except Exception as e:
            logger.error(f"Ошибка генерации ответа: {e}")
            return "Извините, произошла ошибка при обработке запроса."
    
    async def classify_text(self, text: str) -> Dict[str, Any]:
        """Классифицирует текст на категории, приоритет и сущности"""
        system_prompt = """Ты - эксперт по классификации обращений в службу поддержки.
Классифицируй обращение по следующим категориям:
- Password Reset: проблемы с паролями, входом в систему
- Hardware Failure: проблемы с оборудованием (принтеры, компьютеры, периферия)
- Software Issue: проблемы с программным обеспечением, багами
- How-to: вопросы как что-то сделать, инструкции
- Other: все остальное

Определи приоритет: low, medium, high
Извлеки ключевые сущности из текста.

Отвечай в формате JSON:
{
    "category": "категория",
    "priority": "приоритет", 
    "entities": ["сущность1", "сущность2"],
    "confidence": 0.95
}"""
        
        prompt = f"Классифицируй это обращение: {text}"
        
        try:
            response = await self.generate_response(prompt, system_prompt)
            
            # Пытаемся извлечь JSON из ответа
            if "```json" in response:
                json_start = response.find("```json") + 7
                json_end = response.find("```", json_start)
                json_str = response[json_start:json_end].strip()
            elif "{" in response and "}" in response:
                json_start = response.find("{")
                json_end = response.rfind("}") + 1
                json_str = response[json_start:json_end]
            else:
                json_str = response
            
            result = json.loads(json_str)
            return result
            
        except Exception as e:
            logger.error(f"Ошибка классификации: {e}")
            # Fallback к простой классификации
            return self._fallback_classification(text)
    
    def _fallback_classification(self, text: str) -> Dict[str, Any]:
        """Простая классификация как fallback"""
        text_lower = text.lower()
        
        if any(word in text_lower for word in ['парол', 'password', 'логин', 'войти', 'учетн']):
            return {
                "category": "Password Reset",
                "priority": "high",
                "entities": ["user_account"],
                "confidence": 0.8
            }
        elif any(word in text_lower for word in ['принтер', 'компьютер', 'мыш', 'клавиатур', 'монитор']):
            return {
                "category": "Hardware Failure",
                "priority": "medium", 
                "entities": ["hardware"],
                "confidence": 0.8
            }
        elif any(word in text_lower for word in ['как', 'настроить', 'инструкц', 'сделать', 'найти']):
            return {
                "category": "How-to",
                "priority": "low",
                "entities": ["procedure"],
                "confidence": 0.8
            }
        elif any(word in text_lower for word in ['счет', 'отчет', 'бухгалтер', 'финанс']):
            return {
                "category": "Software Issue",
                "priority": "medium",
                "entities": ["software", "finance"],
                "confidence": 0.8
            }
        else:
            return {
                "category": "Other",
                "priority": "low",
                "entities": ["general"],
                "confidence": 0.6
            }
    
    async def generate_rag_answer(self, query: str, context_docs: List[Dict[str, Any]], user_context: Dict[str, Any]) -> str:
        """Генерирует ответ на основе RAG с документами"""
        system_prompt = """Ты - помощник службы поддержки. Отвечай на вопросы пользователей на основе предоставленных документов.
Используй только информацию из документов. Если информации недостаточно, скажи об этом.
Отвечай кратко и по делу на русском языке."""
        
        # Формируем контекст из документов
        docs_context = ""
        for i, doc in enumerate(context_docs[:3]):  # Берем только первые 3 документа
            docs_context += f"\nДокумент {i+1} ({doc.get('title', 'Без названия')}):\n{doc.get('content', '')}\n"
        
        if user_context:
            user_info = f"Пользователь: {user_context.get('name', 'Неизвестно')}, отдел: {user_context.get('department', 'Неизвестно')}"
            docs_context = f"{user_info}\n\n{docs_context}"
        
        prompt = f"Контекст документов:{docs_context}\n\nВопрос пользователя: {query}"
        
        return await self.generate_response(prompt, system_prompt)
    
    async def check_answer_confidence(self, query: str, answer: str) -> Dict[str, Any]:
        """Проверяет уверенность в ответе"""
        system_prompt = """Оцени уверенность в ответе службы поддержки по шкале от 0 до 1.
Учитывай:
- Полноту ответа
- Соответствие вопросу
- Наличие конкретных инструкций
- Отсутствие неопределенности

Отвечай в формате JSON:
{
    "confidence": 0.85,
    "reason": "ответ содержит конкретные инструкции"
}"""
        
        prompt = f"Вопрос: {query}\nОтвет: {answer}\n\nОцени уверенность в ответе."
        
        try:
            response = await self.generate_response(prompt, system_prompt)
            
            # Извлекаем JSON
            if "{" in response and "}" in response:
                json_start = response.find("{")
                json_end = response.rfind("}") + 1
                json_str = response[json_start:json_end]
                result = json.loads(json_str)
                return result
            else:
                return {"confidence": 0.5, "reason": "Не удалось оценить уверенность"}
                
        except Exception as e:
            logger.error(f"Ошибка проверки уверенности: {e}")
            return {"confidence": 0.5, "reason": "Ошибка анализа"}

# Глобальный экземпляр сервиса
ollama_service = OllamaService()
