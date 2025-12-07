"""
Парсер товаров с Citilink с использованием httpx и BeautifulSoup4.
Не требует Playwright.
"""

import asyncio
import logging
from typing import List, Optional
from pydantic import BaseModel
import httpx
from bs4 import BeautifulSoup
import re

logger = logging.getLogger(__name__)

class Product(BaseModel):
    name: str
    price: Optional[str] = None
    link: str
    category: str = "Смартфоны"

class CitilinkParser:
    
    BASE_URL = "https://www.citilink.ru"
    HEADERS = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7',
    }
    
    def __init__(self):
        self.client = None
    
    async def start(self):
        self.client = httpx.AsyncClient(
            headers=self.HEADERS,
            timeout=30.0,
            follow_redirects=True
        )
        logger.info("HTTP client initialized")
    
    async def close(self):
        if self.client:
            await self.client.aclose()
            logger.info("HTTP client closed")
    
    async def fetch_page(self, url: str) -> Optional[str]:
        try:
            logger.info(f"Fetching page: {url}")
            response = await self.client.get(url)
            response.raise_for_status()
            
            content = response.text
            if not content:
                logger.warning(f"Empty response from {url}")
                return None
                
            return content
            
        except httpx.RequestError as e:
            logger.error(f"Request error for {url}: {e}")
            return None
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error for {url}: {e.response.status_code}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error fetching {url}: {e}")
            return None
    
    async def parse_products_from_html(self, html: str, page_url: str) -> List[Product]:
        """Парсинг товаров из HTML"""
        products = []
        
        try:
            soup = BeautifulSoup(html, 'html.parser')
            
            selectors = [
                '.product_data__gtm-js',
                '.ProductCardHorizontal',
                '[data-meta-name="ProductCard"]',
                '.app-catalog-1bogmvw'  
            ]
            
            product_cards = None
            for selector in selectors:
                product_cards = soup.select(selector)
                if product_cards:
                    logger.info(f"Found {len(product_cards)} products with selector: {selector}")
                    break
            
            if not product_cards:
                product_cards = soup.find_all(class_=re.compile(r'product', re.I))
                logger.info(f"Found {len(product_cards)} products with regex class search")
            
            for card in product_cards[:10]:  
                try:
                    name = "Неизвестный товар"
                    name_selectors = [
                        'a[data-meta-name="ProductTitle"]',
                        '.product-title',
                        '.ProductCardHorizontal__title',
                        'h3',
                        'a[href*="/product/"]'
                    ]
                    
                    for selector in name_selectors:
                        name_elem = card.select_one(selector)
                        if name_elem:
                            name = name_elem.get_text(strip=True)
                            if len(name) > 3: 
                                break
                    
                    link = ""
                    link_elem = card.select_one('a[href*="/product/"]')
                    if link_elem and link_elem.get('href'):
                        href = link_elem.get('href')
                        link = self.BASE_URL + href if href.startswith('/') else href
                    
                    price = "Цена не указана"
                    price_selectors = [
                        '[data-meta-price]',
                        '.ProductPrice__price',
                        '.price',
                        '.ProductCardHorizontal__price_current-price'
                    ]
                    
                    for selector in price_selectors:
                        price_elem = card.select_one(selector)
                        if price_elem:
                            price_text = price_elem.get_text(strip=True)
                            if price_text:
                                price_match = re.search(r'[\d\s]+[₽$€]', price_text)
                                if price_match:
                                    price = price_match.group()
                                else:
                                    price = price_text[:30]  
                                break
                    
                   
                    name = re.sub(r'\s+', ' ', name).strip()[:100]  
                    
                    if name and name != "Неизвестный товар":
                        product = Product(
                            name=name,
                            price=price,
                            link=link or f"{page_url}#product"
                        )
                        products.append(product)
                        logger.debug(f"Parsed product: {name} - {price}")
                        
                except Exception as e:
                    logger.debug(f"Error parsing product card: {e}")
                    continue
            
            return products
            
        except Exception as e:
            logger.error(f"Error parsing HTML: {e}")
            return []
    
    async def parse_category(self, category_url: str, max_pages: int = 2) -> List[Product]:
        all_products = []
        
        try:
            await self.start()
            
            for page_num in range(1, max_pages + 1):
                try:
                    page_url = f"{category_url}?p={page_num}" if "?" not in category_url else f"{category_url}&p={page_num}"
                    logger.info(f"Parsing page {page_num}: {page_url}")
                    
                    html = await self.fetch_page(page_url)
                    if not html:
                        logger.warning(f"Failed to fetch page {page_num}")
                        continue
                    
                    page_products = await self.parse_products_from_html(html, page_url)
                    all_products.extend(page_products)
                    
                    logger.info(f"Page {page_num}: found {len(page_products)} products")
                    
                    await asyncio.sleep(1)
                    
                except Exception as e:
                    logger.error(f"Error parsing page {page_num}: {e}")
                    continue
            
            unique_products = []
            seen_names = set()
            for product in all_products:
                if product.name not in seen_names:
                    seen_names.add(product.name)
                    unique_products.append(product)
            
            logger.info(f"Total unique products parsed: {len(unique_products)}")
            return unique_products
            
        finally:
            await self.close()
    
    async def parse_products(self) -> List[Product]:
        category_url = "https://www.citilink.ru/catalog/smartfony/"
        return await self.parse_category(category_url, max_pages=1)
