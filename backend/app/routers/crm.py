"""Müşteri, proje, iş takibi ve hata kayıtları."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..db import get_db
from ..models import Bug, Customer, Project, ProjectTask, User
from ..security import current_user

router = APIRouter(prefix="/api", tags=["crm"])

PROJECT_STATUS = {"acik", "devam", "beklemede", "tamamlandi"}
SEVERITIES = {"kritik", "yuksek", "orta", "dusuk"}
BUG_STATUS = {"acik", "duzeltildi", "kapandi"}
TASK_STATUS = {"yapilacak", "yapiliyor", "bitti"}


class CustomerIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    contact_name: str = Field("", max_length=160)
    email: EmailStr | None = None
    phone: str = Field("", max_length=64)
    notes: str = Field("", max_length=5000)


class ProjectIn(BaseModel):
    customer_id: int
    name: str = Field(min_length=1, max_length=160)
    description: str = Field("", max_length=5000)
    status: str = "acik"
    due_date: str = Field("", max_length=16)


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    status: str = "yapilacak"


class BugIn(BaseModel):
    project_id: int
    title: str = Field(min_length=1, max_length=200)
    description: str = Field("", max_length=20000)
    severity: str = "orta"
    status: str = "acik"
    test_run_id: int | None = None


def cust_dict(c: Customer) -> dict:
    return {"id": c.id, "name": c.name, "contact_name": c.contact_name, "email": c.email, "phone": c.phone,
            "notes": c.notes, "created_at": c.created_at.isoformat(), "project_count": len(c.projects)}


def proj_dict(p: Project) -> dict:
    return {"id": p.id, "customer_id": p.customer_id, "customer_name": p.customer.name if p.customer else "",
            "name": p.name, "description": p.description, "status": p.status, "due_date": p.due_date,
            "created_at": p.created_at.isoformat()}


def bug_dict(b: Bug) -> dict:
    return {"id": b.id, "project_id": b.project_id, "test_run_id": b.test_run_id, "title": b.title,
            "description": b.description, "severity": b.severity, "status": b.status, "source": b.source,
            "created_at": b.created_at.isoformat()}


@router.get("/customers")
def customers(db: Session = Depends(get_db), _: User = Depends(current_user)):
    return [cust_dict(c) for c in db.scalars(select(Customer).order_by(Customer.name))]


@router.post("/customers", status_code=201)
def create_customer(body: CustomerIn, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    data = body.model_dump()
    data["email"] = data["email"] or ""
    c = Customer(**data)
    db.add(c)
    db.commit()
    audit(db, request, "musteri_olustur", c.name)
    return cust_dict(c)


@router.put("/customers/{cid}")
def update_customer(cid: int, body: CustomerIn, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    c = db.get(Customer, cid)
    if not c:
        raise HTTPException(404, "Müşteri bulunamadı.")
    for k, v in body.model_dump().items():
        setattr(c, k, v or "")
    db.commit()
    audit(db, request, "musteri_guncelle", c.name)
    return cust_dict(c)


@router.delete("/customers/{cid}")
def delete_customer(cid: int, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    c = db.get(Customer, cid)
    if not c:
        raise HTTPException(404, "Müşteri bulunamadı.")
    from ..models import ApkFile  # noqa: PLC0415
    from pathlib import Path  # noqa: PLC0415

    for a in db.scalars(select(ApkFile).where(ApkFile.customer_id == cid)):
        Path(a.stored_path).unlink(missing_ok=True)
    db.delete(c)
    db.commit()
    audit(db, request, "musteri_sil", c.name)
    return {"ok": True}


@router.get("/projects")
def projects(customer_id: int | None = None, db: Session = Depends(get_db), _: User = Depends(current_user)):
    q = select(Project).order_by(Project.id.desc())
    if customer_id:
        q = q.where(Project.customer_id == customer_id)
    return [proj_dict(p) for p in db.scalars(q)]


@router.post("/projects", status_code=201)
def create_project(body: ProjectIn, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    if not db.get(Customer, body.customer_id):
        raise HTTPException(404, "Müşteri bulunamadı.")
    if body.status not in PROJECT_STATUS:
        raise HTTPException(400, "Geçersiz proje durumu.")
    p = Project(**body.model_dump())
    db.add(p)
    db.commit()
    audit(db, request, "proje_olustur", p.name)
    return proj_dict(p)


@router.put("/projects/{pid}")
def update_project(pid: int, body: ProjectIn, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    p = db.get(Project, pid)
    if not p:
        raise HTTPException(404, "Proje bulunamadı.")
    if body.customer_id != p.customer_id:
        raise HTTPException(400, "Proje başka bir müşteriye taşınamaz (veri izolasyonu).")
    if body.status not in PROJECT_STATUS:
        raise HTTPException(400, "Geçersiz proje durumu.")
    for k, v in body.model_dump().items():
        setattr(p, k, v)
    db.commit()
    audit(db, request, "proje_guncelle", p.name)
    return proj_dict(p)


@router.delete("/projects/{pid}")
def delete_project(pid: int, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    p = db.get(Project, pid)
    if not p:
        raise HTTPException(404, "Proje bulunamadı.")
    db.delete(p)
    db.commit()
    audit(db, request, "proje_sil", p.name)
    return {"ok": True}


@router.get("/projects/{pid}/tasks")
def tasks(pid: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    return [{"id": t.id, "title": t.title, "status": t.status} for t in
            db.scalars(select(ProjectTask).where(ProjectTask.project_id == pid).order_by(ProjectTask.id))]


@router.post("/projects/{pid}/tasks", status_code=201)
def add_task(pid: int, body: TaskIn, db: Session = Depends(get_db), _: User = Depends(current_user)):
    if not db.get(Project, pid):
        raise HTTPException(404, "Proje bulunamadı.")
    if body.status not in TASK_STATUS:
        raise HTTPException(400, "Geçersiz görev durumu.")
    t = ProjectTask(project_id=pid, **body.model_dump())
    db.add(t)
    db.commit()
    return {"id": t.id, "title": t.title, "status": t.status}


@router.put("/tasks/{tid}")
def update_task(tid: int, body: TaskIn, db: Session = Depends(get_db), _: User = Depends(current_user)):
    t = db.get(ProjectTask, tid)
    if not t:
        raise HTTPException(404, "Görev bulunamadı.")
    if body.status not in TASK_STATUS:
        raise HTTPException(400, "Geçersiz görev durumu.")
    t.title, t.status = body.title, body.status
    db.commit()
    return {"id": t.id, "title": t.title, "status": t.status}


@router.delete("/tasks/{tid}")
def delete_task(tid: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    t = db.get(ProjectTask, tid)
    if t:
        db.delete(t)
        db.commit()
    return {"ok": True}


@router.get("/bugs")
def bugs(project_id: int | None = None, db: Session = Depends(get_db), _: User = Depends(current_user)):
    q = select(Bug).order_by(Bug.id.desc())
    if project_id:
        q = q.where(Bug.project_id == project_id)
    return [bug_dict(b) for b in db.scalars(q)]


@router.post("/bugs", status_code=201)
def create_bug(body: BugIn, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    if not db.get(Project, body.project_id):
        raise HTTPException(404, "Proje bulunamadı.")
    if body.severity not in SEVERITIES or body.status not in BUG_STATUS:
        raise HTTPException(400, "Geçersiz önem derecesi veya durum.")
    if body.test_run_id:
        from ..models import TestRun  # noqa: PLC0415

        r = db.get(TestRun, body.test_run_id)
        if not r or r.project_id != body.project_id:
            raise HTTPException(400, "Test kaydı bu projeye ait değil.")
    b = Bug(**body.model_dump(), source="manuel")
    db.add(b)
    db.commit()
    audit(db, request, "hata_olustur", b.title)
    return bug_dict(b)


@router.put("/bugs/{bid}")
def update_bug(bid: int, body: BugIn, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    b = db.get(Bug, bid)
    if not b:
        raise HTTPException(404, "Hata kaydı bulunamadı.")
    if body.project_id != b.project_id:
        raise HTTPException(400, "Hata kaydı başka projeye taşınamaz.")
    if body.severity not in SEVERITIES or body.status not in BUG_STATUS:
        raise HTTPException(400, "Geçersiz önem derecesi veya durum.")
    b.title, b.description, b.severity, b.status = body.title, body.description, body.severity, body.status
    db.commit()
    audit(db, request, "hata_guncelle", b.title)
    return bug_dict(b)


@router.delete("/bugs/{bid}")
def delete_bug(bid: int, request: Request, db: Session = Depends(get_db), _: User = Depends(current_user)):
    b = db.get(Bug, bid)
    if b:
        db.delete(b)
        db.commit()
        audit(db, request, "hata_sil", b.title)
    return {"ok": True}
