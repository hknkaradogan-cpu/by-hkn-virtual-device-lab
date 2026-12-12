import { useState } from "react";
import { api, setToken } from "../api";
import { errText } from "../ui";

export default function Login({ onLogin }: { onLogin: () => void }) {
  const [username, setU] = useState("admin");
  const [password, setP] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      const r = await api<{ access_token: string }>("/api/auth/login", { method: "POST", json: { username, password } });
      setToken(r.access_token);
      onLogin();
    } catch (e) {
      setErr(errText(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login-wrap">
      <form className="login panel" onSubmit={submit}>
        <div className="brand">
          <span className="brand-mark">H</span>
          <div>
            <b>BY-HKN</b>
            <small>VIRTUAL DEVICE LAB</small>
          </div>
        </div>
        <h1>Yönetici Girişi</h1>
        <p className="muted">İlk kurulumda parola, sunucudaki <code>data/initial-admin-password.txt</code> dosyasındadır.</p>
        <label className="field">
          Kullanıcı adı
          <input value={username} onChange={(e) => setU(e.target.value)} autoComplete="username" required />
        </label>
        <label className="field">
          Parola
          <input type="password" value={password} onChange={(e) => setP(e.target.value)} autoComplete="current-password" required />
        </label>
        {err && <div className="form-error">{err}</div>}
        <button disabled={busy}>{busy ? "Giriş yapılıyor…" : "Giriş yap"}</button>
      </form>
    </div>
  );
}
