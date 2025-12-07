from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from models import TaskModel
from schemas import TaskCreate, TaskUpdate
import datetime

class TaskCRUD:
    @staticmethod
    async def get_tasks(db: AsyncSession, skip: int = 0, limit: int = 100):
        """Получить список задач"""
        result = await db.execute(
            select(TaskModel).offset(skip).limit(limit)
        )
        return result.scalars().all()
    
    @staticmethod
    async def get_task(db: AsyncSession, task_id: int):
        """Получить задачу по ID"""
        result = await db.execute(
            select(TaskModel).where(TaskModel.id == task_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def create_task(db: AsyncSession, task: TaskCreate):
        """Создать новую задачу"""
        db_task = TaskModel(**task.dict())
        db.add(db_task)
        await db.commit()
        await db.refresh(db_task)
        return db_task
    
    @staticmethod
    async def update_task(db: AsyncSession, task_id: int, task_update: TaskUpdate):
        """Обновить задачу"""
        result = await db.execute(
            select(TaskModel).where(TaskModel.id == task_id)
        )
        db_task = result.scalar_one_or_none()
        
        if not db_task:
            return None
        
        update_data = task_update.dict(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_task, field, value)
        
        db_task.updated_at = datetime.datetime.now()
        await db.commit()
        await db.refresh(db_task)
        return db_task
    
    @staticmethod
    async def delete_task(db: AsyncSession, task_id: int):
        """Удалить задачу"""
        result = await db.execute(
            select(TaskModel).where(TaskModel.id == task_id)
        )
        db_task = result.scalar_one_or_none()
        
        if db_task:
            await db.delete(db_task)
            await db.commit()
            return True
        
        return False