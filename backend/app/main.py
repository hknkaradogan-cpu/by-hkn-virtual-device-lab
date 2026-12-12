from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4
import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(title="By-Hkn API", version="0.1.0", description="Android test laboratuvarı yönetim API'si")
origins = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False, allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type"])

class DeviceState(str, Enum):
    stopped = "stopped"
    running = "running"
    error = "error"
    provisioning = "provisioning"

class DeviceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=48)
    android_version: str = Field(default="Android 13", max_length=24)
    resolution: str = Field(default="1080x2400", max_length=24)
    cpu_limit: int = Field(default=2, ge=1, le=16)
    memory_mb: int = Field(default=2048, ge=512, le=32768)

class Device(DeviceCreate):
    id: str
    state: DeviceState = DeviceState.stopped
    created_at: datetime
    runtime_note: str = "Profil kaydı oluşturuldu; Android çalışma ortamına henüz bağlanmadı."

devices: dict[str, Device] = {}

@app.get("/health")
def health():
    return {"status": "ok", "service": "by-hkn-api", "timestamp": datetime.now(timezone.utc)}

@app.get("/api/summary")
def summary():
    values = list(devices.values())
    return {"total": len(values), "running": sum(d.state == DeviceState.running for d in values), "stopped": sum(d.state == DeviceState.stopped for d in values), "errors": sum(d.state == DeviceState.error for d in values), "runtime_connected": False, "runtime_message": "Android host bağlantısı henüz yapılandırılmadı."}

@app.get("/api/devices", response_model=list[Device])
def list_devices():
    return list(devices.values())

@app.post("/api/devices", response_model=Device, status_code=201)
def create_device(payload: DeviceCreate):
    device = Device(**payload.model_dump(), id=str(uuid4())[:8], created_at=datetime.now(timezone.utc))
    devices[device.id] = device
    return device

@app.post("/api/devices/{device_id}/{action}", response_model=Device)
def device_action(device_id: str, action: str):
    device = devices.get(device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Cihaz profili bulunamadı.")
    if action not in {"start", "stop", "restart"}:
        raise HTTPException(status_code=400, detail="Geçersiz işlem.")
    if action in {"start", "restart"}:
        raise HTTPException(status_code=503, detail="Android çalışma katmanı henüz bağlanmadı. Profil şu anda başlatılamaz.")
    devices[device_id] = device.model_copy(update={"state": DeviceState.stopped, "runtime_note": "Durduruldu; gerçek runtime bağlantısı henüz yok."})
    return devices[device_id]

@app.delete("/api/devices/{device_id}")
def delete_device(device_id: str):
    if device_id not in devices:
        raise HTTPException(status_code=404, detail="Cihaz profili bulunamadı.")
    del devices[device_id]
    return {"deleted": True, "id": device_id}
