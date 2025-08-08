from fastapi import FastAPI, APIRouter, HTTPException, UploadFile, File, Form, Query
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime
import shutil
import aiofiles
from urllib.parse import unquote

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create uploads directory
UPLOAD_DIR = Path("/app/uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

# Create the main app without a prefix
app = FastAPI()

# Serve uploaded files
app.mount("/uploads", StaticFiles(directory="/app/uploads"), name="uploads")

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Models
class Category(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    description: Optional[str] = None
    parent_id: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

class CategoryCreate(BaseModel):
    name: str
    description: Optional[str] = None
    parent_id: Optional[str] = None

class CategoryUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    parent_id: Optional[str] = None

class ProductImage(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    url: str
    alt_text: Optional[str] = None
    is_primary: bool = False

class Product(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    description: Optional[str] = None
    price: float
    sku: str
    category_id: Optional[str] = None
    images: List[ProductImage] = []
    attributes: Dict[str, Any] = {}
    status: str = "active"  # active, inactive, draft
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class ProductCreate(BaseModel):
    name: str
    description: Optional[str] = None
    price: float
    sku: str
    category_id: Optional[str] = None
    attributes: Dict[str, Any] = {}
    status: str = "active"

class ProductUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    price: Optional[float] = None
    sku: Optional[str] = None
    category_id: Optional[str] = None
    attributes: Optional[Dict[str, Any]] = None
    status: Optional[str] = None

class ProductWithCategory(Product):
    category_name: Optional[str] = None

# Category endpoints
@api_router.get("/categories", response_model=List[Category])
async def get_categories():
    categories = await db.categories.find().to_list(1000)
    return [Category(**category) for category in categories]

@api_router.post("/categories", response_model=Category)
async def create_category(category: CategoryCreate):
    category_dict = category.dict()
    category_obj = Category(**category_dict)
    await db.categories.insert_one(category_obj.dict())
    return category_obj

@api_router.get("/categories/{category_id}", response_model=Category)
async def get_category(category_id: str):
    category = await db.categories.find_one({"id": category_id})
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")
    return Category(**category)

@api_router.put("/categories/{category_id}", response_model=Category)
async def update_category(category_id: str, category_update: CategoryUpdate):
    category = await db.categories.find_one({"id": category_id})
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")
    
    update_data = {k: v for k, v in category_update.dict().items() if v is not None}
    update_data["updated_at"] = datetime.utcnow()
    
    await db.categories.update_one({"id": category_id}, {"$set": update_data})
    updated_category = await db.categories.find_one({"id": category_id})
    return Category(**updated_category)

@api_router.delete("/categories/{category_id}")
async def delete_category(category_id: str):
    result = await db.categories.delete_one({"id": category_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Category not found")
    return {"message": "Category deleted successfully"}

# Product endpoints
@api_router.get("/products", response_model=List[ProductWithCategory])
async def get_products(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    category_id: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    status: Optional[str] = Query(None)
):
    filter_dict = {}
    
    if category_id:
        filter_dict["category_id"] = category_id
    
    if status:
        filter_dict["status"] = status
    
    if search:
        filter_dict["$or"] = [
            {"name": {"$regex": search, "$options": "i"}},
            {"description": {"$regex": search, "$options": "i"}},
            {"sku": {"$regex": search, "$options": "i"}}
        ]
    
    products = await db.products.find(filter_dict).skip(skip).limit(limit).to_list(limit)
    
    # Get category names
    category_ids = [p.get("category_id") for p in products if p.get("category_id")]
    categories_data = {}
    if category_ids:
        categories = await db.categories.find({"id": {"$in": category_ids}}).to_list(1000)
        categories_data = {cat["id"]: cat["name"] for cat in categories}
    
    result = []
    for product in products:
        product_with_category = ProductWithCategory(**product)
        if product.get("category_id"):
            product_with_category.category_name = categories_data.get(product["category_id"])
        result.append(product_with_category)
    
    return result

@api_router.post("/products", response_model=Product)
async def create_product(product: ProductCreate):
    # Check if SKU already exists
    existing_product = await db.products.find_one({"sku": product.sku})
    if existing_product:
        raise HTTPException(status_code=400, detail="Product with this SKU already exists")
    
    product_dict = product.dict()
    product_obj = Product(**product_dict)
    await db.products.insert_one(product_obj.dict())
    return product_obj

@api_router.get("/products/{product_id}", response_model=ProductWithCategory)
async def get_product(product_id: str):
    product = await db.products.find_one({"id": product_id})
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    product_with_category = ProductWithCategory(**product)
    
    if product.get("category_id"):
        category = await db.categories.find_one({"id": product["category_id"]})
        if category:
            product_with_category.category_name = category["name"]
    
    return product_with_category

@api_router.put("/products/{product_id}", response_model=Product)
async def update_product(product_id: str, product_update: ProductUpdate):
    product = await db.products.find_one({"id": product_id})
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    update_data = {k: v for k, v in product_update.dict().items() if v is not None}
    update_data["updated_at"] = datetime.utcnow()
    
    # Check SKU uniqueness if updating SKU
    if "sku" in update_data:
        existing_product = await db.products.find_one({"sku": update_data["sku"], "id": {"$ne": product_id}})
        if existing_product:
            raise HTTPException(status_code=400, detail="Product with this SKU already exists")
    
    await db.products.update_one({"id": product_id}, {"$set": update_data})
    updated_product = await db.products.find_one({"id": product_id})
    return Product(**updated_product)

@api_router.delete("/products/{product_id}")
async def delete_product(product_id: str):
    result = await db.products.delete_one({"id": product_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Product not found")
    return {"message": "Product deleted successfully"}

# Image upload endpoint
@api_router.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    if not file.content_type.startswith('image/'):
        raise HTTPException(status_code=400, detail="File must be an image")
    
    # Generate unique filename
    file_extension = file.filename.split('.')[-1]
    unique_filename = f"{str(uuid.uuid4())}.{file_extension}"
    file_path = UPLOAD_DIR / unique_filename
    
    # Save file
    async with aiofiles.open(file_path, 'wb') as f:
        content = await file.read()
        await f.write(content)
    
    # Return URL
    file_url = f"/uploads/{unique_filename}"
    return {"url": file_url, "filename": unique_filename}

# Add image to product
@api_router.post("/products/{product_id}/images")
async def add_product_image(
    product_id: str,
    url: str = Form(...),
    alt_text: str = Form(None),
    is_primary: bool = Form(False)
):
    product = await db.products.find_one({"id": product_id})
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    # If setting as primary, unset other primary images
    if is_primary:
        await db.products.update_one(
            {"id": product_id},
            {"$set": {"images.$[].is_primary": False}}
        )
    
    new_image = ProductImage(url=url, alt_text=alt_text, is_primary=is_primary)
    
    await db.products.update_one(
        {"id": product_id},
        {"$push": {"images": new_image.dict()}}
    )
    
    return new_image

# Delete product image
@api_router.delete("/products/{product_id}/images/{image_id}")
async def delete_product_image(product_id: str, image_id: str):
    result = await db.products.update_one(
        {"id": product_id},
        {"$pull": {"images": {"id": image_id}}}
    )
    
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="Product or image not found")
    
    return {"message": "Image deleted successfully"}

# Statistics endpoint
@api_router.get("/stats")
async def get_stats():
    total_products = await db.products.count_documents({})
    total_categories = await db.categories.count_documents({})
    active_products = await db.products.count_documents({"status": "active"})
    draft_products = await db.products.count_documents({"status": "draft"})
    
    return {
        "total_products": total_products,
        "total_categories": total_categories,
        "active_products": active_products,
        "draft_products": draft_products
    }

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()