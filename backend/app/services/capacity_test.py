"""Gerçek kapasite testi: geçici cihazları sırayla başlatır, her adımda kaynakları ölçer,
güvenlik sınırına veya hataya ulaşınca durur ve tüm geçici cihazları siler."""
from __future__ import annotations

import logging
import threading
import time

from ..db import SessionLocal
from ..models import CapacityTest, Device, utcnow
from . import capacity, devices
from .events import bus
from .runtime import get_runtime

log = logging.getLogger("byhkn.capacity")
_running = threading.Lock()
PREFIX = "kapasite-testi-"


def start_capacity_test(max_devices: int, android_version: str, ram_mb: int, cpus: float, width: int, height: int,
                        max_boot_seconds: float = 180) -> int:
    if not _running.acquire(blocking=False):
        raise devices.DeviceError("Zaten çalışan bir kapasite testi var.")
    with SessionLocal() as db:
        t = CapacityTest(simulated=get_runtime().simulated,
                         params=dict(max_devices=max_devices, android_version=android_version, ram_mb=ram_mb,
                                     cpus=cpus, width=width, height=height, max_boot_seconds=max_boot_seconds))
        db.add(t)
        db.commit()
        tid = t.id
    threading.Thread(target=_run, args=(tid,), daemon=True, name="byhkn-captest").start()
    return tid


def _wait_status(device_id: int, timeout: float) -> Device | None:
    end = time.time() + timeout
    while time.time() < end:
        with SessionLocal() as db:
            d = db.get(Device, device_id)
            if d and d.status in ("running", "error", "stopped"):
                return d
        time.sleep(2)
    return None


def _run(tid: int) -> None:
    created: list[int] = []
    samples: list[dict] = []
    stop_reason = ""
    try:
        with SessionLocal() as db:
            p = db.get(CapacityTest, tid).params
        for i in range(1, int(p["max_devices"]) + 1):
            with SessionLocal() as db:
                d = Device(name=f"{PREFIX}{tid}-{i}", android_version=p["android_version"], width=p["width"],
                           height=p["height"], ram_mb=p["ram_mb"], cpus=p["cpus"])
                db.add(d)
                db.commit()
                created.append(d.id)
                did = d.id
            try:
                devices.request_start(did)
            except devices.DeviceError as e:
                stop_reason = f"{i}. cihaz başlatılmadı: {e}"
                break
            d = _wait_status(did, p["max_boot_seconds"] + 60)
            res = capacity.host_resources()
            sample = {"n": i, "status": d.status if d else "timeout", "boot_seconds": d.last_boot_seconds if d else None,
                      "ram_available_mb": res.ram_available_mb, "cpu_percent": res.cpu_percent, "load": res.load_avg_1m}
            samples.append(sample)
            with SessionLocal() as db:
                t = db.get(CapacityTest, tid)
                t.samples = list(samples)
                db.commit()
            bus.publish({"type": "capacity_test", "id": tid, "sample": sample})
            if not d or d.status != "running":
                stop_reason = f"{i}. cihaz önyüklenemedi ({sample['status']})."
                break
            if d.last_boot_seconds and d.last_boot_seconds > p["max_boot_seconds"]:
                stop_reason = f"{i}. cihazın önyüklemesi {d.last_boot_seconds} sn sürdü (sınır {p['max_boot_seconds']})."
                break
        else:
            stop_reason = "İstenen azami cihaz sayısına ulaşıldı."
        ok = [s for s in samples if s["status"] == "running"]
        result = {"stable_concurrent": len(ok), "stop_reason": stop_reason,
                  "avg_boot_seconds": round(sum(s["boot_seconds"] or 0 for s in ok) / len(ok), 1) if ok else None}
        _close(tid, "completed", result)
    except Exception as e:  # noqa: BLE001
        log.exception("Kapasite testi hatası")
        _close(tid, "error", {"error": str(e), "stable_concurrent": None})
    finally:
        for did in created:
            try:
                devices.request_stop(did)
            except devices.DeviceError:
                pass
        time.sleep(5)
        for did in created:
            for _ in range(20):
                with SessionLocal() as db:
                    d = db.get(Device, did)
                    if not d or d.status in ("stopped", "error"):
                        break
                time.sleep(2)
            try:
                devices.delete_device(did)
            except devices.DeviceError:
                pass
        _running.release()


def _close(tid: int, status: str, result: dict) -> None:
    with SessionLocal() as db:
        t = db.get(CapacityTest, tid)
        t.status = status
        t.result = result
        t.finished_at = utcnow()
        db.commit()
    bus.publish({"type": "capacity_test", "id": tid, "status": status})
