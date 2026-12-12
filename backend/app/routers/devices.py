from __future__ import annotations

import re
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..audit import audit
from ..config import get_settings
from ..db import get_db
from ..models import Customer, Device, DeviceGroup, User
from ..security import current_user
from ..services import devices as svc
from ..services.adb import AdbError
from ..services.runtime import get_runtime

router = APIRouter(prefix="/api", tags=["devices"])
NAME_RE = re.compile(r"^[A-Za-z0-9ÇĞİÖŞÜçğıöşü _.\-]{1,100}$")


class DeviceIn(BaseModel):
    name: str
    android_version: str = "13.0.0"
    width: int = Field(720, ge=320, le=2160)
    height: int = Field(1280, ge=480, le=3840)
    dpi: int = Field(320, ge=120, le=640)
    ram_mb: int = Field(2048, ge=1024, le=16384)
    cpus: float = Field(1.0, ge=0.25, le=16)
    group_id: int | None = None
    customer_id: int | None = None

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = v.strip()
        if not NAME_RE.match(v):
            raise ValueError("İsim yalnızca harf, rakam, boşluk, nokta, alt çizgi ve tire içerebilir (1-100).")
        return v

    @field_validator("android_version")
    @classmethod
    def _ver(cls, v: str) -> str:
        if v not in get_settings().android_version_list:
            raise ValueError(f"Desteklenen sürümler: {', '.join(get_settings().android_version_list)}")
        return v


class DeviceUpdate(BaseModel):
    name: str | None = None
    width: int | None = Field(None, ge=320, le=2160)
    height: int | None = Field(None, ge=480, le=3840)
    dpi: int | None = Field(None, ge=120, le=640)
    ram_mb: int | None = Field(None, ge=1024, le=16384)
    cpus: float | None = Field(None, ge=0.25, le=16)
    android_version: str | None = None
    group_id: int | None = None
    customer_id: int | None = None
    clear_group: bool = False
    clear_customer: bool = False


class BulkIn(BaseModel):
    prefix: str = Field("cihaz", max_length=60)
    count: int = Field(ge=1, le=1000)
    template: DeviceIn


class BulkAction(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=1000)
    action: str  # start, stop, restart, delete, group
    group_id: int | None = None


class GroupIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    color: str = Field("#1e90ff", pattern=r"^#[0-9a-fA-F]{6}$")


class InputIn(BaseModel):
    kind: str  # tap, swipe, text, key
    x: float | None = None
    y: float | None = None
    x2: float | None = None
    y2: float | None = None
    text: str | None = Field(None, max_length=500)
    key: str | None = None
    normalized: bool = True  # koordinatlar 0..1 aralığında


def _get(db: Session, did: int) -> Device:
    d = db.get(Device, did)
    if not d:
        raise HTTPException(404, "Cihaz bulunamadı.")
    return d


def _err(e: svc.DeviceError):
    raise HTTPException(e.code, str(e))


@router.get("/devices")
def list_devices(db: Session = Depends(get_db), _: User = Depends(current_user)):
    return [svc.device_dict(d) for d in db.scalars(select(Device).order_by(Device.id))]


@router.post("/devices", status_code=201)
def create_device(body: DeviceIn, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    if db.scalar(select(Device).where(Device.name == body.name)):
        raise HTTPException(409, "Bu isimde bir cihaz zaten var.")
    total = db.scalar(select(func.count(Device.id))) or 0
    if total >= get_settings().max_bulk_profiles * 4:
        raise HTTPException(409, "Azami profil sayısına ulaşıldı.")
    d = Device(**body.model_dump())
    db.add(d)
    db.commit()
    audit(db, request, "cihaz_olustur", d.name)
    return svc.device_dict(d)


@router.post("/devices/bulk", status_code=201)
def bulk_create(body: BulkIn, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    s = get_settings()
    if body.count > s.max_bulk_profiles:
        raise HTTPException(400, f"Tek seferde en fazla {s.max_bulk_profiles} profil oluşturulabilir.")
    prefix = body.prefix.strip() or "cihaz"
    if not NAME_RE.match(prefix):
        raise HTTPException(400, "Önek geçersiz.")
    existing = set(db.scalars(select(Device.name)))
    created, n = [], 1
    while len(created) < body.count:
        name = f"{prefix}-{n:03d}"
        n += 1
        if name in existing:
            continue
        data = body.template.model_dump()
        data["name"] = name
        d = Device(**data)
        db.add(d)
        created.append(d)
    db.commit()
    audit(db, request, "toplu_cihaz_olustur", prefix, f"{body.count} profil")
    return {"created": len(created), "note": "Profiller oluşturuldu. Profil oluşturmak kaynak tüketmez; "
                                              "cihazlar yalnızca başlatıldığında kaynak kullanır."}


@router.patch("/devices/{did}")
def update_device(did: int, body: DeviceUpdate, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    d = _get(db, did)
    data = body.model_dump(exclude_unset=True)
    hw = {"width", "height", "dpi", "ram_mb", "cpus", "android_version"}
    if hw & set(k for k, v in data.items() if v is not None) and d.status not in ("stopped", "error"):
        raise HTTPException(409, "Donanım ayarlarını değiştirmek için önce cihazı durdurun.")
    if data.get("name"):
        DeviceIn._name(data["name"])  # doğrula
        if db.scalar(select(Device).where(Device.name == data["name"], Device.id != did)):
            raise HTTPException(409, "Bu isimde bir cihaz zaten var.")
    if data.get("android_version") and data["android_version"] not in get_settings().android_version_list:
        raise HTTPException(400, "Desteklenmeyen Android sürümü.")
    if data.get("android_version") and data["android_version"] != d.android_version:
        # Farklı Android sürümü aynı /data birimini kullanamaz
        try:
            get_runtime().wipe_data(svc.spec_of(d))
        except Exception as e:  # noqa: BLE001
            raise HTTPException(500, f"Eski veri temizlenemedi: {e}")
    new_customer = data.get("customer_id")
    if body.clear_customer or (new_customer and new_customer != d.customer_id):
        # Müşteri değişince cihaz verisi silinir (müşteri verileri karışmasın)
        if d.status not in ("stopped", "error"):
            raise HTTPException(409, "Müşteri atamasını değiştirmek için önce cihazı durdurun (veri silinecek).")
        if new_customer and not db.get(Customer, new_customer):
            raise HTTPException(404, "Müşteri bulunamadı.")
        if d.customer_id is not None or new_customer:
            get_runtime().wipe_data(svc.spec_of(d))
            audit(db, request, "cihaz_veri_silindi", d.name, "müşteri değişimi")
    for k, v in data.items():
        if k in ("clear_group", "clear_customer") or v is None:
            continue
        setattr(d, k, v)
    if body.clear_group:
        d.group_id = None
    if body.clear_customer:
        d.customer_id = None
    db.commit()
    audit(db, request, "cihaz_guncelle", d.name)
    return svc.device_dict(d)


@router.post("/devices/{did}/start")
def start(did: int, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    d = _get(db, did)
    try:
        r = svc.request_start(did)
    except svc.DeviceError as e:
        audit(db, request, "cihaz_baslat_reddedildi", d.name, str(e))
        _err(e)
    audit(db, request, "cihaz_baslat", d.name)
    return r


@router.post("/devices/{did}/stop")
def stop(did: int, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    d = _get(db, did)
    try:
        svc.request_stop(did)
    except svc.DeviceError as e:
        _err(e)
    audit(db, request, "cihaz_durdur", d.name)
    return {"ok": True}


@router.post("/devices/{did}/restart")
def restart(did: int, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    d = _get(db, did)
    try:
        svc.restart(did)
    except svc.DeviceError as e:
        _err(e)
    audit(db, request, "cihaz_yeniden_baslat", d.name)
    return {"ok": True}


@router.post("/devices/{did}/wipe")
def wipe(did: int, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    d = _get(db, did)
    try:
        svc.wipe_device(did)
    except svc.DeviceError as e:
        _err(e)
    audit(db, request, "cihaz_veri_silindi", d.name)
    return {"ok": True}


@router.delete("/devices/{did}")
def delete(did: int, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    d = _get(db, did)
    name = d.name
    if d.status in svc.ACTIVE or d.status == "stopping":
        raise HTTPException(409, "Silmeden önce cihazı durdurun.")
    try:
        svc.delete_device(did)
    except svc.DeviceError as e:
        _err(e)
    audit(db, request, "cihaz_sil", name)
    return {"ok": True}


@router.post("/devices/bulk-action")
def bulk_action(body: BulkAction, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    results = {"ok": [], "failed": []}
    for did in body.ids:
        try:
            d = db.get(Device, did)
            if not d:
                raise svc.DeviceError("Cihaz bulunamadı.", 404)
            if body.action == "start":
                svc.request_start(did)
            elif body.action == "stop":
                svc.request_stop(did)
            elif body.action == "restart":
                svc.restart(did)
            elif body.action == "delete":
                if d.status in svc.ACTIVE or d.status == "stopping":
                    raise svc.DeviceError("Önce durdurun.")
                svc.delete_device(did)
            elif body.action == "group":
                if body.group_id is not None and not db.get(DeviceGroup, body.group_id):
                    raise svc.DeviceError("Grup bulunamadı.", 404)
                d.group_id = body.group_id
                db.commit()
            else:
                raise HTTPException(400, "Geçersiz işlem.")
            results["ok"].append(did)
        except svc.DeviceError as e:
            results["failed"].append({"id": did, "reason": str(e)})
            if body.action == "start" and "Güvenlik nedeniyle" in str(e):
                # Kaynak bittiyse kalanları denemeye gerek yok
                rest = body.ids[body.ids.index(did) + 1:]
                results["failed"] += [{"id": r, "reason": "Kaynak yetersiz olduğu için denenmedi."} for r in rest]
                break
    audit(db, request, f"toplu_{body.action}", f"{len(body.ids)} cihaz", f"başarılı={len(results['ok'])}")
    return results


# ---- Gruplar
@router.get("/groups")
def list_groups(db: Session = Depends(get_db), _: User = Depends(current_user)):
    return [{"id": g.id, "name": g.name, "color": g.color} for g in db.scalars(select(DeviceGroup).order_by(DeviceGroup.name))]


@router.post("/groups", status_code=201)
def create_group(body: GroupIn, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    if db.scalar(select(DeviceGroup).where(DeviceGroup.name == body.name)):
        raise HTTPException(409, "Bu isimde grup var.")
    g = DeviceGroup(name=body.name, color=body.color)
    db.add(g)
    db.commit()
    audit(db, request, "grup_olustur", g.name)
    return {"id": g.id, "name": g.name, "color": g.color}


@router.delete("/groups/{gid}")
def delete_group(gid: int, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    g = db.get(DeviceGroup, gid)
    if not g:
        raise HTTPException(404, "Grup bulunamadı.")
    for d in db.scalars(select(Device).where(Device.group_id == gid)):
        d.group_id = None
    db.delete(g)
    db.commit()
    audit(db, request, "grup_sil", g.name)
    return {"ok": True}


# ---- Ekran ve kontrol
def _adb_for(d: Device):  # noqa: ANN202
    if d.status != "running" or not d.adb_serial:
        raise HTTPException(409, "Cihaz çalışmıyor.")
    return get_runtime().adb(d.adb_serial)


@router.get("/devices/{did}/screenshot")
def screenshot(did: int, download: bool = False, db: Session = Depends(get_db), _: User = Depends(current_user)):
    d = _get(db, did)
    try:
        png = _adb_for(d).screencap_png()
    except AdbError as e:
        raise HTTPException(502, str(e))
    headers = {"Cache-Control": "no-store"}
    if download:
        headers["Content-Disposition"] = f'attachment; filename="{d.name}-{int(time.time())}.png"'
    return Response(png, media_type="image/png", headers=headers)


@router.post("/devices/{did}/input")
def device_input(did: int, body: InputIn, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    d = _get(db, did)
    adb = _adb_for(d)

    def px(x: float | None, y: float | None) -> tuple[int, int]:
        if x is None or y is None:
            raise HTTPException(400, "Koordinat gerekli.")
        if body.normalized:
            if not (0 <= x <= 1 and 0 <= y <= 1):
                raise HTTPException(400, "Normalleştirilmiş koordinat 0-1 arası olmalı.")
            return int(x * d.width), int(y * d.height)
        return int(x), int(y)

    try:
        if body.kind == "tap":
            adb.tap(*px(body.x, body.y))
        elif body.kind == "swipe":
            adb.swipe(*px(body.x, body.y), *px(body.x2, body.y2), 300)
        elif body.kind == "text":
            if not body.text:
                raise HTTPException(400, "Metin gerekli.")
            adb.text(body.text)
        elif body.kind == "key":
            adb.keyevent(body.key or "")
        else:
            raise HTTPException(400, "Geçersiz giriş türü.")
    except AdbError as e:
        raise HTTPException(502, str(e))
    return {"ok": True}


class RecordIn(BaseModel):
    seconds: int = Field(10, ge=1, le=180)


@router.post("/devices/{did}/record")
def record(did: int, body: RecordIn, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    d = _get(db, did)
    adb = _adb_for(d)
    dest = get_settings().data_dir / "recordings" / f"{d.id}-{int(time.time())}.mp4"
    try:
        adb.screenrecord(body.seconds, dest)
    except AdbError as e:
        raise HTTPException(502, str(e))
    audit(db, request, "ekran_kaydi", d.name, f"{body.seconds} sn")
    return {"file": dest.name}


@router.get("/recordings/{name}")
def get_recording(name: str, _: User = Depends(current_user)):
    if not re.match(r"^\d+-\d+\.mp4$", name):
        raise HTTPException(400, "Geçersiz dosya.")
    p = get_settings().data_dir / "recordings" / name
    if not p.exists():
        raise HTTPException(404, "Kayıt bulunamadı.")
    return FileResponse(p, media_type="video/mp4", filename=name)


@router.get("/devices/{did}/packages")
def packages(did: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    try:
        return _adb_for(_get(db, did)).packages()
    except AdbError as e:
        raise HTTPException(502, str(e))


@router.get("/devices/{did}/logcat")
def logcat(did: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    try:
        out = _adb_for(_get(db, did)).logcat_dump()
    except AdbError as e:
        raise HTTPException(502, str(e))
    return Response(out[-500_000:], media_type="text/plain; charset=utf-8")
