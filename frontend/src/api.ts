// BY-HKN API istemcisi: aynı kökenden (/api) çalışır, nginx veya Vite proxy yönlendirir.
const TOKEN_KEY = "byhkn_token";

export function getToken(): string {
  try {
    return localStorage.getItem(TOKEN_KEY) || "";
  } catch {
    return "";
  }
}
export function setToken(t: string) {
  try {
    if (t) localStorage.setItem(TOKEN_KEY, t);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    /* depolama yoksa yoksay */
  }
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

let onUnauthorized: () => void = () => {};
export function setUnauthorizedHandler(fn: () => void) {
  onUnauthorized = fn;
}

function detailText(d: unknown): string {
  if (typeof d === "string") return d;
  if (d && typeof d === "object" && "message" in d) {
    const o = d as { message: string; skipped?: { reason: string }[] };
    return o.message + (o.skipped?.length ? " " + o.skipped.map((s) => s.reason).join(" ") : "");
  }
  return "İşlem başarısız.";
}

export async function api<T = unknown>(path: string, opts: RequestInit & { json?: unknown } = {}): Promise<T> {
  const headers: Record<string, string> = { ...(opts.headers as Record<string, string>) };
  const t = getToken();
  if (t) headers.Authorization = `Bearer ${t}`;
  let body = opts.body;
  if (opts.json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(opts.json);
  }
  let r: Response;
  try {
    r = await fetch(path, { ...opts, headers, body });
  } catch {
    throw new ApiError(0, "Sunucuya bağlanılamadı. Servislerin çalıştığından emin olun.");
  }
  if (r.status === 401 && !path.endsWith("/login")) {
    setToken("");
    onUnauthorized();
  }
  const ct = r.headers.get("content-type") || "";
  if (!r.ok) {
    let msg = `Hata (${r.status})`;
    if (ct.includes("json")) msg = detailText((await r.json()).detail);
    throw new ApiError(r.status, msg);
  }
  if (ct.includes("json")) return (await r.json()) as T;
  return (await r.blob()) as unknown as T;
}

export async function download(path: string, filename: string) {
  const blob = await api<Blob>(path);
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

export async function blobUrl(path: string): Promise<string> {
  return URL.createObjectURL(await api<Blob>(path));
}

/** WebSocket açar; oturum belirteci URL'de değil ilk mesajda gönderilir (loglara düşmez). */
export function openSocket(path: string): WebSocket {
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  const ws = new WebSocket(`${proto}//${location.host}${path}`);
  ws.addEventListener("open", () => ws.send(JSON.stringify({ token: getToken() })));
  return ws;
}
