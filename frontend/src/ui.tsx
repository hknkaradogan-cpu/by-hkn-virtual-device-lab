import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { api, openSocket } from "./api";
import type { Device } from "./types";
import { STATUS_TR } from "./types";

// ---- Bildirimler
type Toast = { id: number; text: string; kind: "ok" | "err" | "info" };
const ToastCtx = createContext<(text: string, kind?: Toast["kind"]) => void>(() => {});
export const useToast = () => useContext(ToastCtx);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<Toast[]>([]);
  const push = useCallback((text: string, kind: Toast["kind"] = "info") => {
    const id = Date.now() + Math.random();
    setItems((x) => [...x, { id, text, kind }]);
    setTimeout(() => setItems((x) => x.filter((t) => t.id !== id)), kind === "err" ? 9000 : 4500);
  }, []);
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="toasts">
        {items.map((t) => (
          <div key={t.id} className={"toast " + t.kind} onClick={() => setItems((x) => x.filter((y) => y.id !== t.id))}>
            {t.text}
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  );
}

export function errText(e: unknown): string {
  return e instanceof Error ? e.message : "Beklenmeyen hata.";
}

// ---- Ortak bileşenler
export function Panel({ title, sub, right, children }: { title: string; sub?: string; right?: ReactNode; children: ReactNode }) {
  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <h2>{title}</h2>
          {sub && <p>{sub}</p>}
        </div>
        {right}
      </div>
      {children}
    </section>
  );
}

export function Stat({ label, value, icon, hint, tone }: { label: string; value: ReactNode; icon: string; hint?: string; tone?: string }) {
  return (
    <div className={"stat " + (tone || "")}>
      <div className="stat-icon">{icon}</div>
      <div>
        <small>{label}</small>
        <strong>{value}</strong>
        {hint && <em>{hint}</em>}
      </div>
    </div>
  );
}

export function Meter({ label, percent, text }: { label: string; percent: number; text: string }) {
  const p = Math.max(0, Math.min(100, percent));
  const tone = p > 85 ? "hot" : p > 65 ? "warm" : "";
  return (
    <div className="meter">
      <div className="meter-top">
        <span>{label}</span>
        <b>%{p.toFixed(0)}</b>
      </div>
      <div className="meter-bar">
        <i className={tone} style={{ width: p + "%" }} />
      </div>
      <small>{text}</small>
    </div>
  );
}

export function StateBadge({ s }: { s: string }) {
  return <span className={"state " + s}>{STATUS_TR[s] || s.toUpperCase()}</span>;
}

export function SimBadge() {
  return <span className="sim-badge" title="Gerçek Android cihaz değildir">SİMÜLASYON</span>;
}

export function Field({ label, children, wide }: { label: string; children: ReactNode; wide?: boolean }) {
  return (
    <label className={"field" + (wide ? " wide" : "")}>
      {label}
      {children}
    </label>
  );
}

export function Empty({ title, text }: { title: string; text?: string }) {
  return (
    <div className="empty">
      <div>▣</div>
      <b>{title}</b>
      {text && <p>{text}</p>}
    </div>
  );
}

// ---- Canlı cihaz listesi (WebSocket olaylarıyla güncellenir)
export function useDevices(): [Device[], () => Promise<void>] {
  const [devices, setDevices] = useState<Device[]>([]);
  const refresh = useCallback(async () => {
    try {
      setDevices(await api<Device[]>("/api/devices"));
    } catch {
      /* üst katman gösterir */
    }
  }, []);
  useEffect(() => {
    refresh();
    let ws: WebSocket | null = null;
    let closed = false;
    let retry: number | undefined;
    const connect = () => {
      ws = openSocket("/ws/events");
      ws.onmessage = (m) => {
        const ev = JSON.parse(m.data);
        if (ev.type === "device") {
          setDevices((list) => {
            const i = list.findIndex((d) => d.id === ev.device.id);
            if (i < 0) return [...list, ev.device];
            const copy = list.slice();
            copy[i] = ev.device;
            return copy;
          });
        } else if (ev.type === "device_deleted") {
          setDevices((list) => list.filter((d) => d.id !== ev.id));
        }
      };
      ws.onclose = () => {
        if (!closed) retry = window.setTimeout(connect, 3000);
      };
    };
    connect();
    const poll = window.setInterval(refresh, 30000);
    return () => {
      closed = true;
      ws?.close();
      clearTimeout(retry);
      clearInterval(poll);
    };
  }, [refresh]);
  return [devices, refresh];
}

export function usePoll<T>(path: string, ms: number): [T | null, string, () => void] {
  const [data, setData] = useState<T | null>(null);
  const [err, setErr] = useState("");
  const alive = useRef(true);
  const load = useCallback(() => {
    api<T>(path)
      .then((d) => {
        if (alive.current) {
          setData(d);
          setErr("");
        }
      })
      .catch((e) => alive.current && setErr(errText(e)));
  }, [path]);
  useEffect(() => {
    alive.current = true;
    load();
    const t = window.setInterval(load, ms);
    return () => {
      alive.current = false;
      clearInterval(t);
    };
  }, [load, ms]);
  return [data, err, load];
}

export function fmtDate(s: string | null | undefined): string {
  if (!s) return "-";
  const d = new Date(s.endsWith("Z") || s.includes("+") ? s : s + "Z");
  return d.toLocaleString("tr-TR", { dateStyle: "short", timeStyle: "short" });
}
