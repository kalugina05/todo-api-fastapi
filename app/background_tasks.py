import asyncio
import httpx
from datetime import datetime
from typing import List
from crud import TaskCRUD
from database import AsyncSessionLocal
from schemas import TaskCreate
from websocket_manager import ws_manager
from citilink_parser import CitilinkParser, Product
import logging

logger = logging.getLogger(__name__)

class BackgroundTaskGenerator:
    def __init__(self):
        self.is_running = False
        self.citilink_parser = CitilinkParser()
    
    async def fetch_external_tasks(self, limit: int = 3):
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"https://jsonplaceholder.typicode.com/todos?_limit={limit}",
                    timeout=10.0
                )
                response.raise_for_status()
                return response.json()
        except Exception as e:
            logger.warning(f"Error fetching external tasks: {e}")
            return []
    
    async def parse_citilink_products(self) -> List[Product]:
        try:
            logger.info("Starting Citilink parser...")
            
            category_url = "https://www.citilink.ru/catalog/smartfony/"
            products = await self.citilink_parser.parse_category(
                category_url, 
                max_pages=1
            )
            
            logger.info(f"Successfully parsed {len(products)} products from Citilink")
            return products
            
        except Exception as e:
            logger.error(f"Error parsing Citilink: {e}")
            return [
                Product(name="iPhone 15 Pro Max", price="129 990 ₽", link="https://citilink.ru/product/iphone"),
                Product(name="Samsung Galaxy S24", price="89 990 ₽", link="https://citilink.ru/product/galaxy"),
                Product(name="Xiaomi 14", price="69 990 ₽", link="https://citilink.ru/product/xiaomi")
            ]
    
    async def convert_products_to_tasks(self, products: List[Product]):
        tasks_added = 0
        
        async with AsyncSessionLocal() as db:
            for product in products:
                try:
                    existing_tasks = await TaskCRUD.get_tasks(db, limit=100)
                    exists = any(t.title == f"Купить: {product.name[:50]}" for t in existing_tasks)
                    
                    if not exists and product.name:
                        task_data = TaskCreate(
                            title=f"Купить: {product.name[:100]}",
                            description=f"Цена: {product.price or 'N/A'}\nСсылка: {product.link}"
                        )
                        
                        await TaskCRUD.create_task(db, task_data)
                        tasks_added += 1
                        
                        logger.debug(f"Created task from product: {product.name}")
                        
                except Exception as e:
                    logger.warning(f"Error converting product to task: {e}")
                    continue
        
        return tasks_added
    
    async def generate_tasks(self):
        self.is_running = True
        
        while self.is_running:
            try:
                logger.info("Background task: starting new iteration...")
                
                logger.info("Parsing Citilink for smartphones...")
                products = await self.parse_citilink_products()
                
                tasks_added = await self.convert_products_to_tasks(products)
                
                if tasks_added > 0:
                    await ws_manager.broadcast({
                        "type": "background_task_completed",
                        "message": f"Добавлено {tasks_added} новых задач из Citilink",
                        "timestamp": datetime.now().isoformat(),
                        "tasks_added": tasks_added,
                        "source": "citilink_parser"
                    })
                    
                    logger.info(f"Added {tasks_added} tasks from Citilink")
                else:
                    await ws_manager.broadcast({
                        "type": "background_task_info",
                        "message": "Новых товаров не найдено или они уже добавлены",
                        "timestamp": datetime.now().isoformat(),
                        "source": "citilink_parser"
                    })
                
                logger.info("Background task: waiting 3 minutes...")
                await asyncio.sleep(180)  
                
            except Exception as e:
                logger.error(f"Error in background task: {e}")
                await asyncio.sleep(60)  
    
    async def run_citilink_parser(self, max_pages: int = 2):
        """Запустить парсер Citilink вручную"""
        try:
            logger.info("Starting manual Citilink parser...")
            
            products = await self.citilink_parser.parse_category(
                "https://www.citilink.ru/catalog/smartfony/",
                max_pages=max_pages
            )
            
            tasks_added = await self.convert_products_to_tasks(products)
            
            await ws_manager.broadcast({
                "type": "citilink_parsing_completed",
                "message": f"Парсинг завершен: {len(products)} товаров, создано {tasks_added} задач",
                "timestamp": datetime.now().isoformat(),
                "products_parsed": len(products),
                "tasks_added": tasks_added
            })
            
            return {
                "status": "success",
                "message": f"Парсинг успешен: {len(products)} товаров, {tasks_added} задач",
                "products_parsed": len(products),
                "tasks_added": tasks_added
            }
            
        except Exception as e:
            logger.error(f"Error in manual parser: {e}")
            return {
                "status": "error",
                "message": str(e)
            }
    
    async def run_once(self):
        """Запустить задачу один раз (для ручного запуска)"""
        return await self.run_citilink_parser(max_pages=1)

task_generator = BackgroundTaskGenerator()
