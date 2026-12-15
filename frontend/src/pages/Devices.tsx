import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import type { Customer, Device, Group, Stats } from "../types";
import { Empty, Field, Meter, Panel, SimBadge, StateBadge, errText, useDevices, usePoll, useToast } from "../ui";

const RES = [
  { label: "720 × 1280 (HD)", w: 720, h: 1280, dpi: 320 },
  { label: "1080 × 1920 (Full HD)", w: 1080, h: 1920, dpi: 420 },
  { label: "1080 × 2400 (Uzun ekran)", w: 1080, h: 2400, dpi: 420 },
  { label: "480 × 854 (Düşük)", w: 480, h: 854, dpi: 240 },
  { label: "1200 × 1920 (Tablet)", w: 1200, h: 1920, dpi: 240 },
];
const PAGE = 50;

export default function Devices() {
  const toast = useToast();
  const [devices, refresh] = useDevices();
  const [hostStats, hostErr] = usePoll<Stats>("/api/system/stats", 5000);
  const [groups, setGroups] = useState<Group[]>([]);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [versions, setVersions] = useState<string[]>(["13.0.0"]);
  const [sel, setSel] = useState<Set<number>>(new Set());
  const [q, setQ] = useState("");
  const [fStatus, setFStatus] = useState("");
  const [fGroup, setFGroup] = useState("");
  const [page, setPage] = useState(0);
  const [busy, setBusy] = useState(false);
  const [edit, setEdit] = useState<Device | null>(null);

  // form
  const [name, setName] = useState("");
  const [count, setCount] = useState(1);
  const [ver, setVer] = useState("13.0.0");
  const [res, setRes] = useState(0);
  const [ram, setRam] = useState(2048);
  const [cpu, setCpu] = useState(1);
  const [grp, setGrp] = useState("");
  const [newGroup, setNewGroup] = useState("");

  const loadMeta = () => {
    api<Group[]>("/api/groups").then(setGroups).catch(() => {});
    api<Customer[]>("/api/customers").then(setCustomers).catch(() => {});
    api<{ android_versions: string[] }>("/api/system/config").then((c) => {
      setVersions(c.android_versions);
      if (!c.android_versions.includes(ver)) setVer(c.android_versions[c.android_versions.length - 1]);
    }).catch(() => {});
  };
  useEffect(loadMeta, []); // eslint-disable-line react-hooks/exhaustive-deps

  const filtered = useMemo(() => devices.filter((d) =>
    (!q || d.name.toLowerCase().includes(q.toLowerCase())) &&
    (!fStatus || d.status === fStatus) &&
    (!fGroup || String(d.group_id ?? "") === fGroup)), [devices, q, fStatus, fGroup]);
  const pageItems = filtered.slice(page * PAGE, page * PAGE + PAGE);
  const pages = Math.max(1, Math.ceil(filtered.length / PAGE));

  async function create(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    const r = RES[res];
    const template = { name: name || "cihaz", android_version: ver, width: r.w, height: r.h, dpi: r.dpi, ram_mb: ram, cpus: cpu,
      group_id: grp ? Number(grp) : null };
    try {
      if (count > 1) {
        const out = await api<{ created: number; note: string }>("/api/devices/bulk",
          { method: "POST", json: { prefix: name || "cihaz", count, template } });
        toast(`${out.created} profil oluşturuldu. ${out.note}`, "ok");
      } else {
        await api("/api/devices", { method: "POST", json: template });
        toast("Cihaz profili oluşturuldu.", "ok");
      }
      setName("");
      refresh();
    } catch (e) {
      toast(errText(e), "err");
    } finally {
      setBusy(false);
    }
  }

  async function act(d: Device, action: "start" | "stop" | "restart" | "wipe") {
    try {
      await api(`/api/devices/${d.id}/${action}`, { method: "POST" });
      if (action === "wipe") toast(`${d.name}: cihaz verisi silindi.`, "ok");
    } catch (e) {
      toast(`${d.name}: ${errText(e)}`, "err");
    }
  }

  async function remove(d: Device) {
    if (!confirm(`${d.name} silinsin mi? Cihazın tüm verisi kalıcı olarak silinir.`)) return;
    try {
      await api(`/api/devices/${d.id}`, { method: "DELETE" });
      toast("Cihaz silindi.", "ok");
    } catch (e) {
      toast(errText(e), "err");
    }
  }

  async function bulk(action: string, group_id?: number | null) {
    if (!sel.size) return;
    if (action === "delete" && !confirm(`${sel.size} cihaz silinsin mi?`)) return;
    try {
      const r = await api<{ ok: number[]; failed: { id: number; reason: string }[] }>("/api/devices/bulk-action",
        { method: "POST", json: { ids: [...sel], action, group_id } });
      toast(`${r.ok.length} cihazda işlem başladı.` + (r.failed.length ? ` ${r.failed.length} başarısız: ${r.failed[0].reason}` : ""),
        r.failed.length ? "err" : "ok");
      if (action === "delete" || action === "group") refresh();
      setSel(new Set());
    } catch (e) {
      toast(errText(e), "err");
    }
  }

  async function addGroup() {
    if (!newGroup.trim()) return;
    try {
      await api("/api/groups", { method: "POST", json: { name: newGroup.trim(), color: "#1e90ff" } });
      setNewGroup("");
      loadMeta();
    } catch (e) {
      toast(errText(e), "err");
    }
  }

  const toggle = (id: number) => setSel((s) => {
    const n = new Set(s);
    if (n.has(id)) n.delete(id); else n.add(id);
    return n;
  });
  const groupName = (id: number | null) => groups.find((g) => g.id === id)?.name;

  return (
    <>
      <header>
        <div>
          <div className="eyebrow">CİHAZ YÖNETİMİ</div>
          <h1>Sanal Cihazlar</h1>
          <p>Profil oluşturun, başlatın, durdurun ve gruplayın.</p>
        </div>
      </header>

      <Panel title="Bilgisayarın canlı kapasitesi" sub="CPU, RAM ve disk bilgileri 5 saniyede bir yenilenir.">
        {hostStats ? (
          <>
            <div className="meters">
              <Meter label="CPU" percent={hostStats.host.cpu_percent} text={`${hostStats.host.cpu_count} çekirdek · kullanım %${hostStats.host.cpu_percent}`} />
              <Meter label="RAM" percent={hostStats.host.ram_used_percent} text={`${(hostStats.host.ram_available_mb / 1024).toFixed(1)} GB boş / ${(hostStats.host.ram_total_mb / 1024).toFixed(1)} GB`} />
              <Meter label="Disk" percent={hostStats.host.disk_used_percent} text={`${hostStats.host.disk_free_gb} GB boş / ${hostStats.host.disk_total_gb} GB`} />
            </div>
            <p className={hostStats.server.compatible || hostStats.server.simulated ? "muted" : "msg error"}>
              Sunucu: <b>{hostStats.server.status}</b>{hostStats.server.reason ? ` — ${hostStats.server.reason}` : ""}
              {" · "}Tahmini kapasite: {hostStats.capacity_estimate_default} eşzamanlı cihaz (2 GB / 1 CPU profili).
            </p>
          </>
        ) : <p className="muted">{hostErr || "Donanım bilgileri alınıyor…"}</p>}
      </Panel>

      <Panel title="+ Android Ekle" sub="Adet 1'den büyükse ad önek olarak kullanılır (ör. test-001, test-002…).">
        <form className="grid-form" onSubmit={create}>
          <Field label="Ad / önek"><input value={name} onChange={(e) => setName(e.target.value)} placeholder="ör. oyun-test" maxLength={60} /></Field>
          <Field label="Adet"><input type="number" min={1} max={500} value={count} onChange={(e) => setCount(Number(e.target.value))} /></Field>
          <Field label="Android sürümü">
            <select value={ver} onChange={(e) => setVer(e.target.value)}>
              {versions.map((v) => <option key={v} value={v}>Android {v.split(".")[0]}</option>)}
            </select>
          </Field>
          <Field label="Ekran çözünürlüğü">
            <select value={res} onChange={(e) => setRes(Number(e.target.value))}>
              {RES.map((r, i) => <option key={i} value={i}>{r.label}</option>)}
            </select>
          </Field>
          <Field label="RAM sınırı (MB)">
            <select value={ram} onChange={(e) => setRam(Number(e.target.value))}>
              {[1024, 1536, 2048, 3072, 4096, 6144, 8192].map((v) => <option key={v} value={v}>{v} MB</option>)}
            </select>
          </Field>
          <Field label="CPU sınırı (çekirdek)">
            <select value={cpu} onChange={(e) => setCpu(Number(e.target.value))}>
              {[0.5, 1, 1.5, 2, 3, 4].map((v) => <option key={v} value={v}>{v}</option>)}
            </select>
          </Field>
          <Field label="Grup">
            <select value={grp} onChange={(e) => setGrp(e.target.value)}>
              <option value="">— Grupsuz —</option>
              {groups.map((g) => <option key={g.id} value={g.id}>{g.name}</option>)}
            </select>
          </Field>
          <button disabled={busy}>{busy ? "Oluşturuluyor…" : count > 1 ? `+ ${count} Android profili ekle` : "+ Android profili ekle"}</button>
        </form>
        <div className="inline-row">
          <input placeholder="Yeni grup adı" value={newGroup} onChange={(e) => setNewGroup(e.target.value)} />
          <button type="button" className="secondary small" onClick={addGroup}>+ Grup ekle</button>
          {groups.map((g) => (
            <span key={g.id} className="chip">{g.name}
              <b onClick={async () => { if (confirm(`${g.name} grubu silinsin mi?`)) { await api(`/api/groups/${g.id}`, { method: "DELETE" }); loadMeta(); refresh(); } }}>×</b>
            </span>
          ))}
        </div>
      </Panel>

      <Panel title={`Cihazlar (${filtered.length})`} sub="Durumlar canlı güncellenir."
        right={<button className="secondary small" onClick={refresh}>↻ Yenile</button>}>
        <div className="toolbar">
          <input placeholder="Ara…" value={q} onChange={(e) => { setQ(e.target.value); setPage(0); }} />
          <select value={fStatus} onChange={(e) => { setFStatus(e.target.value); setPage(0); }}>
            <option value="">Tüm durumlar</option>
            <option value="running">Çalışan</option>
            <option value="stopped">Kapalı</option>
            <option value="error">Hatalı</option>
            <option value="booting">Önyüklenen</option>
          </select>
          <select value={fGroup} onChange={(e) => { setFGroup(e.target.value); setPage(0); }}>
            <option value="">Tüm gruplar</option>
            {groups.map((g) => <option key={g.id} value={g.id}>{g.name}</option>)}
          </select>
          <span className="spacer" />
          <span className="muted small-text">{sel.size} seçili</span>
          <button className="small" disabled={!sel.size} onClick={() => bulk("start")}>▶ Başlat</button>
          <button className="secondary small" disabled={!sel.size} onClick={() => bulk("stop")}>■ Durdur</button>
          <button className="secondary small" disabled={!sel.size} onClick={() => bulk("restart")}>↻ Yeniden</button>
          <select disabled={!sel.size} value="" onChange={(e) => bulk("group", e.target.value === "none" ? null : Number(e.target.value))}>
            <option value="">Gruba taşı…</option>
            <option value="none">Grupsuz</option>
            {groups.map((g) => <option key={g.id} value={g.id}>{g.name}</option>)}
          </select>
          <button className="danger small" disabled={!sel.size} onClick={() => bulk("delete")}>Sil</button>
        </div>
        {filtered.length === 0 ? (
          <Empty title="Cihaz bulunamadı" text="Yukarıdaki formdan profil oluşturun." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th><input type="checkbox" checked={pageItems.length > 0 && pageItems.every((d) => sel.has(d.id))}
                    onChange={(e) => setSel((s) => { const n = new Set(s); pageItems.forEach((d) => e.target.checked ? n.add(d.id) : n.delete(d.id)); return n; })} /></th>
                  <th>Cihaz</th><th>Android</th><th>Ekran</th><th>Kaynak</th><th>Grup</th><th>Durum</th><th></th>
                </tr>
              </thead>
              <tbody>
                {pageItems.map((d) => (
                  <tr key={d.id}>
                    <td><input type="checkbox" checked={sel.has(d.id)} onChange={() => toggle(d.id)} /></td>
                    <td><b>{d.name}</b> {d.simulated && <SimBadge />}
                      {d.status_message && d.status !== "stopped" && <small className={"msg " + d.status}>{d.status_message.slice(0, 220)}</small>}</td>
                    <td>{d.android_version.split(".")[0]}</td>
                    <td>{d.width}×{d.height}</td>
                    <td>{d.ram_mb} MB · {d.cpus} CPU</td>
                    <td>{groupName(d.group_id) || "—"}</td>
                    <td><StateBadge s={d.status} />{d.last_boot_seconds && d.status === "running" ? <small className="msg">açılış {d.last_boot_seconds} sn</small> : null}</td>
                    <td className="actions">
                      {d.status === "stopped" || d.status === "error" ? (
                        <button className="small" onClick={() => act(d, "start")}>Başlat</button>
                      ) : (
                        <button className="secondary small" disabled={d.status === "stopping"} onClick={() => act(d, "stop")}>Durdur</button>
                      )}
                      <button className="secondary small" onClick={() => act(d, "restart")}>↻</button>
                      <button className="secondary small" onClick={() => setEdit(d)}>Düzenle</button>
                      <button className="danger small" onClick={() => remove(d)}>Sil</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {pages > 1 && (
          <div className="pager">
            <button className="secondary small" disabled={page === 0} onClick={() => setPage(page - 1)}>‹ Önceki</button>
            <span>{page + 1} / {pages}</span>
            <button className="secondary small" disabled={page >= pages - 1} onClick={() => setPage(page + 1)}>Sonraki ›</button>
          </div>
        )}
      </Panel>
      {edit && <EditDevice d={edit} groups={groups} customers={customers} versions={versions} onClose={() => { setEdit(null); refresh(); }} />}
    </>
  );
}

function EditDevice({ d, groups, customers, versions, onClose }: { d: Device; groups: Group[]; customers: Customer[]; versions: string[]; onClose: () => void }) {
  const toast = useToast();
  const [name, setName] = useState(d.name);
  const [ver, setVer] = useState(d.android_version);
  const [w, setW] = useState(d.width);
  const [h, setH] = useState(d.height);
  const [ram, setRam] = useState(d.ram_mb);
  const [cpu, setCpu] = useState(d.cpus);
  const [grp, setGrp] = useState(d.group_id ? String(d.group_id) : "");
  const [cust, setCust] = useState(d.customer_id ? String(d.customer_id) : "");
  const running = !["stopped", "error"].includes(d.status);

  async function save() {
    const body: Record<string, unknown> = { name, group_id: grp ? Number(grp) : null, clear_group: !grp };
    if (!running) Object.assign(body, { android_version: ver, width: w, height: h, ram_mb: ram, cpus: cpu });
    if (cust !== (d.customer_id ? String(d.customer_id) : "")) {
      if (!confirm("Müşteri ataması değişirse cihazın tüm verisi silinir (müşteri verileri karışmasın diye). Devam edilsin mi?")) return;
      if (cust) body.customer_id = Number(cust); else body.clear_customer = true;
    }
    if (!running && ver !== d.android_version && !confirm("Android sürümü değişirse cihaz verisi silinir. Devam edilsin mi?")) return;
    try {
      await api(`/api/devices/${d.id}`, { method: "PATCH", json: body });
      toast("Kaydedildi.", "ok");
      onClose();
    } catch (e) {
      toast(errText(e), "err");
    }
  }

  return (
    <div className="modal-bg" onClick={onClose}>
      <div className="modal panel" onClick={(e) => e.stopPropagation()}>
        <h2>{d.name} — Düzenle</h2>
        {running && <p className="muted">Donanım ayarları ve müşteri ataması yalnızca cihaz kapalıyken değiştirilebilir.</p>}
        <div className="grid-form">
          <Field label="Ad"><input value={name} onChange={(e) => setName(e.target.value)} /></Field>
          <Field label="Android"><select disabled={running} value={ver} onChange={(e) => setVer(e.target.value)}>{versions.map((v) => <option key={v}>{v}</option>)}</select></Field>
          <Field label="Genişlik"><input disabled={running} type="number" value={w} onChange={(e) => setW(Number(e.target.value))} /></Field>
          <Field label="Yükseklik"><input disabled={running} type="number" value={h} onChange={(e) => setH(Number(e.target.value))} /></Field>
          <Field label="RAM (MB)"><input disabled={running} type="number" step={256} value={ram} onChange={(e) => setRam(Number(e.target.value))} /></Field>
          <Field label="CPU"><input disabled={running} type="number" step={0.25} value={cpu} onChange={(e) => setCpu(Number(e.target.value))} /></Field>
          <Field label="Grup"><select value={grp} onChange={(e) => setGrp(e.target.value)}><option value="">— Grupsuz —</option>{groups.map((g) => <option key={g.id} value={g.id}>{g.name}</option>)}</select></Field>
          <Field label="Müşteriye ayır"><select disabled={running} value={cust} onChange={(e) => setCust(e.target.value)}><option value="">— Ortak —</option>{customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></Field>
        </div>
        <div className="modal-actions">
          {!running && <button className="danger small" onClick={async () => { if (confirm("Cihaz verisi tamamen silinsin mi?")) { try { await api(`/api/devices/${d.id}/wipe`, { method: "POST" }); toast("Veri silindi.", "ok"); } catch (e) { toast(errText(e), "err"); } } }}>Veriyi sıfırla</button>}
          <span className="spacer" />
          <button className="secondary" onClick={onClose}>Vazgeç</button>
          <button onClick={save}>Kaydet</button>
        </div>
      </div>
    </div>
  );
}
