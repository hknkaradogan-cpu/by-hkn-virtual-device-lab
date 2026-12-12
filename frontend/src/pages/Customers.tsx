import { useCallback, useEffect, useState } from "react";
import { api, download } from "../api";
import type { Bug, Customer, Project, Task } from "../types";
import { PROJ_TR, SEV_TR } from "../types";
import { Empty, Field, Panel, errText, fmtDate, useToast } from "../ui";

export default function Customers() {
  const toast = useToast();
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [cid, setCid] = useState<number | null>(null);
  const [pid, setPid] = useState<number | null>(null);
  const [c, setC] = useState({ name: "", contact_name: "", email: "", phone: "", notes: "" });
  const [pName, setPName] = useState("");
  const [pDue, setPDue] = useState("");

  const loadC = useCallback(() => api<Customer[]>("/api/customers").then(setCustomers).catch((e) => toast(errText(e), "err")), [toast]);
  const loadP = useCallback(() => { if (cid) api<Project[]>(`/api/projects?customer_id=${cid}`).then(setProjects).catch(() => {}); }, [cid]);
  useEffect(() => { loadC(); }, [loadC]);
  useEffect(() => { setPid(null); loadP(); }, [loadP]);

  async function addCustomer(e: React.FormEvent) {
    e.preventDefault();
    try {
      const r = await api<Customer>("/api/customers", { method: "POST", json: { ...c, email: c.email || null } });
      setC({ name: "", contact_name: "", email: "", phone: "", notes: "" });
      setCid(r.id);
      loadC();
      toast("Müşteri eklendi.", "ok");
    } catch (e) {
      toast(errText(e), "err");
    }
  }
  async function addProject(e: React.FormEvent) {
    e.preventDefault();
    if (!cid) return;
    try {
      const p = await api<Project>("/api/projects", { method: "POST", json: { customer_id: cid, name: pName, due_date: pDue } });
      setPName("");
      setPid(p.id);
      loadP();
      loadC();
    } catch (e) {
      toast(errText(e), "err");
    }
  }
  async function setStatus(p: Project, status: string) {
    try {
      await api(`/api/projects/${p.id}`, { method: "PUT", json: { customer_id: p.customer_id, name: p.name, description: p.description, status, due_date: p.due_date } });
      loadP();
    } catch (e) {
      toast(errText(e), "err");
    }
  }

  const customer = customers.find((x) => x.id === cid);
  const project = projects.find((x) => x.id === pid);

  return (
    <>
      <header>
        <div>
          <div className="eyebrow">TEST RAPORLAMA VE MÜŞTERİ YÖNETİMİ</div>
          <h1>Müşteri & Raporlar</h1>
          <p>Müşteriler, test projeleri, iş takibi, bulunan hatalar ve PDF test raporları.</p>
        </div>
      </header>
      <div className="two-col">
        <Panel title="Müşteriler">
          <form className="grid-form" onSubmit={addCustomer}>
            <Field label="Firma / müşteri adı"><input required value={c.name} onChange={(e) => setC({ ...c, name: e.target.value })} /></Field>
            <Field label="Yetkili"><input value={c.contact_name} onChange={(e) => setC({ ...c, contact_name: e.target.value })} /></Field>
            <Field label="E-posta"><input type="email" value={c.email} onChange={(e) => setC({ ...c, email: e.target.value })} /></Field>
            <Field label="Telefon"><input value={c.phone} onChange={(e) => setC({ ...c, phone: e.target.value })} /></Field>
            <button>+ Müşteri ekle</button>
          </form>
          <div className="list">
            {customers.length === 0 && <Empty title="Müşteri yok" />}
            {customers.map((x) => (
              <div key={x.id} className={"list-item" + (x.id === cid ? " on" : "")} onClick={() => setCid(x.id)}>
                <b>{x.name}</b>
                <small>{x.contact_name} {x.email} · {x.project_count} proje</small>
              </div>
            ))}
          </div>
          {customer && (
            <button className="danger small" onClick={async () => {
              if (!confirm(`${customer.name} ve TÜM projeleri, testleri, APK'ları silinsin mi?`)) return;
              await api(`/api/customers/${customer.id}`, { method: "DELETE" });
              setCid(null);
              loadC();
            }}>Seçili müşteriyi sil</button>
          )}
        </Panel>
        <Panel title={customer ? `${customer.name} — Projeler` : "Projeler"} sub={customer ? undefined : "Soldan bir müşteri seçin."}>
          {customer && (
            <>
              <form className="inline-row" onSubmit={addProject}>
                <input required placeholder="Proje adı" value={pName} onChange={(e) => setPName(e.target.value)} />
                <input type="date" value={pDue} onChange={(e) => setPDue(e.target.value)} />
                <button className="small">+ Proje</button>
              </form>
              <div className="list">
                {projects.length === 0 && <Empty title="Proje yok" />}
                {projects.map((p) => (
                  <div key={p.id} className={"list-item" + (p.id === pid ? " on" : "")} onClick={() => setPid(p.id)}>
                    <b>{p.name}</b>
                    <small>{PROJ_TR[p.status]} {p.due_date && `· teslim ${p.due_date}`}</small>
                    <select value={p.status} onClick={(e) => e.stopPropagation()} onChange={(e) => setStatus(p, e.target.value)}>
                      {Object.entries(PROJ_TR).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                    </select>
                  </div>
                ))}
              </div>
            </>
          )}
        </Panel>
      </div>
      {project && <ProjectDetail p={project} />}
    </>
  );
}

function ProjectDetail({ p }: { p: Project }) {
  const toast = useToast();
  const [tasks, setTasks] = useState<Task[]>([]);
  const [bugs, setBugs] = useState<Bug[]>([]);
  const [t, setT] = useState("");
  const [b, setB] = useState({ title: "", description: "", severity: "orta" });
  const load = useCallback(() => {
    api<Task[]>(`/api/projects/${p.id}/tasks`).then(setTasks).catch(() => {});
    api<Bug[]>(`/api/bugs?project_id=${p.id}`).then(setBugs).catch(() => {});
  }, [p.id]);
  useEffect(load, [load]);

  async function report() {
    try {
      await download(`/api/projects/${p.id}/report.pdf`, `BY-HKN-Rapor-${p.name}.pdf`);
    } catch (e) {
      toast(errText(e), "err");
    }
  }

  return (
    <>
      <Panel title={`${p.name} — Rapor`} sub="PDF rapor yalnızca bu projenin gerçek test kayıtlarından oluşturulur; test yoksa rapor üretilmez."
        right={<button onClick={report}>⬇ PDF test raporu indir</button>}>
        <p className="muted">Rapor; test özetini, cihaz/sürüm bazında sonuçları, adım ayrıntılarını, ekran görüntülerini ve hata kayıtlarını içerir. Simülasyon kayıtları raporda ayrıca uyarı olarak belirtilir ve başarı oranına katılmaz.</p>
      </Panel>
      <div className="two-col">
        <Panel title="İş takibi">
          <form className="inline-row" onSubmit={async (e) => { e.preventDefault(); if (!t) return; await api(`/api/projects/${p.id}/tasks`, { method: "POST", json: { title: t } }); setT(""); load(); }}>
            <input placeholder="Yeni görev" value={t} onChange={(e) => setT(e.target.value)} />
            <button className="small">+ Ekle</button>
          </form>
          <div className="list">
            {tasks.map((x) => (
              <div key={x.id} className="list-item row">
                <select value={x.status} onChange={async (e) => { await api(`/api/tasks/${x.id}`, { method: "PUT", json: { title: x.title, status: e.target.value } }); load(); }}>
                  <option value="yapilacak">Yapılacak</option><option value="yapiliyor">Yapılıyor</option><option value="bitti">Bitti</option>
                </select>
                <span className={x.status === "bitti" ? "done" : ""}>{x.title}</span>
                <span className="spacer" />
                <button className="danger small" onClick={async () => { await api(`/api/tasks/${x.id}`, { method: "DELETE" }); load(); }}>×</button>
              </div>
            ))}
          </div>
        </Panel>
        <Panel title={`Bulunan hatalar (${bugs.length})`}>
          <form className="grid-form" onSubmit={async (e) => {
            e.preventDefault();
            try { await api("/api/bugs", { method: "POST", json: { project_id: p.id, ...b } }); setB({ title: "", description: "", severity: "orta" }); load(); }
            catch (er) { toast(errText(er), "err"); }
          }}>
            <Field label="Başlık"><input required value={b.title} onChange={(e) => setB({ ...b, title: e.target.value })} /></Field>
            <Field label="Önem">
              <select value={b.severity} onChange={(e) => setB({ ...b, severity: e.target.value })}>
                {Object.entries(SEV_TR).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select>
            </Field>
            <Field label="Açıklama" wide><textarea value={b.description} onChange={(e) => setB({ ...b, description: e.target.value })} /></Field>
            <button>+ Hata ekle</button>
          </form>
          <div className="list">
            {bugs.map((x) => (
              <div key={x.id} className="list-item">
                <div className="row">
                  <span className={"sev " + x.severity}>{SEV_TR[x.severity]}</span>
                  <b>{x.title}</b>
                  <span className="spacer" />
                  <select value={x.status} onChange={async (e) => { await api(`/api/bugs/${x.id}`, { method: "PUT", json: { project_id: x.project_id, title: x.title, description: x.description, severity: x.severity, status: e.target.value } }); load(); }}>
                    <option value="acik">Açık</option><option value="duzeltildi">Düzeltildi</option><option value="kapandi">Kapandı</option>
                  </select>
                </div>
                <small>{x.source === "otomatik" ? "Otomatik tespit" : "Manuel"} · {fmtDate(x.created_at)} {x.test_run_id && `· Test #${x.test_run_id}`}</small>
                {x.description && <pre className="bug-desc">{x.description.slice(0, 800)}</pre>}
              </div>
            ))}
          </div>
        </Panel>
      </div>
    </>
  );
}
