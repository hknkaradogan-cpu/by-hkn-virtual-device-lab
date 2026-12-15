import { useEffect, useState } from "react";
import { api, getToken, setToken, setUnauthorizedHandler } from "./api";
import { ToastProvider } from "./ui";
import Login from "./pages/Login";
import Overview from "./pages/Overview";
import Devices from "./pages/Devices";
import Screens from "./pages/Screens";
import TestCenter from "./pages/TestCenter";
import Customers from "./pages/Customers";
import SystemPage from "./pages/System";
import AuditPage from "./pages/Audit";
import Settings from "./pages/Settings";
import Demo from "./pages/Demo";

const NAV = [
  { key: "genel", label: "Genel Bakış", icon: "▦" },
  { key: "cihazlar", label: "Sanal Cihazlar", icon: "▣" },
  { key: "ekranlar", label: "Canlı Ekranlar", icon: "◫" },
  { key: "test", label: "APK & Test Merkezi", icon: "⌘" },
  { key: "musteriler", label: "Müşteri & Raporlar", icon: "▤" },
  { key: "sistem", label: "Sistem & Kapasite", icon: "⚙" },
  { key: "kayitlar", label: "İşlem Kayıtları", icon: "≡" },
  { key: "ayarlar", label: "Hesap", icon: "◉" },
] as const;
type PageKey = (typeof NAV)[number]["key"];

function currentPage(): PageKey {
  const h = location.hash.replace("#/", "") as PageKey;
  return NAV.some((n) => n.key === h) ? h : "genel";
}

export default function App() {
  if (new URLSearchParams(window.location.search).get("demo") === "1") return <Demo />;
  const [authed, setAuthed] = useState<boolean>(!!getToken());
  const [user, setUser] = useState("");
  const [page, setPage] = useState<PageKey>(currentPage());
  const [simulated, setSimulated] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    setUnauthorizedHandler(() => setAuthed(false));
    const onHash = () => setPage(currentPage());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    if (!authed) return;
    api<{ username: string }>("/api/auth/me").then((u) => setUser(u.username)).catch(() => {});
    api<{ simulated: boolean }>("/api/system/health").then((h) => setSimulated(h.simulated)).catch(() => {});
  }, [authed]);

  async function logout() {
    try {
      await api("/api/auth/logout", { method: "POST" });
    } catch {
      /* yine de çık */
    }
    setToken("");
    setAuthed(false);
  }

  if (!authed) {
    return (
      <ToastProvider>
        <Login onLogin={() => setAuthed(true)} />
      </ToastProvider>
    );
  }

  const go = (k: PageKey) => {
    location.hash = "#/" + k;
    setMenuOpen(false);
  };

  return (
    <ToastProvider>
      <div className="shell">
        <aside className={"sidebar" + (menuOpen ? " open" : "")}>
          <div className="brand">
            <span className="brand-mark">H</span>
            <div>
              <b>BY-HKN</b>
              <small>VIRTUAL DEVICE LAB</small>
            </div>
          </div>
          <div className="nav-label">ÇALIŞMA ALANI</div>
          {NAV.map((n) => (
            <div key={n.key} className={"nav-item" + (page === n.key ? " active" : "")} onClick={() => go(n.key)}>
              <span className="nav-icon">{n.icon}</span>
              {n.label}
            </div>
          ))}
          <div className="side-bottom">
            <i className={simulated ? "sim" : ""} />
            {user || "…"}
            <br />
            <small>{simulated ? "SİMÜLASYON modu" : "Gerçek cihaz modu"}</small>
            <button className="secondary small block" onClick={logout}>
              Çıkış yap
            </button>
          </div>
        </aside>
        <main className="main">
          <button className="menu-btn secondary small" onClick={() => setMenuOpen(!menuOpen)}>
            ☰ Menü
          </button>
          {simulated && (
            <section className="notice">
              <b>SİMÜLASYON MODU AÇIK</b>
              <p>
                Bu sunucu BYHKN_RUNTIME=simulated ile çalışıyor. Ekranlar ve test sonuçları gerçek Android cihazından gelmez ve
                raporlarda "SİMÜLASYON" olarak işaretlenir. Gerçek cihaz için .env içinde BYHKN_RUNTIME=redroid yapın.
              </p>
            </section>
          )}
          {page === "genel" && <Overview />}
          {page === "cihazlar" && <Devices />}
          {page === "ekranlar" && <Screens />}
          {page === "test" && <TestCenter />}
          {page === "musteriler" && <Customers />}
          {page === "sistem" && <SystemPage />}
          {page === "kayitlar" && <AuditPage />}
          {page === "ayarlar" && <Settings />}
          <footer>
            BY-HKN VIRTUAL DEVICE LAB <span>v1.0.0 · Açık kaynak · Kendi sunucunuzda çalışır</span>
          </footer>
        </main>
      </div>
    </ToastProvider>
  );
}
