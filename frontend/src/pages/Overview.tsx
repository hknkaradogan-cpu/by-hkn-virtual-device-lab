import type { Stats } from "../types";
import { Meter, Panel, Stat, usePoll } from "../ui";

export default function Overview() {
  const [s, err] = usePoll<Stats>("/api/system/stats", 5000);
  const h = s?.host;
  return (
    <>
      <header>
        <div>
          <div className="eyebrow">ANDROID TEST PLATFORMU</div>
          <h1>Genel Bakış</h1>
          <p>Cihaz profilleri, çalışan cihazlar ve sunucu kaynakları.</p>
        </div>
        <div className={"connection " + (s?.server.compatible ? "ok" : "bad")}>
          ● Sunucu: {s ? s.server.status : err ? "Bağlantı yok" : "…"}
        </div>
      </header>
      {s && !s.server.compatible && !s.server.simulated && (
        <section className="notice danger-notice">
          <b>GERÇEK ANDROID CİHAZ BAŞLATILAMAZ</b>
          <p>{s.server.reason} — Ayrıntı ve çözüm için "Sistem & Kapasite" sayfasına bakın.</p>
        </section>
      )}
      <section className="stats">
        <Stat label="TOPLAM CİHAZ PROFİLİ" value={s?.devices.total ?? "—"} icon="▦" hint="Kaynak tüketmez" />
        <Stat label="ÇALIŞAN CİHAZ" value={s?.devices.running ?? "—"} icon="▶" tone="good"
          hint={s?.devices.transition ? `${s.devices.transition} geçişte` : undefined} />
        <Stat label="KAPALI CİHAZ" value={s?.devices.stopped ?? "—"} icon="Ⅱ" />
        <Stat label="HATALI CİHAZ" value={s?.devices.error ?? "—"} icon="!" tone={s?.devices.error ? "bad" : ""} />
      </section>
      <Panel title="Sunucu kaynakları" sub="5 saniyede bir güncellenir."
        right={<span className="tag">TAHMİNİ KAPASİTE: {s?.capacity_estimate_default ?? "—"} CİHAZ (2 GB / 1 CPU)</span>}>
        {h ? (
          <div className="meters">
            <Meter label="CPU kullanımı" percent={h.cpu_percent} text={`${h.cpu_count} çekirdek · yük ${h.load_avg_1m}`} />
            <Meter label="RAM kullanımı" percent={h.ram_used_percent}
              text={`${(h.ram_available_mb / 1024).toFixed(1)} GB boş / ${(h.ram_total_mb / 1024).toFixed(1)} GB · cihazlara ayrılan ${(s!.committed.ram_mb / 1024).toFixed(1)} GB`} />
            <Meter label="Disk kullanımı" percent={h.disk_used_percent} text={`${h.disk_free_gb} GB boş / ${h.disk_total_gb} GB`} />
          </div>
        ) : (
          <p className="muted">{err || "Yükleniyor…"}</p>
        )}
      </Panel>
      <Panel title="Önemli bilgi" sub="Profil sayısı ile eşzamanlı çalışan cihaz sayısı farklıdır.">
        <p className="muted">
          İstediğiniz kadar (100, 200, 500…) cihaz profili oluşturabilirsiniz; profiller disk ve RAM kullanmaz. Bir cihaz yalnızca
          başlatıldığında kaynak tüketir. Sistem, kaynak yetmeyecekse başlatmayı <b>güvenli şekilde reddeder</b>. Gerçek
          sınırı öğrenmek için "Sistem & Kapasite" sayfasından kapasite testini çalıştırın.
        </p>
      </Panel>
    </>
  );
}
