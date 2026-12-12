from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..audit import audit
from ..config import get_settings
from ..db import get_db
from ..models import AuditLog, CapacityTest, Device, User
from ..security import current_user, require_admin
from ..services import capacity, devices as dsvc
from ..services.capacity_test import start_capacity_test
from ..services.hostcheck import run_host_check

router = APIRouter(prefix="/api/system", tags=["system"])


@router.get("/health")
def health():
    s = get_settings()
    return {"status": "ok", "app": s.app_name, "runtime": s.runtime, "simulated": s.is_simulated}


@router.get("/stats")
def stats(db: Session = Depends(get_db), _: User = Depends(current_user)):
    counts = dict(db.execute(select(Device.status, func.count(Device.id)).group_by(Device.status)).all())
    total = sum(counts.values())
    res = capacity.host_resources()
    running = [(d.ram_mb, d.cpus) for d in db.scalars(select(Device).where(Device.status.in_(dsvc.ACTIVE)))]
    c_ram, c_cpu = capacity.committed(running)
    ok, why = dsvc.host_ok()
    s = get_settings()
    return {
        "devices": {"total": total, "running": counts.get("running", 0),
                    "transition": counts.get("starting", 0) + counts.get("booting", 0) + counts.get("stopping", 0),
                    "stopped": counts.get("stopped", 0), "error": counts.get("error", 0)},
        "host": {
            "cpu_count": res.cpu_count, "cpu_percent": res.cpu_percent, "load_avg_1m": res.load_avg_1m,
            "ram_total_mb": res.ram_total_mb, "ram_available_mb": res.ram_available_mb,
            "ram_used_percent": round(100 * (1 - res.ram_available_mb / max(res.ram_total_mb, 1)), 1),
            "disk_total_gb": res.disk_total_gb, "disk_free_gb": res.disk_free_gb,
            "disk_used_percent": round(100 * (1 - res.disk_free_gb / max(res.disk_total_gb, 0.1)), 1),
        },
        "committed": {"ram_mb": c_ram, "cpus": c_cpu},
        "capacity_estimate_default": capacity.estimate_max_concurrent(res),
        "server": {"runtime": s.runtime, "simulated": s.is_simulated, "compatible": ok,
                   "status": "SİMÜLASYON" if s.is_simulated else ("Hazır" if ok else "Uyumsuz"),
                   "reason": "" if ok else why},
    }


@router.get("/host-check")
def host_check(_: User = Depends(current_user)):
    dsvc.reset_host_cache()
    return run_host_check().to_dict()


@router.get("/capacity")
def capacity_plan(ram_mb: int = Query(2048, ge=1024, le=16384), cpus: float = Query(1.0, ge=0.25, le=16),
                  db: Session = Depends(get_db), _: User = Depends(current_user)):
    res = capacity.host_resources()
    running = [(d.ram_mb, d.cpus) for d in db.scalars(select(Device).where(Device.status.in_(dsvc.ACTIVE)))]
    dec = capacity.can_start(ram_mb, cpus, running, res)
    s = get_settings()
    return {"estimate_max_concurrent": capacity.estimate_max_concurrent(res, ram_mb, cpus),
            "next_start": capacity.to_dict(dec), "host": capacity.to_dict(res),
            "note": "Bu bir TAHMİNDİR. Gerçek sayıyı öğrenmek için 'Kapasite Testi' çalıştırın.",
            "reserve": {"ram_mb": s.reserve_ram_mb, "cpu_percent": s.reserve_cpu_percent}}


class CapTestIn(BaseModel):
    max_devices: int = Field(5, ge=1, le=200)
    android_version: str = "13.0.0"
    ram_mb: int = Field(2048, ge=1024, le=16384)
    cpus: float = Field(1.0, ge=0.25, le=16)
    width: int = 720
    height: int = 1280
    max_boot_seconds: float = Field(180, ge=30, le=900)


@router.post("/capacity-tests", status_code=202)
def run_cap_test(body: CapTestIn, request: Request, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    if body.android_version not in get_settings().android_version_list:
        raise HTTPException(400, "Desteklenmeyen Android sürümü.")
    ok, why = dsvc.host_ok()
    if not ok:
        raise HTTPException(412, "Kapasite testi gerçek cihaz gerektirir ve bu sistem uyumsuz: " + why)
    try:
        tid = start_capacity_test(**body.model_dump())
    except dsvc.DeviceError as e:
        raise HTTPException(e.code, str(e))
    audit(db, request, "kapasite_testi", str(tid), str(body.model_dump()))
    return {"id": tid}


@router.get("/capacity-tests")
def list_cap_tests(db: Session = Depends(get_db), _: User = Depends(current_user)):
    rows = db.scalars(select(CapacityTest).order_by(CapacityTest.id.desc()).limit(20))
    return [{"id": t.id, "status": t.status, "simulated": t.simulated, "params": t.params, "samples": t.samples,
             "result": t.result, "started_at": t.started_at.isoformat(),
             "finished_at": t.finished_at.isoformat() if t.finished_at else None} for t in rows]


@router.get("/audit")
def audit_logs(limit: int = Query(200, le=1000), action: str = "", db: Session = Depends(get_db),
               _: User = Depends(require_admin)):
    q = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)
    if action:
        q = q.where(AuditLog.action == action)
    return [{"id": a.id, "at": a.at.isoformat(), "username": a.username, "action": a.action, "target": a.target,
             "detail": a.detail, "ip": a.ip} for a in db.scalars(q)]


@router.get("/config")
def public_config(_: User = Depends(current_user)):
    s = get_settings()
    return {"android_versions": s.android_version_list, "max_bulk_profiles": s.max_bulk_profiles,
            "max_apk_mb": s.max_apk_mb, "stream_max_active": s.stream_max_active, "simulated": s.is_simulated}
