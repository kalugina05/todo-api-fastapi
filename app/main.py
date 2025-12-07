import time
from datetime import datetime
from typing import List
from fastapi import FastAPI, Request, HTTPException, WebSocket, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession
from background_tasks import task_generator

from database import get_db, init_db
from schemas import TaskCreate, TaskUpdate, TaskResponse
from crud import TaskCRUD
from websocket_manager import ws_manager
from background_tasks import task_generator
import asyncio

app = FastAPI(
    title="TODO API with WebSocket & Background Tasks",
    version="1.0",
    description="REST API for TODO list with real-time WebSocket notifications"
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    print(f"{request.method} {request.url.path} - {response.status_code} - {process_time:.3f}s")
    return response


@app.websocket("/ws/tasks")
async def websocket_endpoint(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except:
        ws_manager.disconnect(websocket)


@app.get("/tasks", response_model=List[TaskResponse])
async def get_tasks(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
):
    tasks = await TaskCRUD.get_tasks(db, skip=skip, limit=limit)
    return tasks

@app.get("/tasks/{task_id}", response_model=TaskResponse)
async def get_task(
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    task = await TaskCRUD.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task

@app.post("/tasks", response_model=TaskResponse, status_code=201)
async def create_task(
    task: TaskCreate,
    db: AsyncSession = Depends(get_db)
):
    new_task = await TaskCRUD.create_task(db, task)
    

    await ws_manager.broadcast({
        "type": "task_created",
        "task": {
            "id": new_task.id,
            "title": new_task.title,
            "done": new_task.done
        },
        "timestamp": datetime.now().isoformat()
    })
    
    return new_task

@app.patch("/tasks/{task_id}", response_model=TaskResponse)
async def update_task(
    task_id: int,
    task_update: TaskUpdate,
    db: AsyncSession = Depends(get_db)
):
    updated_task = await TaskCRUD.update_task(db, task_id, task_update)
    if not updated_task:
        raise HTTPException(status_code=404, detail="Task not found")
    

    await ws_manager.broadcast({
        "type": "task_updated",
        "task": {
            "id": updated_task.id,
            "title": updated_task.title,
            "done": updated_task.done
        },
        "timestamp": datetime.now().isoformat()
    })
    
    return updated_task

@app.delete("/tasks/{task_id}", status_code=204)
async def delete_task(
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    deleted = await TaskCRUD.delete_task(db, task_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Task not found")
    
    await ws_manager.broadcast({
        "type": "task_deleted",
        "task_id": task_id,
        "timestamp": datetime.now().isoformat()
    })

@app.post("/task-generator/run", status_code=202)
async def run_task_generator():
    result = await task_generator.run_once()
    return result

@app.get("/")
async def root():
    return {
        "message": "TODO API with WebSocket and Background Tasks",
        "version": "1.0",
        "endpoints": {
            "GET /tasks": "Get all tasks",
            "GET /tasks/{id}": "Get task by ID",
            "POST /tasks": "Create new task",
            "PATCH /tasks/{id}": "Update task",
            "DELETE /tasks/{id}": "Delete task",
            "POST /task-generator/run": "Run background task manually",
            "WS /ws/tasks": "WebSocket for real-time notifications"
        }
    }


@app.on_event("startup")
async def startup_event():
    await init_db()
    print("Database initialized")
    
    asyncio.create_task(task_generator.generate_tasks())
    print("Background task generator started")

@app.on_event("shutdown")
async def shutdown_event():
    task_generator.is_running = False
    print("Background task generator stopped")

@app.post("/citilink-parser/run", status_code=202)
async def run_citilink_parser(max_pages: int = 2):
    result = await task_generator.run_citilink_parser(max_pages=max_pages)
    return result

@app.get("/citilink-parser/test")
async def test_citilink_parser():
    try:
        from citilink_parser import CitilinkParser
        parser = CitilinkParser()
        products = await parser.parse_category(
            "https://www.citilink.ru/catalog/smartfony/",
            max_pages=1
        )
        
        return {
            "status": "success",
            "products_count": len(products),
            "products": [{"name": p.name, "price": p.price} for p in products[:3]]  # Первые 3
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))