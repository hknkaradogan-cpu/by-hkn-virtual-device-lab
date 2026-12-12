"""WebSocket: canlı olaylar ve uyarlanabilir ekran akışı.

Ekran akışı kaynağa göre ayarlanır:
- Izgara modu: küçük (240 px), düşük kalite, ~1 kare/sn
- Odak modu: 720 px, daha yüksek kalite, ~4 kare/sn
- Toplam akış sayısı BYHKN_STREAM_MAX_ACTIVE ile sınırlıdır
- Sunucu CPU'su yükseldikçe kare hızı otomatik düşer
"""
from __future__ import annotations

import asyncio
import io
import threading

import psutil
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi.exceptions import HTTPException

from ..config import get_settings
from ..db import SessionLocal
from ..models import Device
from ..security import decode_token
from ..services.adb import AdbError
from ..services.events import bus
from ..services.runtime import get_runtime

router = APIRouter()
_active = 0
_active_lock = threading.Lock()


def _auth(token: str) -> bool:
    if not token:
        return False
    with SessionLocal() as db:
        try:
            decode_token(db, token)
            return True
        except HTTPException:
            return False


async def _accept_authed(ws: WebSocket) -> bool:
    """Bağlantıyı kabul eder; ilk mesaj {"token": "..."} olmalı (belirteç URL/loglarda görünmez)."""
    await ws.accept()
    try:
        msg = await asyncio.wait_for(ws.receive_json(), timeout=5)
    except Exception:  # noqa: BLE001
        await ws.close(code=4401)
        return False
    if not isinstance(msg, dict) or not _auth(str(msg.get("token", ""))):
        await ws.close(code=4401)
        return False
    return True


@router.websocket("/ws/events")
async def events_ws(ws: WebSocket):
    if not await _accept_authed(ws):
        return
    q = bus.subscribe()
    try:
        while True:
            ev = await q.get()
            await ws.send_json(ev)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        bus.unsubscribe(q)


def _encode(png: bytes, width: int, quality: int) -> bytes:
    from PIL import Image  # noqa: PLC0415

    img = Image.open(io.BytesIO(png)).convert("RGB")
    if img.width > width:
        img = img.resize((width, int(img.height * width / img.width)), Image.BILINEAR)
    out = io.BytesIO()
    img.save(out, "JPEG", quality=quality, optimize=False)
    return out.getvalue()


def stream_params(mode: str, active: int, cpu: float) -> tuple[int, int, float]:
    s = get_settings()
    if mode == "focus":
        width, quality, fps = s.stream_focus_width, 70, s.stream_focus_fps
    else:
        width, quality, fps = s.stream_grid_width, 45, s.stream_grid_fps
    # Çok sayıda akışta ızgara karelerini seyrelt
    if mode != "focus" and active > 8:
        fps = fps * 8 / active
    if cpu > 85:
        fps /= 3
    elif cpu > 70:
        fps /= 2
    return width, quality, max(fps, 0.2)


@router.websocket("/ws/screen/{device_id}")
async def screen_ws(ws: WebSocket, device_id: int):
    global _active
    if not await _accept_authed(ws):
        return
    mode = "focus" if ws.query_params.get("mode") == "focus" else "grid"
    with _active_lock:
        if _active >= get_settings().stream_max_active:
            full = True
        else:
            full = False
            _active += 1
    if full:
        await ws.send_json({"type": "error", "message": f"Eşzamanlı ekran akışı sınırına ulaşıldı "
                                                       f"({get_settings().stream_max_active}). Sayfa başına daha az cihaz gösterin."})
        await ws.close(code=4429)
        return
    try:
        with SessionLocal() as db:
            d = db.get(Device, device_id)
            serial = d.adb_serial if d and d.status == "running" else ""
            simulated = bool(d and d.simulated)
        if not serial:
            await ws.send_json({"type": "error", "message": "Cihaz çalışmıyor."})
            return
        await ws.send_json({"type": "meta", "simulated": simulated, "mode": mode})
        adb = get_runtime().adb(serial)
        fails = 0
        while True:
            width, quality, fps = stream_params(mode, _active, psutil.cpu_percent(interval=None))
            try:
                png = await asyncio.to_thread(adb.screencap_png)
                jpg = await asyncio.to_thread(_encode, png, width, quality)
                await ws.send_bytes(jpg)
                fails = 0
            except AdbError as e:
                fails += 1
                if fails >= 5:
                    await ws.send_json({"type": "error", "message": f"Ekran alınamıyor: {e}"})
                    return
            await asyncio.sleep(1 / fps)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        with _active_lock:
            _active -= 1
