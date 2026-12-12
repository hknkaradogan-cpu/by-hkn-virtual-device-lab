"""ADB tabanlı otomatik test yürütücüsü.

Her adımın sonucu, logcat ve ekran görüntüleri gerçek cihazdan alınır ve TestRun kaydına yazılır.
Raporlar YALNIZCA bu kayıtlardan üretilir.
"""
from __future__ import annotations

import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..config import get_settings
from ..db import SessionLocal
from ..models import ApkFile, Bug, Device, TestRun, TestScenario, utcnow
from .adb import AdbError, find_crashes
from .events import bus
from .runtime import get_runtime

log = logging.getLogger("byhkn.tests")
_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="byhkn-test")
_device_locks: dict[int, threading.Lock] = {}
_locks_guard = threading.Lock()

STEP_TYPES = {
    "install": "APK kur",
    "launch": "Uygulamayı başlat",
    "wait": "Bekle (sn)",
    "tap": "Koordinata dokun",
    "tap_text": "Metne dokun",
    "swipe": "Kaydır",
    "text": "Metin yaz",
    "key": "Tuşa bas",
    "screenshot": "Ekran görüntüsü",
    "assert_running": "Uygulama çalışıyor mu?",
    "assert_text": "Ekranda metin var mı?",
    "monkey": "Rastgele stres testi (monkey)",
    "force_stop": "Uygulamayı kapat",
    "uninstall": "Uygulamayı kaldır",
}

DEFAULT_STEPS = [
    {"type": "install"},
    {"type": "launch"},
    {"type": "wait", "seconds": 6},
    {"type": "screenshot"},
    {"type": "assert_running"},
    {"type": "monkey", "events": 300},
    {"type": "wait", "seconds": 2},
    {"type": "assert_running"},
    {"type": "screenshot"},
]


def validate_steps(steps: list) -> list[dict]:
    if not isinstance(steps, list) or not steps:
        raise ValueError("Senaryo en az bir adım içermeli.")
    if len(steps) > 200:
        raise ValueError("Senaryo en fazla 200 adım içerebilir.")
    out = []
    for i, st in enumerate(steps, 1):
        if not isinstance(st, dict) or st.get("type") not in STEP_TYPES:
            raise ValueError(f"{i}. adım geçersiz. Geçerli türler: {', '.join(STEP_TYPES)}")
        t = st["type"]
        if t == "wait" and not (0 < float(st.get("seconds", 0)) <= 300):
            raise ValueError(f"{i}. adım: bekleme 0-300 sn arası olmalı.")
        if t == "tap" and not all(isinstance(st.get(k), (int, float)) for k in ("x", "y")):
            raise ValueError(f"{i}. adım: tap için x ve y gerekli.")
        if t == "swipe" and not all(isinstance(st.get(k), (int, float)) for k in ("x1", "y1", "x2", "y2")):
            raise ValueError(f"{i}. adım: swipe için x1,y1,x2,y2 gerekli.")
        if t in ("tap_text", "assert_text", "text") and not str(st.get("text", st.get("value", ""))).strip():
            raise ValueError(f"{i}. adım: metin gerekli.")
        if t == "key" and not st.get("key"):
            raise ValueError(f"{i}. adım: tuş kodu gerekli (örn. KEYCODE_BACK).")
        out.append(st)
    return out


def _lock_for(device_id: int) -> threading.Lock:
    with _locks_guard:
        return _device_locks.setdefault(device_id, threading.Lock())


_BOUNDS = re.compile(r'text="([^"]*)"[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"')


def find_text_center(ui_xml: str, text: str) -> tuple[int, int] | None:
    for m in _BOUNDS.finditer(ui_xml):
        if text.lower() in m.group(1).lower():
            x1, y1, x2, y2 = map(int, m.groups()[1:])
            return (x1 + x2) // 2, (y1 + y2) // 2
    return None


def enqueue_run(run_id: int) -> None:
    _pool.submit(execute_run, run_id)


def execute_run(run_id: int) -> None:
    s = get_settings()
    rt = get_runtime()
    with SessionLocal() as db:
        run = db.get(TestRun, run_id)
        if not run:
            return
        dev = db.get(Device, run.device_id) if run.device_id else None
        apk = db.get(ApkFile, run.apk_id) if run.apk_id else None
        scen = db.get(TestScenario, run.scenario_id) if run.scenario_id else None
        steps = scen.steps if scen else DEFAULT_STEPS
        if not dev or dev.status != "running" or not dev.adb_serial:
            run.status = "error"
            run.summary = "Test başlatılamadı: cihaz çalışmıyor."
            run.finished_at = utcnow()
            db.commit()
            bus.publish({"type": "test_run", "id": run.id, "status": run.status})
            return
        serial, device_id = dev.adb_serial, dev.id
        pkg = apk.package_name if apk else ""
        activity = apk.launch_activity if apk else ""
        apk_path = Path(apk.stored_path) if apk else None
        project_id = run.project_id

    lock = _lock_for(device_id)
    if not lock.acquire(blocking=False):
        _finish(run_id, "error", [], False, "", [], "Bu cihazda başka bir test çalışıyor.")
        return
    results: list[dict] = []
    artifacts: list[dict] = []
    crash_blocks: list[str] = []
    out_dir = s.data_dir / "runs" / str(run_id)
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        with SessionLocal() as db:
            r = db.get(TestRun, run_id)
            r.status = "running"
            r.started_at = utcnow()
            r.simulated = rt.simulated
            db.commit()
        bus.publish({"type": "test_run", "id": run_id, "status": "running"})
        adb = rt.adb(serial)
        adb.logcat_clear()
        for idx, st in enumerate(steps, 1):
            t0 = time.time()
            ok, detail = True, ""
            try:
                detail = _do_step(adb, st, pkg, activity, apk_path, out_dir, idx, artifacts)
            except (AdbError, ValueError, OSError) as e:
                ok, detail = False, str(e)[:1000]
            results.append({"index": idx, "type": st["type"], "label": STEP_TYPES[st["type"]], "params": st,
                            "ok": ok, "detail": detail, "seconds": round(time.time() - t0, 2)})
            bus.publish({"type": "test_step", "run_id": run_id, "index": idx, "ok": ok})
            if not ok and st["type"] in ("install", "launch"):
                break  # sonraki adımlar anlamsız
        logcat = adb.logcat_dump()
        log_path = out_dir / "logcat.txt"
        log_path.write_text(logcat, encoding="utf-8")
        crash_blocks = find_crashes(logcat, pkg)
        passed = all(r["ok"] for r in results) and not crash_blocks
        summary = (f"{sum(r['ok'] for r in results)}/{len(results)} adım başarılı. "
                   f"{'Çökme/ANR tespit edildi: ' + str(len(crash_blocks)) if crash_blocks else 'Çökme tespit edilmedi.'}")
        if rt.simulated:
            summary = "[SİMÜLASYON — gerçek cihaz testi DEĞİLDİR] " + summary
        _finish(run_id, "passed" if passed else "failed", results, bool(crash_blocks), str(log_path), artifacts, summary)
        if crash_blocks and not rt.simulated:
            with SessionLocal() as db:
                for blk in crash_blocks[:10]:
                    first = blk.splitlines()[0][:150]
                    sev = "yuksek" if " ANR in " in blk else "kritik"
                    db.add(Bug(project_id=project_id, test_run_id=run_id, title=f"Otomatik tespit: {first}",
                               description=blk, severity=sev, source="otomatik"))
                db.commit()
    except Exception as e:  # noqa: BLE001
        log.exception("Test %s hatası", run_id)
        _finish(run_id, "error", results, False, "", artifacts, f"Yürütme hatası: {e}")
    finally:
        lock.release()


def _do_step(adb, st: dict, pkg: str, activity: str, apk_path: Path | None, out_dir: Path, idx: int, artifacts: list) -> str:  # noqa: ANN001,C901
    t = st["type"]
    if t == "install":
        if not apk_path or not apk_path.exists():
            raise ValueError("Bu test için APK seçilmedi veya dosya bulunamadı.")
        out = adb.install(apk_path)
        if "Success" not in out:
            raise AdbError(out.strip()[:500])
        return out.strip()[:300]
    if t == "launch":
        if not pkg:
            raise ValueError("Paket adı bilinmiyor.")
        out = adb.launch(pkg, activity)
        if "Error" in out or "No activities found" in out:
            raise AdbError(out.strip()[:500])
        return out.strip()[:300]
    if t == "wait":
        time.sleep(float(st["seconds"]))
        return f"{st['seconds']} sn beklendi"
    if t == "tap":
        adb.tap(st["x"], st["y"])
        return f"({st['x']},{st['y']})"
    if t == "tap_text":
        xy = find_text_center(adb.ui_dump(), st["text"])
        if not xy:
            raise AdbError(f"Ekranda '{st['text']}' bulunamadı.")
        adb.tap(*xy)
        return f"'{st['text']}' → {xy}"
    if t == "swipe":
        adb.swipe(st["x1"], st["y1"], st["x2"], st["y2"], int(st.get("ms", 300)))
        return "kaydırıldı"
    if t == "text":
        adb.text(str(st.get("text", st.get("value", ""))))
        return "yazıldı"
    if t == "key":
        adb.keyevent(st["key"])
        return str(st["key"])
    if t == "screenshot":
        p = out_dir / f"adim{idx:03d}.png"
        p.write_bytes(adb.screencap_png())
        artifacts.append({"kind": "screenshot", "path": str(p), "step": idx})
        return p.name
    if t == "assert_running":
        pid = adb.pidof(pkg) if pkg else ""
        if not pid:
            raise AdbError("Uygulama çalışmıyor (çökmüş veya kapanmış olabilir).")
        return f"PID {pid}"
    if t == "assert_text":
        if st["text"].lower() not in adb.ui_dump().lower():
            raise AdbError(f"Ekranda '{st['text']}' yok.")
        return "bulundu"
    if t == "monkey":
        out = adb.monkey(pkg, int(st.get("events", 200)), int(st.get("seed", 42)))
        if "Monkey aborted" in out or "CRASH" in out:
            raise AdbError("Monkey sırasında çökme: " + out[-500:])
        return out.strip().splitlines()[-1][:200] if out.strip() else "tamam"
    if t == "force_stop":
        adb.force_stop(pkg)
        return "kapatıldı"
    if t == "uninstall":
        return adb.uninstall(pkg).strip()[:200]
    raise ValueError(f"Bilinmeyen adım: {t}")


def _finish(run_id: int, status: str, results: list, crash: bool, log_path: str, artifacts: list, summary: str) -> None:
    with SessionLocal() as db:
        r = db.get(TestRun, run_id)
        if not r:
            return
        r.status = status
        r.step_results = results
        r.crash_detected = crash
        r.logcat_path = log_path
        r.artifacts = artifacts
        r.summary = summary
        r.finished_at = utcnow()
        db.commit()
    bus.publish({"type": "test_run", "id": run_id, "status": status})
