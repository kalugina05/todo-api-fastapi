from pydantic import BaseModel
from datetime import datetime
from typing import Optional

# Базовые схемы
class TaskBase(BaseModel):
    title: str
    description: str

# Схема для создания
class TaskCreate(TaskBase):
    pass

# Схема для обновления
class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    done: Optional[bool] = None

# Схема для ответа
class TaskResponse(TaskBase):
    id: int
    done: bool
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True  

# WebSocket сообщения
class WSMessage(BaseModel):
    type: str
    data: dict
    timestamp: datetime