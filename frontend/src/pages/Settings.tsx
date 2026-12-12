import { useState } from "react";
import { api, setToken } from "../api";
import { Field, Panel, errText, fmtDate, usePoll, useToast } from "../ui";

export default function Settings() {
  const toast = useToast();
  const [cur, setCur] = useState("");
  const [n1, setN1] = useState("");
  const [n2, setN2] = useState("");
  const [sessions] = usePoll<{ id: string; created_at: string; ip: string; user_agent: string }[]>("/api/auth/sessions", 30000);

  async function change(e: React.FormEvent) {
    e.preventDefault();
    if (n1 !== n2) return toast("Yeni parolalar eşleşmiyor.", "err");
    try {
      await api("/api/auth/change-password", { method: "POST", json: { current_password: cur, new_password: n1 } });
      toast("Parola değiştirildi. Diğer oturumlar kapatıldı.", "ok");
      setCur(""); setN1(""); setN2("");
    } catch (e) {
      toast(errText(e), "err");
    }
  }

  return (
    <>
      <header>
        <div>
          <div className="eyebrow">HESAP</div>
          <h1>Hesap ve Oturumlar</h1>
          <p>Parolanızı değiştirin ve açık oturumları yönetin.</p>
        </div>
      </header>
      <Panel title="Parola değiştir" sub="En az 10 karakter. İlk kurulumdan sonra mutlaka değiştirin.">
        <form className="grid-form" onSubmit={change}>
          <Field label="Mevcut parola"><input type="password" value={cur} onChange={(e) => setCur(e.target.value)} required /></Field>
          <Field label="Yeni parola"><input type="password" minLength={10} value={n1} onChange={(e) => setN1(e.target.value)} required /></Field>
          <Field label="Yeni parola (tekrar)"><input type="password" minLength={10} value={n2} onChange={(e) => setN2(e.target.value)} required /></Field>
          <button>Kaydet</button>
        </form>
      </Panel>
      <Panel title="Açık oturumlar" right={<button className="danger small" onClick={async () => { await api("/api/auth/sessions/revoke-all", { method: "POST" }); setToken(""); location.reload(); }}>Tüm oturumları kapat</button>}>
        <div className="table-wrap"><table>
          <thead><tr><th>Oturum</th><th>Başlangıç</th><th>IP</th><th>Tarayıcı</th></tr></thead>
          <tbody>{(sessions || []).map((s) => <tr key={s.id}><td><code>{s.id}</code></td><td>{fmtDate(s.created_at)}</td><td>{s.ip}</td><td className="wrap">{s.user_agent.slice(0, 80)}</td></tr>)}</tbody>
        </table></div>
      </Panel>
    </>
  );
}
