"""Cihaz yaşam döngüsü: başlat / önyükleme bekle / durdur / sil / durum uzlaştırma."""
from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select

from ..config import get_settings
from ..db import SessionLocal
from ..models import Device
from . import capacity
from .events import bus
from .hostcheck import run_host_check
from .runtime import DeviceSpec, get_runtime

log = logging.getLogger("byhkn.devices")

# Aynı anda en fazla 3 cihaz önyüklensin: önyükleme en yoğun CPU/disk anıdır.
_boot_pool = ThreadPoolExecutor(max_workers=3, thread_name_prefix="byhkn-boot")
_ops_pool = ThreadPoolExecutor(max_workers=6, thread_name_prefix="byhkn-ops")
_start_lock = threading.Lock()
_host_cache: tuple[float, bool, str] = (0.0, False, "")

ACTIVE = ("starting", "booting", "running")


class DeviceError(Exception):
    def __init__(self, message: str, code: int = 409):
        super().__init__(message)
        self.code = code


def spec_of(d: Device) -> DeviceSpec:
    return DeviceSpec(d.id, d.name, d.android_version, d.width, d.height, d.dpi, d.ram_mb, d.cpus)


def device_dict(d: Device) -> dict:
    return {
        "id": d.id, "name": d.name, "android_version": d.android_version, "width": d.width, "height": d.height,
        "dpi": d.dpi, "ram_mb": d.ram_mb, "cpus": d.cpus, "group_id": d.group_id, "customer_id": d.customer_id,
        "status": d.status, "status_message": d.status_message, "simulated": d.simulated,
        "adb_connected": bool(d.adb_serial) and d.status == "running", "last_boot_seconds": d.last_boot_seconds,
        "created_at": d.created_at.isoformat() if d.created_at else None,
    }


def _set_status(device_id: int, status: str, message: str = "", **extra) -> None:
    with SessionLocal() as db:
        d = db.get(Device, device_id)
        if not d:
            return
        d.status = status
        d.status_message = message
        for k, v in extra.items():
            setattr(d, k, v)
        db.commit()
        bus.publish({"type": "device", "device": device_dict(d)})


def host_ok() -> tuple[bool, str]:
    """Uyumluluk sonucunu 60 sn önbellekte tutar."""
    global _host_cache
    rt = get_runtime()
    if rt.simulated:
        return True, "simülasyon"
    now = time.time()
    if now - _host_cache[0] < 60:
        return _host_cache[1], _host_cache[2]
    rep = run_host_check()
    reasons = "; ".join(f"{c.title}: {c.detail}" for c in rep.checks if c.status == "fail" or (c.key == "binder" and c.status != "ok"))
    _host_cache = (now, rep.compatible, reasons)
    return rep.compatible, reasons


def reset_host_cache() -> None:
    global _host_cache
    _host_cache = (0.0, False, "")


def request_start(device_id: int) -> dict:
    """Kaynak ve uyumluluk kontrolünden sonra başlatmayı kuyruğa alır. Yetmiyorsa DeviceError."""
    ok, why = host_ok()
    if not ok:
        raise DeviceError("Bu sistem gerçek Android cihazı çalıştıramıyor: " + why, 412)
    with _start_lock, SessionLocal() as db:
        d = db.get(Device, device_id)
        if not d:
            raise DeviceError("Cihaz bulunamadı.", 404)
        if d.status in ACTIVE:
            raise DeviceError(f"Cihaz zaten '{d.status}' durumunda.")
        if d.status == "stopping":
            raise DeviceError("Cihaz durduruluyor, biraz bekleyin.")
        running = [(x.ram_mb, x.cpus) for x in db.scalars(select(Device).where(Device.status.in_(ACTIVE)))]
        dec = capacity.can_start(d.ram_mb, d.cpus, running)
        if not dec.allowed:
            raise DeviceError("Güvenlik nedeniyle başlatma reddedildi. " + dec.reason, 409)
        d.status = "starting"
        d.status_message = "Sırada: başlatılıyor"
        d.simulated = get_runtime().simulated
        db.commit()
        bus.publish({"type": "device", "device": device_dict(d)})
        spec = spec_of(d)
    _boot_pool.submit(_boot, spec)
    return {"queued": True, "capacity": capacity.to_dict(dec)}


def _boot(spec: DeviceSpec) -> None:
    rt = get_runtime()
    s = get_settings()
    t0 = time.time()
    try:
        _set_status(spec.id, "starting", "Konteyner oluşturuluyor")
        cid, serial = rt.start(spec)
        _set_status(spec.id, "booting", "Android önyükleniyor", container_id=cid, adb_serial=serial)
        deadline = t0 + s.boot_timeout_seconds
        connected = False
        while time.time() < deadline:
            if rt.state(spec) != "running":
                raise RuntimeError("Konteyner önyükleme sırasında kapandı. Son kayıtlar:\n" + rt.logs_tail(spec, 20))
            if not connected:
                connected = rt.connect_adb(serial)
            if connected and rt.adb(serial).boot_completed():
                took = round(time.time() - t0, 1)
                msg = "Çalışıyor" + (" (SİMÜLASYON — gerçek Android değil)" if rt.simulated else "")
                _set_status(spec.id, "running", msg, last_boot_seconds=took)
                return
            time.sleep(3)
        raise RuntimeError(f"Önyükleme {s.boot_timeout_seconds} sn içinde tamamlanmadı. Son kayıtlar:\n" + rt.logs_tail(spec, 20))
    except Exception as e:  # noqa: BLE001
        log.exception("Cihaz %s başlatılamadı", spec.id)
        try:
            rt.stop(spec)
        except Exception:  # noqa: BLE001
            pass
        _set_status(spec.id, "error", str(e)[:2000])


def request_stop(device_id: int) -> None:
    with SessionLocal() as db:
        d = db.get(Device, device_id)
        if not d:
            raise DeviceError("Cihaz bulunamadı.", 404)
        if d.status in ("stopped",):
            return
        d.status = "stopping"
        d.status_message = "Durduruluyor"
        db.commit()
        spec = spec_of(d)
        serial = d.adb_serial
    _ops_pool.submit(_stop, spec, serial)


def _stop(spec: DeviceSpec, serial: str) -> None:
    rt = get_runtime()
    try:
        if serial and not rt.simulated:
            from .adb import Adb  # noqa: PLC0415

            Adb.disconnect(serial)
        rt.stop(spec)
        _set_status(spec.id, "stopped", "Kapalı", adb_serial="")
    except Exception as e:  # noqa: BLE001
        _set_status(spec.id, "error", f"Durdurulamadı: {e}")


def restart(device_id: int) -> None:
    with SessionLocal() as db:
        d = db.get(Device, device_id)
        if not d:
            raise DeviceError("Cihaz bulunamadı.", 404)
        spec, serial = spec_of(d), d.adb_serial
        was_active = d.status in ACTIVE

    def _do() -> None:
        if was_active:
            _stop(spec, serial)
        try:
            request_start(spec.id)
        except DeviceError as e:
            _set_status(spec.id, "error", str(e))

    _ops_pool.submit(_do)


def delete_device(device_id: int) -> None:
    rt = get_runtime()
    with SessionLocal() as db:
        d = db.get(Device, device_id)
        if not d:
            raise DeviceError("Cihaz bulunamadı.", 404)
        spec = spec_of(d)
        try:
            rt.remove(spec, wipe_data=True)
        except Exception as e:  # noqa: BLE001
            raise DeviceError(f"Konteyner silinemedi: {e}", 500)
        db.delete(d)
        db.commit()
    bus.publish({"type": "device_deleted", "id": device_id})


def wipe_device(device_id: int) -> None:
    """Cihaz verisini sil (müşteriler arası izolasyon için). Cihaz kapalı olmalı."""
    with SessionLocal() as db:
        d = db.get(Device, device_id)
        if not d:
            raise DeviceError("Cihaz bulunamadı.", 404)
        if d.status in ACTIVE or d.status == "stopping":
            raise DeviceError("Veri silmek için önce cihazı durdurun.")
        get_runtime().wipe_data(spec_of(d))


def reconcile_once() -> None:
    """Veritabanı durumunu konteynerlerin gerçek durumuyla eşitle."""
    rt = get_runtime()
    with SessionLocal() as db:
        for d in db.scalars(select(Device).where(Device.status.in_(("running",)))):
            try:
                st = rt.state(spec_of(d))
            except Exception:  # noqa: BLE001
                continue
            if st != "running":
                d.status = "error" if st == "exited" else "stopped"
                d.status_message = "Konteyner beklenmedik şekilde kapandı." if st == "exited" else "Konteyner bulunamadı."
                d.adb_serial = ""
                db.commit()
                bus.publish({"type": "device", "device": device_dict(d)})


def recover_on_startup() -> None:
    """Sunucu yeniden başladığında yarıda kalan durumları düzelt."""
    with SessionLocal() as db:
        for d in db.scalars(select(Device).where(Device.status.in_(("starting", "booting", "stopping")))):
            d.status = "error"
            d.status_message = "Sunucu yeniden başlatıldı; işlem yarıda kaldı. Cihazı yeniden başlatın."
        db.commit()
    reconcile_once()


_stop_evt = threading.Event()


def start_reconciler(interval: float = 15.0) -> None:
    def loop() -> None:
        while not _stop_evt.wait(interval):
            try:
                reconcile_once()
            except Exception:  # noqa: BLE001
                log.exception("Uzlaştırma hatası")

    threading.Thread(target=loop, daemon=True, name="byhkn-reconciler").start()


def stop_reconciler() -> None:
    _stop_evt.set()
