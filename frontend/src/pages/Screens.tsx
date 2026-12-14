import { useEffect, useRef, useState } from "react";
import { api, download, openSocket } from "../api";
import type { Device } from "../types";
import { Empty, Panel, SimBadge, errText, useDevices, useToast } from "../ui";

function useStream(deviceId: number, mode: "grid" | "focus") {
  const [src, setSrc] = useState("");
  const [err, setErr] = useState("");
  useEffect(() => {
    let last = "";
    const ws = openSocket(`/ws/screen/${deviceId}?mode=${mode}`);
    ws.binaryType = "blob";
    ws.onmessage = (m) => {
      if (typeof m.data === "string") {
        const j = JSON.parse(m.data);
        if (j.type === "error") setErr(j.message);
        return;
      }
      const url = URL.createObjectURL(m.data as Blob);
      setSrc(url);
      if (last) URL.revokeObjectURL(last);
      last = url;
      setErr("");
    };
    ws.onclose = (e) => {
      if (e.code === 4429) setErr("Akış sınırı doldu.");
    };
    return () => {
      ws.close();
      if (last) URL.revokeObjectURL(last);
    };
  }, [deviceId, mode]);
  return { src, err };
}

function Tile({ d, onOpen }: { d: Device; onOpen: () => void }) {
  const { src, err } = useStream(d.id, "grid");
  return (
    <div className="screen-tile" onClick={onOpen}>
      <div className="screen-frame" style={{ aspectRatio: `${d.width}/${d.height}` }}>
        {src ? <img src={src} alt={d.name} /> : <div className="screen-wait">{err || "Bağlanıyor…"}</div>}
      </div>
      <div className="screen-name">
        {d.name} {d.simulated && <SimBadge />}
      </div>
    </div>
  );
}

export default function Screens() {
  const [devices] = useDevices();
  const [perPage, setPerPage] = useState(12);
  const [page, setPage] = useState(0);
  const [focus, setFocus] = useState<Device | null>(null);
  const running = devices.filter((d) => d.status === "running");
  const pages = Math.max(1, Math.ceil(running.length / perPage));
  const items = running.slice(page * perPage, page * perPage + perPage);

  return (
    <>
      <header>
        <div>
          <div className="eyebrow">CANLI EKRAN</div>
          <h1>Canlı Ekranlar</h1>
          <p>Izgara görünümü düşük çözünürlükte akar; büyütülen cihaz daha yüksek kalitede gösterilir.</p>
        </div>
      </header>
      <Panel title={`Çalışan cihazlar (${running.length})`}
        sub="Izgara görünümü ve cihaz kontrolü; bilgisayarın yanında dokunmatik telefon ekranından da kullanılabilir."
        right={
          <select value={perPage} onChange={(e) => { setPerPage(Number(e.target.value)); setPage(0); }}>
            {[4, 8, 12, 16].map((n) => <option key={n} value={n}>Sayfada {n} ekran</option>)}
          </select>
        }>
        {running.length === 0 ? (
          <Empty title="Çalışan cihaz yok" text="Sanal Cihazlar sayfasından bir cihaz başlatın." />
        ) : (
          <div className="screen-grid">
            {items.map((d) => <Tile key={d.id} d={d} onOpen={() => setFocus(d)} />)}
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
      {focus && <Focus d={focus} onClose={() => setFocus(null)} />}
    </>
  );
}

function Focus({ d, onClose }: { d: Device; onClose: () => void }) {
  const toast = useToast();
  const { src, err } = useStream(d.id, "focus");
  const [text, setText] = useState("");
  const [recSec, setRecSec] = useState(10);
  const [recording, setRecording] = useState(false);
  const [lastRec, setLastRec] = useState("");
  const down = useRef<{ x: number; y: number; pointerId: number } | null>(null);

  const send = (body: Record<string, unknown>) =>
    api(`/api/devices/${d.id}/input`, { method: "POST", json: body }).catch((e) => toast(errText(e), "err"));

  function norm(e: React.PointerEvent<HTMLImageElement>) {
    const r = e.currentTarget.getBoundingClientRect();
    return { x: Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)), y: Math.min(1, Math.max(0, (e.clientY - r.top) / r.height)) };
  }

  function onDown(e: React.PointerEvent<HTMLImageElement>) {
    if (!e.isPrimary) return;
    e.preventDefault();
    e.currentTarget.setPointerCapture(e.pointerId);
    const p = norm(e);
    down.current = { ...p, pointerId: e.pointerId };
  }

  function onUp(e: React.PointerEvent<HTMLImageElement>) {
    const s = down.current;
    if (!s || s.pointerId !== e.pointerId) return;
    e.preventDefault();
    const p = norm(e);
    down.current = null;
    const dist = Math.hypot(p.x - s.x, p.y - s.y);
    if (dist < 0.02) send({ kind: "tap", x: p.x, y: p.y });
    else send({ kind: "swipe", x: s.x, y: s.y, x2: p.x, y2: p.y });
  }

  function onKey(e: React.KeyboardEvent) {
    const map: Record<string, string> = { Enter: "KEYCODE_ENTER", Backspace: "KEYCODE_DEL", Escape: "KEYCODE_BACK", Tab: "KEYCODE_TAB",
      ArrowUp: "KEYCODE_DPAD_UP", ArrowDown: "KEYCODE_DPAD_DOWN", ArrowLeft: "KEYCODE_DPAD_LEFT", ArrowRight: "KEYCODE_DPAD_RIGHT" };
    if (map[e.key]) {
      e.preventDefault();
      send({ kind: "key", key: map[e.key] });
    }
  }

  async function record() {
    setRecording(true);
    try {
      const r = await api<{ file: string }>(`/api/devices/${d.id}/record`, { method: "POST", json: { seconds: recSec } });
      setLastRec(r.file);
      toast("Ekran kaydı hazır.", "ok");
    } catch (e) {
      toast(errText(e), "err");
    } finally {
      setRecording(false);
    }
  }

  return (
    <div className="modal-bg" onClick={onClose}>
      <div className="modal focus-modal panel" onClick={(e) => e.stopPropagation()} tabIndex={0} onKeyDown={onKey}>
        <div className="focus-layout">
          <div className="focus-screen" style={{ aspectRatio: `${d.width}/${d.height}` }}>
            {src ? (
              <img src={src} alt={d.name} draggable={false} style={{ touchAction: "none" }}
                onPointerDown={onDown} onPointerUp={onUp}
                onPointerCancel={() => { down.current = null; }} />
            ) : (
              <div className="screen-wait">{err || "Bağlanıyor…"}</div>
            )}
          </div>
          <div className="focus-side">
            <h2>{d.name} {d.simulated && <SimBadge />}</h2>
            <p className="muted">Android {d.android_version.split(".")[0]} · {d.width}×{d.height}</p>
            <p className="muted small-text">Ekrana dokun = dokunma, parmağını sürükle = kaydırma. Bilgisayarda fareyle de çalışır. Bu pencere seçiliyken Enter/Geri/ok tuşları cihaza gönderilir.</p>
            <div className="btn-row">
              <button className="secondary small" onClick={() => send({ kind: "key", key: "KEYCODE_BACK" })}>◁ Geri</button>
              <button className="secondary small" onClick={() => send({ kind: "key", key: "KEYCODE_HOME" })}>○ Ana ekran</button>
              <button className="secondary small" onClick={() => send({ kind: "key", key: "KEYCODE_APP_SWITCH" })}>▢ Son</button>
              <button className="secondary small" onClick={() => send({ kind: "key", key: "KEYCODE_VOLUME_UP" })}>🔊+</button>
              <button className="secondary small" onClick={() => send({ kind: "key", key: "KEYCODE_VOLUME_DOWN" })}>🔉−</button>
            </div>
            <form className="inline-row" onSubmit={(e) => { e.preventDefault(); if (text) { send({ kind: "text", text }); setText(""); } }}>
              <input placeholder="Cihaza yazı gönder…" value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => e.stopPropagation()} />
              <button className="small">Gönder</button>
            </form>
            <div className="btn-row">
              <button className="small" onClick={() => download(`/api/devices/${d.id}/screenshot?download=true`, `${d.name}.png`).catch((e) => toast(errText(e), "err"))}>
                📷 Ekran görüntüsü
              </button>
            </div>
            <div className="inline-row">
              <select value={recSec} onChange={(e) => setRecSec(Number(e.target.value))}>
                {[5, 10, 30, 60, 120, 180].map((s) => <option key={s} value={s}>{s} sn</option>)}
              </select>
              <button className="small" disabled={recording} onClick={record}>{recording ? "Kaydediliyor…" : "● Ekran kaydı"}</button>
              {lastRec && <button className="secondary small" onClick={() => download(`/api/recordings/${lastRec}`, lastRec)}>İndir</button>}
            </div>
            <div className="btn-row">
              <button className="secondary small" onClick={() => download(`/api/devices/${d.id}/logcat`, `${d.name}-logcat.txt`).catch((e) => toast(errText(e), "err"))}>
                Logcat indir
              </button>
              <span className="spacer" />
              <button className="secondary small" onClick={onClose}>Kapat</button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
