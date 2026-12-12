"""APK merkezi, test senaryoları, test çalıştırmaları ve raporlar."""
from __future__ import annotations

import re
import secrets
import shutil
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..config import get_settings
from ..db import get_db
from ..models import ApkFile, Bug, Customer, Device, Project, TestRun, TestScenario, User
from ..security import current_user
from ..services import testrunner
from ..services.adb import AdbError
from ..services.apk import ApkValidationError, inspect_apk, sha256_file, validate_apk_file
from ..services.report import ReportError, build_project_report
from ..services.runtime import get_runtime

router = APIRouter(prefix="/api", tags=["testing"])


def apk_dict(a: ApkFile) -> dict:
    return {"id": a.id, "customer_id": a.customer_id, "project_id": a.project_id, "original_name": a.original_name,
            "sha256": a.sha256, "size_bytes": a.size_bytes, "package_name": a.package_name,
            "version_name": a.version_name, "min_sdk": a.min_sdk, "launch_activity": a.launch_activity,
            "permissions": a.permissions, "risk_notes": a.risk_notes, "uploaded_at": a.uploaded_at.isoformat()}


def run_dict(r: TestRun, full: bool = False) -> dict:
    d = {"id": r.id, "project_id": r.project_id, "scenario_id": r.scenario_id, "apk_id": r.apk_id,
         "device_id": r.device_id, "device": r.device_snapshot, "status": r.status, "simulated": r.simulated,
         "crash_detected": r.crash_detected, "summary": r.summary,
         "started_at": r.started_at.isoformat() if r.started_at else None,
         "finished_at": r.finished_at.isoformat() if r.finished_at else None}
    if full:
        d["step_results"] = r.step_results
        d["artifacts"] = [{"kind": a["kind"], "step": a.get("step"), "name": Path(a["path"]).name} for a in r.artifacts or []]
        d["has_logcat"] = bool(r.logcat_path) and Path(r.logcat_path).exists()
    return d


# ---------------------------------------------------------------- APK
@router.post("/apks", status_code=201)
async def upload_apk(request: Request, customer_id: int = Form(...), project_id: int | None = Form(None),
                     file: UploadFile = File(...), db: Session = Depends(get_db), _: User = Depends(current_user)):
    s = get_settings()
    if not db.get(Customer, customer_id):
        raise HTTPException(404, "Müşteri bulunamadı.")
    if project_id:
        p = db.get(Project, project_id)
        if not p or p.customer_id != customer_id:
            raise HTTPException(400, "Proje bu müşteriye ait değil.")
    name = Path(file.filename or "uygulama.apk").name
    if not name.lower().endswith(".apk"):
        raise HTTPException(400, "Yalnızca .apk dosyaları yüklenebilir.")
    # Müşteri başına ayrı klasör (veri izolasyonu)
    cdir = s.data_dir / "apks" / f"musteri-{customer_id}"
    cdir.mkdir(parents=True, exist_ok=True)
    tmp = cdir / f".yukleniyor-{secrets.token_hex(8)}"
    limit = s.max_apk_mb * 2**20
    size = 0
    with tmp.open("wb") as f:
        while chunk := await file.read(1 << 20):
            size += len(chunk)
            if size > limit:
                f.close()
                tmp.unlink(missing_ok=True)
                raise HTTPException(413, f"Dosya çok büyük (en fazla {s.max_apk_mb} MB).")
            f.write(chunk)
    try:
        validate_apk_file(tmp, s.max_apk_mb)
    except ApkValidationError as e:
        tmp.unlink(missing_ok=True)
        raise HTTPException(400, str(e))
    digest = sha256_file(tmp)
    final = cdir / f"{digest[:16]}.apk"
    shutil.move(tmp, final)
    final.chmod(0o640)
    info = inspect_apk(final)
    safe_name = re.sub(r"[^\w.\- ]", "_", name)[:200]
    a = ApkFile(customer_id=customer_id, project_id=project_id, original_name=safe_name, stored_path=str(final),
                sha256=digest, size_bytes=size, package_name=info["package_name"], version_name=info["version_name"],
                min_sdk=info["min_sdk"], launch_activity=info["launch_activity"], permissions=info["permissions"],
                risk_notes=info["risk_notes"])
    db.add(a)
    db.commit()
    audit(db, request, "apk_yukle", safe_name, f"sha256={digest} paket={a.package_name}")
    return apk_dict(a)


@router.get("/apks")
def list_apks(customer_id: int | None = None, project_id: int | None = None, db: Session = Depends(get_db),
              _: User = Depends(current_user)):
    q = select(ApkFile).order_by(ApkFile.id.desc())
    if customer_id:
        q = q.where(ApkFile.customer_id == customer_id)
    if project_id:
        q = q.where(ApkFile.project_id == project_id)
    return [apk_dict(a) for a in db.scalars(q)]


@router.delete("/apks/{aid}")
def delete_apk(aid: int, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    a = db.get(ApkFile, aid)
    if not a:
        raise HTTPException(404, "APK bulunamadı.")
    others = db.scalars(select(ApkFile).where(ApkFile.stored_path == a.stored_path, ApkFile.id != aid)).first()
    if not others:
        Path(a.stored_path).unlink(missing_ok=True)
    db.delete(a)
    db.commit()
    audit(db, request, "apk_sil", a.original_name)
    return {"ok": True}


def _running_device(db: Session, did: int) -> Device:
    d = db.get(Device, did)
    if not d:
        raise HTTPException(404, "Cihaz bulunamadı.")
    if d.status != "running" or not d.adb_serial:
        raise HTTPException(409, "Cihaz çalışmıyor.")
    return d


def _check_isolation(d: Device, a: ApkFile) -> None:
    if d.customer_id is not None and d.customer_id != a.customer_id:
        raise HTTPException(403, "Bu cihaz başka bir müşteriye atanmış. Müşteri verileri karışmaması için işlem reddedildi.")


class AppAction(BaseModel):
    device_id: int


@router.post("/apks/{aid}/install")
def install_apk(aid: int, body: AppAction, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    a = db.get(ApkFile, aid)
    if not a:
        raise HTTPException(404, "APK bulunamadı.")
    d = _running_device(db, body.device_id)
    _check_isolation(d, a)
    try:
        out = get_runtime().adb(d.adb_serial).install(Path(a.stored_path))
    except AdbError as e:
        audit(db, request, "apk_kur_hata", f"{a.original_name} → {d.name}", str(e))
        raise HTTPException(502, f"Kurulum başarısız: {e}")
    if "Success" not in out:
        raise HTTPException(502, f"Kurulum başarısız: {out[:300]}")
    audit(db, request, "apk_kur", f"{a.original_name} → {d.name}")
    return {"ok": True, "output": out.strip()[:300]}


class PkgAction(BaseModel):
    device_id: int
    package: str
    activity: str = ""


@router.post("/apps/uninstall")
def uninstall(body: PkgAction, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    d = _running_device(db, body.device_id)
    try:
        out = get_runtime().adb(d.adb_serial).uninstall(body.package)
    except AdbError as e:
        raise HTTPException(400, str(e))
    audit(db, request, "uygulama_kaldir", f"{body.package} @ {d.name}")
    return {"ok": "Success" in out, "output": out.strip()[:300]}


@router.post("/apps/launch")
def launch(body: PkgAction, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    d = _running_device(db, body.device_id)
    try:
        out = get_runtime().adb(d.adb_serial).launch(body.package, body.activity)
    except AdbError as e:
        raise HTTPException(400, str(e))
    audit(db, request, "uygulama_baslat", f"{body.package} @ {d.name}")
    return {"ok": True, "output": out.strip()[:500]}


# ---------------------------------------------------------------- Senaryolar
class ScenarioIn(BaseModel):
    project_id: int
    name: str = Field(min_length=1, max_length=160)
    description: str = Field("", max_length=5000)
    steps: list[dict]


@router.get("/scenarios/step-types")
def step_types(_: User = Depends(current_user)):
    return {"types": testrunner.STEP_TYPES, "default_steps": testrunner.DEFAULT_STEPS}


@router.get("/scenarios")
def scenarios(project_id: int | None = None, db: Session = Depends(get_db), _: User = Depends(current_user)):
    q = select(TestScenario).order_by(TestScenario.id.desc())
    if project_id:
        q = q.where(TestScenario.project_id == project_id)
    return [{"id": s.id, "project_id": s.project_id, "name": s.name, "description": s.description, "steps": s.steps}
            for s in db.scalars(q)]


@router.post("/scenarios", status_code=201)
def create_scenario(body: ScenarioIn, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    if not db.get(Project, body.project_id):
        raise HTTPException(404, "Proje bulunamadı.")
    try:
        steps = testrunner.validate_steps(body.steps)
    except (ValueError, TypeError) as e:
        raise HTTPException(400, str(e))
    sc = TestScenario(project_id=body.project_id, name=body.name, description=body.description, steps=steps)
    db.add(sc)
    db.commit()
    audit(db, request, "senaryo_olustur", sc.name)
    return {"id": sc.id, "project_id": sc.project_id, "name": sc.name, "description": sc.description, "steps": sc.steps}


@router.put("/scenarios/{sid}")
def update_scenario(sid: int, body: ScenarioIn, db: Session = Depends(get_db), _: User = Depends(current_user)):
    sc = db.get(TestScenario, sid)
    if not sc:
        raise HTTPException(404, "Senaryo bulunamadı.")
    if sc.project_id != body.project_id:
        raise HTTPException(400, "Senaryo başka projeye taşınamaz.")
    try:
        sc.steps = testrunner.validate_steps(body.steps)
    except (ValueError, TypeError) as e:
        raise HTTPException(400, str(e))
    sc.name, sc.description = body.name, body.description
    db.commit()
    return {"id": sc.id, "name": sc.name, "steps": sc.steps}


@router.delete("/scenarios/{sid}")
def delete_scenario(sid: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    sc = db.get(TestScenario, sid)
    if sc:
        db.delete(sc)
        db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- Test çalıştırma
class RunIn(BaseModel):
    project_id: int
    apk_id: int
    device_ids: list[int] = Field(min_length=1, max_length=200)  # birden çok cihaz = uyumluluk matrisi
    scenario_id: int | None = None


@router.post("/test-runs", status_code=202)
def create_runs(body: RunIn, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    p = db.get(Project, body.project_id)
    if not p:
        raise HTTPException(404, "Proje bulunamadı.")
    a = db.get(ApkFile, body.apk_id)
    if not a or a.customer_id != p.customer_id:
        raise HTTPException(400, "APK bu projenin müşterisine ait değil.")
    if body.scenario_id:
        sc = db.get(TestScenario, body.scenario_id)
        if not sc or sc.project_id != p.id:
            raise HTTPException(400, "Senaryo bu projeye ait değil.")
    created, skipped = [], []
    for did in dict.fromkeys(body.device_ids):
        d = db.get(Device, did)
        if not d:
            skipped.append({"id": did, "reason": "Cihaz bulunamadı."})
            continue
        if d.status != "running":
            skipped.append({"id": did, "reason": f"{d.name} çalışmıyor."})
            continue
        if d.customer_id is not None and d.customer_id != p.customer_id:
            skipped.append({"id": did, "reason": f"{d.name} başka müşteriye atanmış."})
            continue
        r = TestRun(project_id=p.id, scenario_id=body.scenario_id, apk_id=a.id, device_id=d.id,
                    simulated=d.simulated,
                    device_snapshot={"id": d.id, "name": d.name, "android_version": d.android_version,
                                     "width": d.width, "height": d.height, "dpi": d.dpi, "ram_mb": d.ram_mb})
        db.add(r)
        db.commit()
        created.append(r.id)
        testrunner.enqueue_run(r.id)
    audit(db, request, "test_baslat", p.name, f"çalıştırmalar={created} atlanan={len(skipped)}")
    if not created:
        raise HTTPException(409, {"message": "Hiçbir cihazda test başlatılamadı.", "skipped": skipped})
    return {"run_ids": created, "skipped": skipped}


@router.get("/test-runs")
def list_runs(project_id: int | None = None, db: Session = Depends(get_db), _: User = Depends(current_user)):
    q = select(TestRun).order_by(TestRun.id.desc()).limit(500)
    if project_id:
        q = q.where(TestRun.project_id == project_id)
    return [run_dict(r) for r in db.scalars(q)]


@router.get("/test-runs/{rid}")
def get_run(rid: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    r = db.get(TestRun, rid)
    if not r:
        raise HTTPException(404, "Test kaydı bulunamadı.")
    return run_dict(r, full=True)


@router.get("/test-runs/{rid}/logcat")
def run_logcat(rid: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    r = db.get(TestRun, rid)
    if not r or not r.logcat_path or not Path(r.logcat_path).exists():
        raise HTTPException(404, "Logcat kaydı yok.")
    return FileResponse(r.logcat_path, media_type="text/plain; charset=utf-8", filename=f"test-{rid}-logcat.txt")


@router.get("/test-runs/{rid}/artifacts/{name}")
def run_artifact(rid: int, name: str, db: Session = Depends(get_db), _: User = Depends(current_user)):
    r = db.get(TestRun, rid)
    if not r or not re.match(r"^[\w\-]+\.(png|mp4)$", name):
        raise HTTPException(404, "Bulunamadı.")
    for a in r.artifacts or []:
        if Path(a["path"]).name == name and Path(a["path"]).exists():
            return FileResponse(a["path"])
    raise HTTPException(404, "Bulunamadı.")


# ---------------------------------------------------------------- Rapor
@router.get("/projects/{pid}/report.pdf")
def project_report(pid: int, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    p = db.get(Project, pid)
    if not p:
        raise HTTPException(404, "Proje bulunamadı.")
    runs = list(db.scalars(select(TestRun).where(TestRun.project_id == pid).order_by(TestRun.id)))
    bugs = list(db.scalars(select(Bug).where(Bug.project_id == pid)))
    out = get_settings().data_dir / "reports" / f"proje-{pid}.pdf"
    try:
        build_project_report(p, p.customer, runs, bugs, out)
    except ReportError as e:
        raise HTTPException(409, str(e))
    audit(db, request, "rapor_olustur", p.name)
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", p.name)[:60]
    return Response(out.read_bytes(), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="BY-HKN-Rapor-{safe}.pdf"'})
