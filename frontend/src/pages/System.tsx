import { useEffect, useState } from "react";
import { api } from "../api";
import type { CapacityTest, HostCheck } from "../types";
import { Field, Panel, SimBadge, errText, fmtDate, usePoll, useToast } from "../ui";

interface Plan {
  estimate_max_concurrent: number;
  next_start: { allowed: boolean; reason: string; needed_ram_mb: number; available_ram_mb: number };
  note: string;
  reserve: { ram_mb: number; cpu_percent: number };
}

export default function SystemPage() {
  const toast = useToast();
  const [hc, setHc] = useState<HostCheck | null>(null);
  const [ram, setRam] = useState(2048);
  const [cpu, setCpu] = useState(1);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [tests, , reload] = usePoll<CapacityTest[]>("/api/system/capacity-tests", 5000);
  const [ct, setCt] = useState({ max_devices: 5, android_version: "13.0.0", ram_mb: 2048, cpus: 1, max_boot_seconds: 180 });

  const [versions, setVersions] = useState<string[]>(["13.0.0"]);
  useEffect(() => { api<{ android_versions: string[] }>("/api/system/config").then((c) => setVersions(c.android_versions)).catch(() => {}); }, []);
  const check = () => api<HostCheck>("/api/system/host-check").then(setHc).catch((e) => toast(errText(e), "err"));
  useEffect(() => { check(); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { api<Plan>(`/api/system/capacity?ram_mb=${ram}&cpus=${cpu}`).then(setPlan).catch(() => {}); }, [ram, cpu]);

  async function startTest() {
    if (!confirm(`Kapasite testi ${ct.max_devices} adede kadar geçici cihazı sırayla başlatacak ve sonunda silecek. Bu sırada sunucu yoğun çalışır. Devam edilsin mi?`)) return;
    try {
      await api("/api/system/capacity-tests", { method: "POST", json: { ...ct, width: 720, height: 1280 } });
      toast("Kapasite testi başladı.", "ok");
      reload();
    } catch (e) {
      toast(errText(e), "err");
    }
  }

  return (
    <>
      <header>
        <div>
          <div className="eyebrow">SİSTEM</div>
          <h1>Sistem & Kapasite</h1>
          <p>Android sanallaştırma uyumluluğu, kapasite tahmini ve gerçek kapasite testi.</p>
        </div>
        <button className="secondary" onClick={check}>↻ Yeniden kontrol et</button>
      </header>
      <Panel title="Uyumluluk kontrolü" sub={hc?.summary}
        right={hc && <span className={"tag " + (hc.simulated ? "warn" : hc.compatible ? "good" : "bad")}>{hc.simulated ? "SİMÜLASYON" : hc.compatible ? "UYUMLU" : "UYUMSUZ"}</span>}>
        {hc ? (
          <>
            <p className="muted small-text">Çekirdek {hc.kernel} · {hc.arch} {hc.is_wsl && "· WSL2"} · Çalışma zamanı: {hc.runtime}</p>
            <div className="checks">
              {hc.checks.map((c) => (
                <div key={c.key} className={"check " + c.status}>
                  <span className="dot">{c.status === "ok" ? "✓" : c.status === "warn" ? "!" : "✗"}</span>
                  <div>
                    <b>{c.title}</b>
                    <p>{c.detail}</p>
                    {c.fix && c.status !== "ok" && <p className="fix">Çözüm: {c.fix}</p>}
                  </div>
                </div>
              ))}
            </div>
          </>
        ) : <p className="muted">Kontrol ediliyor…</p>}
      </Panel>
      <Panel title="Kapasite tahmini" sub={plan?.note}>
        <div className="grid-form">
          <Field label="Cihaz başına RAM (MB)">
            <select value={ram} onChange={(e) => setRam(Number(e.target.value))}>{[1024, 1536, 2048, 3072, 4096].map((v) => <option key={v}>{v}</option>)}</select>
          </Field>
          <Field label="Cihaz başına CPU">
            <select value={cpu} onChange={(e) => setCpu(Number(e.target.value))}>{[0.5, 1, 1.5, 2].map((v) => <option key={v}>{v}</option>)}</select>
          </Field>
        </div>
        {plan && (
          <div className="big-number">
            <strong>{plan.estimate_max_concurrent}</strong>
            <span>tahmini eşzamanlı cihaz · ana sisteme {plan.reserve.ram_mb} MB RAM ve %{plan.reserve.cpu_percent} CPU ayrılır</span>
            <p className={plan.next_start.allowed ? "ok-text" : "bad-text"}>
              Şu an bir cihaz daha: {plan.next_start.allowed ? "başlatılabilir" : "başlatılamaz — " + plan.next_start.reason}
            </p>
          </div>
        )}
      </Panel>
      <Panel title="Gerçek kapasite testi" sub="Geçici cihazları tek tek başlatır; her adımda açılış süresini, boş RAM'i ve CPU'yu ölçer. Hata, kaynak sınırı veya yavaşlama olunca durur ve geçici cihazları siler.">
        <div className="grid-form">
          <Field label="Azami cihaz"><input type="number" min={1} max={200} value={ct.max_devices} onChange={(e) => setCt({ ...ct, max_devices: Number(e.target.value) })} /></Field>
          <Field label="Android"><select value={ct.android_version} onChange={(e) => setCt({ ...ct, android_version: e.target.value })}>{versions.map((v) => <option key={v}>{v}</option>)}</select></Field>
          <Field label="RAM (MB)"><input type="number" step={256} value={ct.ram_mb} onChange={(e) => setCt({ ...ct, ram_mb: Number(e.target.value) })} /></Field>
          <Field label="CPU"><input type="number" step={0.5} value={ct.cpus} onChange={(e) => setCt({ ...ct, cpus: Number(e.target.value) })} /></Field>
          <Field label="Azami açılış (sn)"><input type="number" value={ct.max_boot_seconds} onChange={(e) => setCt({ ...ct, max_boot_seconds: Number(e.target.value) })} /></Field>
          <button onClick={startTest}>▶ Testi başlat</button>
        </div>
        {(tests || []).map((t) => (
          <div key={t.id} className="cap-test">
            <div className="row">
              <b>Test #{t.id}</b> {t.simulated && <SimBadge />}
              <span className={"state " + (t.status === "completed" ? "running" : t.status === "error" ? "error" : "booting")}>{t.status === "completed" ? "TAMAMLANDI" : t.status === "error" ? "HATA" : "ÇALIŞIYOR"}</span>
              <span className="muted small-text">{fmtDate(t.started_at)}</span>
            </div>
            {t.result?.stable_concurrent != null && (
              <p><b>Sonuç: {t.result.stable_concurrent} cihaz kararlı çalıştı</b> · ortalama açılış {t.result.avg_boot_seconds ?? "-"} sn {t.simulated && "(SİMÜLASYON — gerçek ölçüm değil)"}</p>
            )}
            {t.result?.stop_reason && <p className="muted">Durma nedeni: {t.result.stop_reason}</p>}
            {t.result?.error && <p className="bad-text">{t.result.error}</p>}
            {t.samples.length > 0 && (
              <div className="table-wrap"><table>
                <thead><tr><th>Cihaz #</th><th>Durum</th><th>Açılış</th><th>Boş RAM</th><th>CPU</th></tr></thead>
                <tbody>{t.samples.map((s) => <tr key={s.n}><td>{s.n}</td><td>{s.status}</td><td>{s.boot_seconds ?? "-"} sn</td><td>{s.ram_available_mb} MB</td><td>%{s.cpu_percent}</td></tr>)}</tbody>
              </table></div>
            )}
          </div>
        ))}
      </Panel>
    </>
  );
}
