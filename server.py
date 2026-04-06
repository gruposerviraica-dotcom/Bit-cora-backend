from fastapi import FastAPI, APIRouter, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime, timedelta
from bson import ObjectId

MONGO_URL = os.environ.get('MONGO_URL', 'mongodb://localhost:27017')
DB_NAME = os.environ.get('DB_NAME', 'bitacora')

client = AsyncIOMotorClient(MONGO_URL)
db = client[DB_NAME]

app = FastAPI()
api_router = APIRouter(prefix="/api")

CATEGORIES = ["Reuniones interinstitucionales", "Coordinacion de proyectos", "Elaboracion de informes", "Comunicaciones oficiales", "Visitas de campo", "Otros"]

class ActivityBase(BaseModel):
    title: str
    description: str
    category: str
    image_base64: Optional[str] = None

class ActivityCreate(ActivityBase):
    pass

class Activity(ActivityBase):
    id: str
    date: datetime
    created_at: datetime

class DailyPromptStatus(BaseModel):
    has_logged_today: bool
    today_count: int
    message: str

def activity_helper(activity):
    return {"id": str(activity["_id"]), "title": activity["title"], "description": activity["description"], "category": activity["category"], "image_base64": activity.get("image_base64"), "date": activity["date"], "created_at": activity["created_at"]}

@api_router.get("/")
async def root():
    return {"message": "Bitacora API", "status": "active"}

@api_router.get("/categories")
async def get_categories():
    return {"categories": CATEGORIES}

@api_router.get("/daily-prompt")
async def check_daily_prompt():
    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    today_end = today_start + timedelta(days=1)
    count = await db.activities.count_documents({"date": {"$gte": today_start, "$lt": today_end}})
    message = "Buenos dias! Que hubo de nuevo hoy?" if count == 0 else f"Tienes {count} actividades hoy"
    return {"has_logged_today": count > 0, "today_count": count, "message": message}

@api_router.post("/activities")
async def create_activity(activity: ActivityCreate):
    activity_dict = activity.model_dump()
    activity_dict["date"] = datetime.now()
    activity_dict["created_at"] = datetime.now()
    result = await db.activities.insert_one(activity_dict)
    created = await db.activities.find_one({"_id": result.inserted_id})
    return Activity(**activity_helper(created))

@api_router.get("/activities")
async def get_activities(limit: int = 100):
    activities = await db.activities.find().sort("date", -1).limit(limit).to_list(limit)
    return [Activity(**activity_helper(a)) for a in activities]

@api_router.delete("/activities/{activity_id}")
async def delete_activity(activity_id: str):
    result = await db.activities.delete_one({"_id": ObjectId(activity_id)})
    return {"message": "Deleted"}

@api_router.get("/reports/monthly")
async def get_monthly_report(month: int, year: int):
    start_date = datetime(year, month, 1)
    end_date = datetime(year + 1, 1, 1) if month == 12 else datetime(year, month + 1, 1)
    activities = await db.activities.find({"date": {"$gte": start_date, "$lt": end_date}}).sort("date", -1).to_list(1000)
    activities_list = [Activity(**activity_helper(a)) for a in activities]
    by_category = {cat: sum(1 for a in activities_list if a.category == cat) for cat in CATEGORIES}
    return {"month": month, "year": year, "total_activities": len(activities_list), "by_category": by_category, "activities": activities_list}

app.include_router(api_router)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
