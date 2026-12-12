import { useCallback, useEffect, useState } from "react";
import { api, blobUrl, download } from "../api";
import type { Apk, Customer, Project, Scenario, Step, TestRun } from "../types";
import { Empty, Field, Panel, SimBadge, StateBadge, errText, fmtDate, useDevices, useToast } from "../ui";

export default function TestCenter() {
  const toast = useToast();
  const [devices] = useDevices();
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [cid, setCid] = useState<number | "">("");
  const [pid, setPid] = useState<number | "">("");
  const [apks, setApks] = useState<Apk[]>([]);
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [runs, setRuns] = useState<TestRun[]>([]);
  const [uploading, setUploading] = useState(false);
  const [apkId, setApkId] = useState<number | "">("");
  const [scenId, setScenId] = useState<number | "">("");
  const [selDev, setSelDev] = useState<Set<number>>(new Set());
  const [detail, setDetail] = useState<number | null>(null);
  const [actDev, setActDev] = useState<number | "">("");

  useEffect(() => { api<Customer[]>("/api/customers").then(setCustomers).catch(() => {}); }, []);
  useEffect(() => {
    setPid("");
    if (cid) api<Project[]>(`/api/projects?customer_id=${cid}`).then(setProjects).catch(() => {});
    else setProjects([]);
  }, [cid]);

  const load = useCallback(() => {
    if (!cid) return;
    api<Apk[]>(`/api/apks?customer_id=${cid}`).then(setApks).catch(() => {});
    if (pid) {
      api<Scenario[]>(`/api/scenarios?project_id=${pid}`).then(setScenarios).catch(() => {});
      api<TestRun[]>(`/api/test-runs?project_id=${pid}`).then(setRuns).catch(() => {});
    }
  }, [cid, pid]);
  useEffect(() => {
    load();
    const t = window.setInterval(load, 4000);
    return () => clearInterval(t);
  }, [load]);

  const running = devices.filter((d) => d.status === "running" && (d.customer_id === null || d.customer_id === cid));

  async function upload(f: File | undefined) {
    if (!f || !cid) return;
    const fd = new FormData();
    fd.append("customer_id", String(cid));
    if (pid) fd.append("project_id", String(pid));
    fd.append("file", f);
    setUploading(true);
    try {
      const a = await api<Apk>("/api/apks", { method: "POST", body: fd });
      toast(`Yüklendi: ${a.package_name || a.original_name}`, "ok");
      setApkId(a.id);
      load();
    } catch (e) {
      toast(errText(e), "err");
    } finally {
      setUploading(false);
    }
  }

  async function appAction(kind: "install" | "launch" | "uninstall", a: Apk) {
    if (!actDev) return toast("Önce bir cihaz seçin.", "err");
    try {
      if (kind === "install") await api(`/api/apks/${a.id}/install`, { method: "POST", json: { device_id: actDev } });
      else await api(`/api/apps/${kind}`, { method: "POST", json: { device_id: actDev, package: a.package_name } });
      toast(kind === "install" ? "Kuruldu." : kind === "launch" ? "Başlatıldı." : "Kaldırıldı.", "ok");
    } catch (e) {
      toast(errText(e), "err");
    }
  }

  async function runTests() {
    if (!pid || !apkId || !selDev.size) return toast("Proje, APK ve en az bir cihaz seçin.", "err");
    try {
      const r = await api<{ run_ids: number[]; skipped: { reason: string }[] }>("/api/test-runs",
        { method: "POST", json: { project_id: pid, apk_id: apkId, device_ids: [...selDev], scenario_id: scenId || null } });
      toast(`${r.run_ids.length} test başlatıldı.` + (r.skipped.length ? ` Atlanan: ${r.skipped.map((s) => s.reason).join(" ")}` : ""), "ok");
      load();
    } catch (e) {
      toast(errText(e), "err");
    }
  }

  return (
    <>
      <header>
        <div>
          <div className="eyebrow">APK VE OYUN TEST MERKEZİ</div>
          <h1>APK & Test Merkezi</h1>
          <p>APK yükleyin, cihazlara kurun, senaryo hazırlayın ve farklı sürüm/çözünürlüklerde otomatik test çalıştırın.</p>
        </div>
      </header>
      <Panel title="1. Müşteri ve proje" sub="Her APK ve test bir müşteriye aittir; müşteri verileri birbirinden ayrı tutulur.">
        <div className="grid-form">
          <Field label="Müşteri">
            <select value={cid} onChange={(e) => setCid(e.target.value ? Number(e.target.value) : "")}>
              <option value="">— Seçin —</option>
              {customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </Field>
          <Field label="Proje">
            <select value={pid} onChange={(e) => setPid(e.target.value ? Number(e.target.value) : "")} disabled={!cid}>
              <option value="">— Seçin —</option>
              {projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
          </Field>
        </div>
        {!customers.length && <p className="muted">Önce "Müşteri & Raporlar" sayfasından müşteri ve proje ekleyin.</p>}
      </Panel>

      {cid !== "" && (
        <Panel title="2. APK dosyaları" sub="Dosyalar doğrulanır (ZIP yapısı, manifest, kod) ve riskli izinler işaretlenir. APK'lar izole konteynerlerde çalışır."
          right={<label className="button-like">{uploading ? "Yükleniyor…" : "+ APK yükle"}<input type="file" accept=".apk" hidden disabled={uploading} onChange={(e) => upload(e.target.files?.[0])} /></label>}>
          <div className="inline-row">
            <span className="muted small-text">İşlem yapılacak cihaz:</span>
            <select value={actDev} onChange={(e) => setActDev(e.target.value ? Number(e.target.value) : "")}>
              <option value="">— Çalışan cihaz seçin —</option>
              {running.map((d) => <option key={d.id} value={d.id}>{d.name} (Android {d.android_version.split(".")[0]})</option>)}
            </select>
          </div>
          {apks.length === 0 ? <Empty title="APK yok" /> : (
            <div className="table-wrap"><table>
              <thead><tr><th>Dosya</th><th>Paket</th><th>Sürüm</th><th>Boyut</th><th>Risk notları</th><th></th></tr></thead>
              <tbody>{apks.map((a) => (
                <tr key={a.id}>
                  <td><b>{a.original_name}</b><small className="msg">SHA256 {a.sha256.slice(0, 16)}…</small></td>
                  <td>{a.package_name || <span className="muted">çözümlenemedi</span>}</td>
                  <td>{a.version_name} {a.min_sdk && <small className="msg">minSdk {a.min_sdk}</small>}</td>
                  <td>{(a.size_bytes / 2 ** 20).toFixed(1)} MB</td>
                  <td>{a.risk_notes.length ? a.risk_notes.map((r) => <small key={r} className="msg warn">⚠ {r}</small>) : "—"}</td>
                  <td className="actions">
                    <button className="small" onClick={() => appAction("install", a)}>Kur</button>
                    <button className="secondary small" disabled={!a.package_name} onClick={() => appAction("launch", a)}>Başlat</button>
                    <button className="secondary small" disabled={!a.package_name} onClick={() => appAction("uninstall", a)}>Kaldır</button>
                    <button className="danger small" onClick={async () => { if (confirm("APK silinsin mi?")) { await api(`/api/apks/${a.id}`, { method: "DELETE" }); load(); } }}>Sil</button>
                  </td>
                </tr>))}</tbody>
            </table></div>
          )}
        </Panel>
      )}

      {pid !== "" && <ScenarioEditor projectId={pid} scenarios={scenarios} onChange={load} />}

      {pid !== "" && (
        <Panel title="4. Otomatik test çalıştır" sub="Birden çok cihaz seçerek farklı Android sürümleri ve çözünürlüklerde uyumluluk testi yapın.">
          <div className="grid-form">
            <Field label="APK">
              <select value={apkId} onChange={(e) => setApkId(e.target.value ? Number(e.target.value) : "")}>
                <option value="">— Seçin —</option>
                {apks.map((a) => <option key={a.id} value={a.id}>{a.original_name} {a.version_name}</option>)}
              </select>
            </Field>
            <Field label="Senaryo">
              <select value={scenId} onChange={(e) => setScenId(e.target.value ? Number(e.target.value) : "")}>
                <option value="">Varsayılan: kur → başlat → ekran → monkey stres → kontrol</option>
                {scenarios.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            </Field>
          </div>
          <div className="device-pick">
            {running.length === 0 && <p className="muted">Çalışan cihaz yok.</p>}
            {running.map((d) => (
              <label key={d.id} className={"pick" + (selDev.has(d.id) ? " on" : "")}>
                <input type="checkbox" checked={selDev.has(d.id)} onChange={() => setSelDev((s) => { const n = new Set(s); if (n.has(d.id)) n.delete(d.id); else n.add(d.id); return n; })} />
                {d.name} <small>A{d.android_version.split(".")[0]} · {d.width}×{d.height}</small> {d.simulated && <SimBadge />}
              </label>
            ))}
          </div>
          <button onClick={runTests}>▶ Testi başlat ({selDev.size} cihaz)</button>
        </Panel>
      )}

      {pid !== "" && (
        <Panel title="Test geçmişi" sub="Sonuçlar gerçek cihaz kayıtlarından gelir. Simülasyon kayıtları ayrıca işaretlenir.">
          {runs.length === 0 ? <Empty title="Henüz test yok" /> : (
            <div className="table-wrap"><table>
              <thead><tr><th>#</th><th>Cihaz</th><th>Sonuç</th><th>Özet</th><th>Bitiş</th><th></th></tr></thead>
              <tbody>{runs.map((r) => (
                <tr key={r.id}>
                  <td>{r.id}</td>
                  <td>{r.device?.name} <small className="msg">A{String(r.device?.android_version || "").split(".")[0]} · {r.device?.width}×{r.device?.height}</small></td>
                  <td><StateBadge s={r.status} /> {r.simulated && <SimBadge />} {r.crash_detected && <span className="state error">ÇÖKME</span>}</td>
                  <td className="wrap">{r.summary}</td>
                  <td>{fmtDate(r.finished_at)}</td>
                  <td><button className="secondary small" onClick={() => setDetail(r.id)}>Ayrıntı</button></td>
                </tr>))}</tbody>
            </table></div>
          )}
        </Panel>
      )}
      {detail && <RunDetail id={detail} onClose={() => setDetail(null)} />}
    </>
  );
}

function ScenarioEditor({ projectId, scenarios, onChange }: { projectId: number; scenarios: Scenario[]; onChange: () => void }) {
  const toast = useToast();
  const [types, setTypes] = useState<Record<string, string>>({});
  const [name, setName] = useState("");
  const [steps, setSteps] = useState<Step[]>([]);
  const [addType, setAddType] = useState("install");
  useEffect(() => { api<{ types: Record<string, string>; default_steps: Step[] }>("/api/scenarios/step-types").then((r) => { setTypes(r.types); setSteps(r.default_steps); }).catch(() => {}); }, []);

  function addStep() {
    const defaults: Record<string, Step> = {
      wait: { type: "wait", seconds: 3 }, tap: { type: "tap", x: 360, y: 640 }, tap_text: { type: "tap_text", text: "Başla" },
      swipe: { type: "swipe", x1: 360, y1: 1000, x2: 360, y2: 300 }, text: { type: "text", text: "merhaba" },
      key: { type: "key", key: "KEYCODE_BACK" }, assert_text: { type: "assert_text", text: "Hoş geldiniz" }, monkey: { type: "monkey", events: 300 },
    };
    setSteps([...steps, defaults[addType] || { type: addType }]);
  }
  function setParam(i: number, k: string, v: string) {
    const c = steps.slice();
    const num = ["x", "y", "x1", "y1", "x2", "y2", "seconds", "events"].includes(k);
    c[i] = { ...c[i], [k]: num ? Number(v) : v };
    setSteps(c);
  }
  async function save() {
    try {
      await api("/api/scenarios", { method: "POST", json: { project_id: projectId, name: name || "Yeni senaryo", steps } });
      toast("Senaryo kaydedildi.", "ok");
      setName("");
      onChange();
    } catch (e) {
      toast(errText(e), "err");
    }
  }

  return (
    <Panel title="3. Test senaryoları" sub="Adımları sırayla ekleyin. 'Metne dokun' adımı ekrandaki yazıyı UI Automator ile bulur.">
      <div className="steps">
        {steps.map((s, i) => (
          <div key={i} className="step">
            <span className="step-no">{i + 1}</span>
            <b>{types[s.type] || s.type}</b>
            {Object.entries(s).filter(([k]) => k !== "type").map(([k, v]) => (
              <label key={k} className="step-param">{k}<input value={String(v)} onChange={(e) => setParam(i, k, e.target.value)} /></label>
            ))}
            <span className="spacer" />
            <button className="secondary small" disabled={i === 0} onClick={() => { const c = steps.slice(); [c[i - 1], c[i]] = [c[i], c[i - 1]]; setSteps(c); }}>↑</button>
            <button className="danger small" onClick={() => setSteps(steps.filter((_, j) => j !== i))}>×</button>
          </div>
        ))}
      </div>
      <div className="inline-row">
        <select value={addType} onChange={(e) => setAddType(e.target.value)}>
          {Object.entries(types).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        <button className="secondary small" onClick={addStep}>+ Adım ekle</button>
        <span className="spacer" />
        <input placeholder="Senaryo adı" value={name} onChange={(e) => setName(e.target.value)} />
        <button className="small" onClick={save}>Senaryoyu kaydet</button>
      </div>
      {scenarios.length > 0 && (
        <div className="inline-row">
          {scenarios.map((s) => (
            <span key={s.id} className="chip">{s.name} ({s.steps.length} adım)
              <b onClick={() => setSteps(s.steps)} title="Düzenleyiciye yükle">✎</b>
              <b onClick={async () => { if (confirm("Senaryo silinsin mi?")) { await api(`/api/scenarios/${s.id}`, { method: "DELETE" }); onChange(); } }}>×</b>
            </span>
          ))}
        </div>
      )}
    </Panel>
  );
}

function RunDetail({ id, onClose }: { id: number; onClose: () => void }) {
  const toast = useToast();
  const [r, setR] = useState<TestRun | null>(null);
  const [imgs, setImgs] = useState<Record<string, string>>({});
  useEffect(() => {
    api<TestRun>(`/api/test-runs/${id}`).then(async (run) => {
      setR(run);
      const out: Record<string, string> = {};
      for (const a of run.artifacts || []) {
        if (a.kind === "screenshot") out[a.name] = await blobUrl(`/api/test-runs/${id}/artifacts/${a.name}`).catch(() => "");
      }
      setImgs(out);
    }).catch((e) => toast(errText(e), "err"));
  }, [id, toast]);

  async function makeBug() {
    if (!r) return;
    const title = prompt("Hata başlığı:", `Test #${r.id} - ${r.device?.name}: başarısız adım`);
    if (!title) return;
    const failed = (r.step_results || []).filter((s) => !s.ok).map((s) => `${s.index}. ${s.label}: ${s.detail}`).join("\n");
    try {
      await api("/api/bugs", { method: "POST", json: { project_id: r.project_id, test_run_id: r.id, title, description: failed || r.summary, severity: "orta" } });
      toast("Hata kaydı oluşturuldu.", "ok");
    } catch (e) {
      toast(errText(e), "err");
    }
  }

  return (
    <div className="modal-bg" onClick={onClose}>
      <div className="modal panel wide-modal" onClick={(e) => e.stopPropagation()}>
        {!r ? <p>Yükleniyor…</p> : (
          <>
            <h2>Test #{r.id} — {r.device?.name} <StateBadge s={r.status} /> {r.simulated && <SimBadge />}</h2>
            <p className="muted">{r.summary}</p>
            <div className="table-wrap"><table>
              <thead><tr><th>Adım</th><th>İşlem</th><th>Sonuç</th><th>Süre</th><th>Ayrıntı</th></tr></thead>
              <tbody>{(r.step_results || []).map((s) => (
                <tr key={s.index}><td>{s.index}</td><td>{s.label}</td><td>{s.ok ? <span className="state running">✓</span> : <span className="state error">✗</span>}</td>
                  <td>{s.seconds} sn</td><td className="wrap mono">{s.detail}</td></tr>))}</tbody>
            </table></div>
            <div className="shots">{Object.entries(imgs).map(([n, u]) => u && <img key={n} src={u} alt={n} />)}</div>
            <div className="modal-actions">
              {r.has_logcat && <button className="secondary small" onClick={() => download(`/api/test-runs/${r.id}/logcat`, `test-${r.id}-logcat.txt`)}>Logcat indir</button>}
              <button className="secondary small" onClick={makeBug}>Hata kaydı oluştur</button>
              <span className="spacer" />
              <button onClick={onClose}>Kapat</button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
