# BY-HKN — Dinamik Cihaz Ekleme ve Donanım Kapasitesi

## Kullanıcı hedefi
Kullanıcı, bilgisayarını değiştirse veya donanımını yükseltse bile desteklenen kapasite kadar Android cihazını panelden kendi başına ekleyebilmeli. Yeni bilgisayar için geliştiriciye yeniden başvurması veya kaynak kodunu değiştirmesi gerekmemeli.

## Panel deneyimi
- Sol menüde **Android Cihazları** ve belirgin **+ Android Ekle** işlemi.
- Ekleme penceresinde Android sürümü, cihaz profili/çözünürlük, RAM ve CPU isteği seçilir.
- Panel, sunucunun anlık RAM, CPU ve boş disk değerlerini gösterir.
- **Kaç cihaz ekleyebilirim?** alanı, backend kapasite tahminini gösterir; bu bir garanti değil, anlık tahmindir.
- Kullanıcı tek cihaz veya toplu adet seçebilir. Başlatmadan önce toplam kaynak ihtiyacı gösterilir.
- Kaynak yetersizse cihaz başlatılmaz; eksik RAM/CPU/disk anlaşılır şekilde açıklanır.
- Simülasyon ve gerçek Android cihazları etiketleriyle açıkça ayrılır. Simülasyon hiçbir zaman gerçek Android gibi gösterilmez.

## Donanım değişince otomatik uyum
- Panel, bağlı makinenin kaynaklarını backend üzerinden her açılışta ve yenilemede yeniden okur.
- Kapasite sabit kodlanmaz. CPU, RAM, disk, yönetici tarafından belirlenmiş güvenlik payı ve cihaz profili üzerinden hesaplanır.
- Daha güçlü bilgisayara geçildiğinde aynı repo ve yapılandırma ile panel yeni kapasiteyi otomatik görür.
- Çoklu bilgisayar/küme yönetimi bu aşamanın kapsamında değildir. İlk sürüm tek ana makineyi yönetir.

## Gerçekçi sınırlar
- Cihaz profili oluşturmak ile Android'i gerçekten başlatmak ayrı işlemlerdir.
- 15 profil oluşturmak mümkün olabilir; 15 gerçek Android örneğinin aynı anda çalışması donanım, çekirdek Binder desteği, Docker/Redroid uyumluluğu ve disk alanına bağlıdır.
- Mevcut test raporunda kullanıcının i5-4590 / 16 GB RAM makinesinde 3 gerçek Redroid örneğinin kararlı çalıştığı, dördüncünün RAM korumasıyla reddedildiği yazıyor. Bu makinede 15 gerçek cihaz hedefi gerçekçi değildir.
- Windows Android Emulator (AVD) ile Redroid farklı çalışma altyapılarıdır. AVD'ler henüz panelin cihaz başlat/durdur akışına entegre değildir.

## Uygulama sırası
1. Panelde donanım ve kapasite ekranını netleştir.
2. **+ Android Ekle** akışını backend'in mevcut kapasite korumasına bağla.
3. Toplu oluşturma/başlatma ve güvenli kısmi başarısızlık davranışını test et.
4. Gerçek Redroid cihazı ile uçtan uca doğrula.
5. Daha güçlü bilgisayarda kapasite testini yeniden çalıştır; 15 sayısını yalnızca gerçek test doğrularsa kararlı kapasite olarak göster.

## Kabul ölçütleri
- Kullanıcı panelden kendi başına Android cihaz profili ekleyebilir.
- Donanım bilgileri yeniden başlatma veya bilgisayar değişiminden sonra sabit kod gerektirmeden güncellenir.
- Gerçek cihaz başlatma talepleri backend kapasite korumasından geçer.
- Simülasyon/gerçek cihaz ayrımı tüm listelerde ve test raporlarında görünür.
- Kapasite testi sonucu ölçülen cihaz sayısını, açılış süresini ve kaynak kullanımını raporlar.
