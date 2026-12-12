import { useState } from "react";
import type { AuditRow } from "../types";
import { Panel, fmtDate, usePoll } from "../ui";

export default function AuditPage() {
  const [q, setQ] = useState("");
  const [rows, err] = usePoll<AuditRow[]>("/api/system/audit?limit=500", 10000);
  const list = (rows || []).filter((r) => !q || `${r.action} ${r.target} ${r.username} ${r.detail}`.toLowerCase().includes(q.toLowerCase()));
  return (
    <>
      <header>
        <div>
          <div className="eyebrow">GÜVENLİK</div>
          <h1>İşlem Kayıtları</h1>
          <p>Girişler, cihaz işlemleri, APK yüklemeleri ve testler kayıt altındadır.</p>
        </div>
      </header>
      <Panel title={`Son ${list.length} kayıt`} right={<input placeholder="Filtrele…" value={q} onChange={(e) => setQ(e.target.value)} />}>
        {err && <p className="bad-text">{err}</p>}
        <div className="table-wrap"><table>
          <thead><tr><th>Zaman</th><th>Kullanıcı</th><th>İşlem</th><th>Hedef</th><th>Ayrıntı</th><th>IP</th></tr></thead>
          <tbody>{list.map((r) => (
            <tr key={r.id}><td>{fmtDate(r.at)}</td><td>{r.username}</td><td><code>{r.action}</code></td><td>{r.target}</td><td className="wrap">{r.detail.slice(0, 200)}</td><td>{r.ip}</td></tr>
          ))}</tbody>
        </table></div>
      </Panel>
    </>
  );
}
