Paso 1: En tu repositorio, haz clic en "Add file" → "Create new file"
Paso 2: En "Name your file..." escribe:
server.py
Paso 3: Copia TODO el código de este enlace:
👉 Abre esta página en otra pestaña: https://pastebin.com/raw/raw
Mejor aún, copia el código que te pongo abajo. Es largo pero necesitas copiarlo TODO:
COPIA DESDE AQUÍ: ⬇️
from fastapi import FastAPI, APIRouter, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime, timedelta
from bson import ObjectId

MONGO_URL = os.environ.get('MONGO_URL', 'mongodb://localhost:27017')
DB_NAME = os.environ.get('DB_NAME', 'bitacora')

client = AsyncIOMotorClient(MONGO_URL)
db = client[DB_NAME]

app = FastAPI(title="Bitacora - Gabinete Social API")
api_router = APIRouter(prefix="/api")

CATEGORIES = [
    "Reuniones interinstitucionales",
    "Coordinacion de proyectos",
    "Elaboracion de informes",
    "Comunicaciones oficiales",
    "Visitas de campo",
    "Otros"
]

class ActivityBase(BaseModel):
    title: str
    description: str
    category: str
    image_base64: Optional[str] = None

class ActivityCreate(ActivityBase):
    pass

class ActivityUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    image_base64: Optional[str] = None

class Activity(ActivityBase):
    id: str
    date: datetime
    created_at: datetime

class DailyPromptStatus(BaseModel):
    has_logged_today: bool
    today_count: int
    message: str

def activity_helper(activity) -> dict:
    return {
        "id": str(activity["_id"]),
        "title": activity["title"],
        "description": activity["description"],
        "category": activity["category"],
        "image_base64": activity.get("image_base64"),
        "date": activity["date"],
        "created_at": activity["created_at"]
    }

@api_router.get("/")
async def root():
    return {"message": "Bitacora - Gabinete Social API", "status": "active"}

@api_router.get("/categories")
async def get_categories():
    return {"categories": CATEGORIES}

@api_router.get("/daily-prompt", response_model=DailyPromptStatus)
async def check_daily_prompt():
    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    today_end = today_start + timedelta(days=1)
    count = await db.activities.count_documents({"date": {"$gte": today_start, "$lt": today_end}})
    if count == 0:
        message = "Buenos dias! Que hubo de nuevo hoy en el Gabinete Social?"
    elif count == 1:
        message = "Ya registraste 1 actividad hoy. Algo mas que agregar?"
    else:
        message = f"Excelente, ya tienes {count} actividades registradas hoy."
    return DailyPromptStatus(has_logged_today=count > 0, today_count=count, message=message)

@api_router.post("/activities", response_model=Activity)
async def create_activity(activity: ActivityCreate):
    if activity.category not in CATEGORIES:
        raise HTTPException(status_code=400, detail="Invalid category")
    activity_dict = activity.model_dump()
    activity_dict["date"] = datetime.now()
    activity_dict["created_at"] = datetime.now()
    result = await db.activities.insert_one(activity_dict)
    created = await db.activities.find_one({"_id": result.inserted_id})
    return Activity(**activity_helper(created))

@api_router.get("/activities", response_model=List[Activity])
async def get_activities(category: Optional[str] = None, month: Optional[int] = None, year: Optional[int] = None, limit: int = 100):
    query = {}
    if category:
        query["category"] = category
    if month and year:
        start_date = datetime(year, month, 1)
        end_date = datetime(year + 1, 1, 1) if month == 12 else datetime(year, month + 1, 1)
        query["date"] = {"$gte": start_date, "$lt": end_date}
    activities = await db.activities.find(query).sort("date", -1).limit(limit).to_list(limit)
    return [Activity(**activity_helper(a)) for a in activities]

@api_router.get("/activities/{activity_id}", response_model=Activity)
async def get_activity(activity_id: str):
    try:
        activity = await db.activities.find_one({"_id": ObjectId(activity_id)})
    except:
        raise HTTPException(status_code=400, detail="Invalid activity ID")
    if not activity:
        raise HTTPException(status_code=404, detail="Activity not found")
    return Activity(**activity_helper(activity))

@api_router.put("/activities/{activity_id}", response_model=Activity)
async def update_activity(activity_id: str, activity_update: ActivityUpdate):
    try:
        existing = await db.activities.find_one({"_id": ObjectId(activity_id)})
    except:
        raise HTTPException(status_code=400, detail="Invalid activity ID")
    if not existing:
        raise HTTPException(status_code=404, detail="Activity not found")
    update_data = {k: v for k, v in activity_update.model_dump().items() if v is not None}
    if update_data:
        await db.activities.update_one({"_id": ObjectId(activity_id)}, {"$set": update_data})
    updated = await db.activities.find_one({"_id": ObjectId(activity_id)})
    return Activity(**activity_helper(updated))

@api_router.delete("/activities/{activity_id}")
async def delete_activity(activity_id: str):
    try:
        result = await db.activities.delete_one({"_id": ObjectId(activity_id)})
    except:
        raise HTTPException(status_code=400, detail="Invalid activity ID")
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Activity not found")
    return {"message": "Activity deleted successfully"}

@api_router.get("/reports/monthly")
async def get_monthly_report(month: int, year: int):
    start_date = datetime(year, month, 1)
    end_date = datetime(year + 1, 1, 1) if month == 12 else datetime(year, month + 1, 1)
    activities = await db.activities.find({"date": {"$gte": start_date, "$lt": end_date}}).sort("date", -1).to_list(1000)
    activities_list = [Activity(**activity_helper(a)) for a in activities]
    by_category = {cat: sum(1 for a in activities_list if a.category == cat) for cat in CATEGORIES}
    month_names = {1:"Enero",2:"Febrero",3:"Marzo",4:"Abril",5:"Mayo",6:"Junio",7:"Julio",8:"Agosto",9:"Septiembre",10:"Octubre",11:"Noviembre",12:"Diciembre"}
    total = len(activities_list)
    basic_summary = f"No se registraron actividades en {month_names[month]} {year}." if total == 0 else f"RESUMEN DE {month_names[month].upper()} {year}\nTotal: {total} actividades"
    return {"month": month, "year": year, "total_activities": total, "by_category": by_category, "activities": activities_list, "basic_summary": basic_summary}

app.include_router(api_router)
app.add_middleware(CORSMiddleware, allow_credentials=True, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
logging.basicConfig(level=logging.INFO)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", por
