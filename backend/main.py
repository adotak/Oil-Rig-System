import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, WebSocket, WebSocketDisconnect, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

import agents
import auth
import models
import simulation
from database import Base, SessionLocal, engine, get_db

logger = logging.getLogger("oilrig")
TICK_SECONDS = 2


class ConnectionManager:
    def __init__(self):
        self.active: set[WebSocket] = set()

    async def broadcast(self, message: str):
        for connection in list(self.active):
            try:
                await connection.send_text(message)
            except Exception:
                self.active.discard(connection)


manager = ConnectionManager()


def run_tick() -> dict:
    """Advance the rig once, let the agents react, and describe the result for the dashboard."""
    events, robot_fleet, equipment = simulation.step_simulation()
    actions = [action for event in events for action in agents.supervisor.handle(event)]
    return {
        "type": "telemetry",
        "equipment": equipment,
        "robot_fleet": robot_fleet,
        "agent_logs": [a["message"] for a in actions if a["type"] == "log"],
        "cv_alerts": [e for e in events if e["metric"] == "cv_safety_violation"],
        "rca_reports": [a for a in actions if a["type"] == "rca_report"],
    }


async def simulation_loop():
    while True:
        try:
            await manager.broadcast(json.dumps(run_tick()))
        except Exception:
            logger.exception("Simulation tick failed")
        await asyncio.sleep(TICK_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    auth.seed_users()
    simulation.seed_equipment()
    task = asyncio.create_task(simulation_loop())
    yield
    task.cancel()


app = FastAPI(title="OilRigX API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("OILRIG_CORS_ORIGINS", "http://localhost:5173,http://localhost").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


class DispatchRequest(BaseModel):
    sector: Literal["A", "B", "C", "D"]


class ESDRequest(BaseModel):
    equipment_id: str


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


@app.get("/api/health")
def health():
    return {"status": "ok", "tick": simulation.tick}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, token: str = ""):
    await websocket.accept()
    with SessionLocal() as db:
        if auth.user_from_token(token, db) is None:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
    manager.active.add(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        manager.active.discard(websocket)


@app.post("/api/token")
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = auth.get_user(db, form_data.username)
    if not user or not auth.verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return {"access_token": auth.create_access_token(user.username), "token_type": "bearer", "role": user.role}


@app.get("/api/equipment")
def get_equipment(db: Session = Depends(get_db), _: models.User = Depends(auth.get_current_user)):
    return db.query(models.Equipment).order_by(models.Equipment.id).all()


@app.get("/api/history/{equipment_id}")
def get_history(equipment_id: str, db: Session = Depends(get_db), _: models.User = Depends(auth.get_current_user)):
    readings = db.query(models.SensorReading).filter(
        models.SensorReading.equipment_id == equipment_id,
    ).order_by(models.SensorReading.id.desc()).limit(30).all()
    return [{"value": r.value, "timestamp": f"{r.timestamp.isoformat()}Z"} for r in reversed(readings)]


@app.post("/api/dispatch")
def dispatch(req: DispatchRequest, user: models.User = Depends(auth.get_current_user)):
    robot = simulation.dispatch_robot(req.sector)
    if robot is None:
        raise HTTPException(409, "Every robot is busy, charging or under repair. Try again shortly.")
    return {"status": "dispatched", "robot_id": robot, "message": f"{robot} sent to Sector {req.sector} by {user.username}"}


@app.post("/api/esd")
def emergency_shutdown(req: ESDRequest, admin: models.User = Depends(auth.get_current_admin_user)):
    if not simulation.request_shutdown(req.equipment_id):
        raise HTTPException(404, f"No equipment called {req.equipment_id}")
    return {"status": "esd_triggered", "message": f"ESD triggered for {req.equipment_id} by {admin.username}"}


@app.post("/api/chat")
def chat(req: ChatRequest, _: models.User = Depends(auth.get_current_user)):
    return {"reply": agents.orion.chat(req.message)}
