# Takvim ve pandemi kısıtlamaları: kaynaklar ve uygulama

`python src/collect_calendar.py`, 01.08.2020–31.01.2025 için `calendar.csv` ve `curfews.csv` üretir. Kod çalışırken yeni tarih tahmini yapmaz; aşağıdaki doğrulanmış politika aralıklarını genişletir.

## Resmi tatil ve arife

Kilitli `holidays==0.108` paketinin Türkiye takvimi, `PUBLIC` ve `HALF_DAY` kategorileriyle kullanılır. `is_public_holiday=1`, tarihin en az bir bölümünün resmi tatil olduğunu belirtir. Bu yüzden dini bayram arifeleri ve 28 Ekim dahil edilir. `is_arife=1` yalnızca Ramazan ve Kurban Bayramı arifelerini belirtir; 28 Ekim arife değildir. Kontrol günü seçiminde bu tarihler bütünüyle dışlanır. İdari izin/uzatılmış kamu tatili ayrı bir değişken olarak eklenmez.

- [Diyanet: 2429 sayılı Kanun](https://vakithesaplama.diyanet.gov.tr/2429_kanun.php): dini bayram arifeleri ve 28 Ekim saat 13:00'ten itibaren tatildir.
- [Diyanet 2022 resmi tatilleri](https://vakithesaplama.diyanet.gov.tr/resmitatiller.php?yil=2022), [2023](https://vakithesaplama.diyanet.gov.tr/icerik.php?icerik=155), [2024](https://vakithesaplama.diyanet.gov.tr/icerik.php?icerik=156): dini bayram ve arife tarihlerini kontrol etmek için kullanıldı.
- [holidays Türkiye kaynak kodu](https://github.com/vacanza/holidays/blob/dev/holidays/countries/turkey.py): çalışma ortamındaki 0.108 sürümü esas alınır; hareketli dini tarihler bu dönem için doğrulanmış tarihler kategorisindedir. Takvimde `tahmini` etiketi çıkarsa script durur.

## Genel COVID kısıtlamalarının kronolojisi

Saatler `Europe/Istanbul` yerel saatidir. Aralık başlangıcı dahildir, bitişi hariçtir. Örneğin 21:00–05:00 kısıtlamasında 21:00 saat kutusu kısıtlı, 05:00 kutusu serbesttir. `scope=genel`, genel nüfusa uygulanan kuralı anlatır; çalışma, sağlık, turist vb. istisnalar bulunduğundan herkesin fiilen evde kaldığı anlamına gelmez. Yaşa bağlı kısıtlamalar Faz 1 kapsamına alınmadı.

| Dönem / karar | Kodlanan genel kısıtlama | Resmi kaynak |
|---|---|---|
| 21–30 Kasım 2020 | 21 ve 28 Kasım Cumartesi 20:00 → Pazar 10:00; Pazar 20:00 → Pazartesi 05:00 | [İçişleri 18.11.2020/19161 genelgesinin PDF kopyası](https://izmo.tr/media/dbe19a93-c5c8-48b8-a508-3642cc0e7669/JpOLZQ/2020/Covid_18.11.2020.pdf?download=false) |
| 1 Aralık 2020 21:00 → 2 Mart 2021 05:00 | Hafta içi 21:00–05:00; Cuma 21:00 → Pazartesi 05:00 | [İstanbul Üniversitesi resmi yazı eki: İçişleri 30.11.2020/20076 genelgesi](https://cdn.istanbul.edu.tr/FileHandler2.ashx?f=sokaga-cikma-kisitlamalari.pdf) |
| Yılbaşı istisnası | 31 Aralık 2020 21:00 → 4 Ocak 2021 05:00 kesintisiz | [İçişleri: 30.12.2020 güncel genelge açıklaması, Soru 13](https://www.icisleri.gov.tr/kurumlar/icisleri.gov.tr/IcSite/illeridaresi/Haberler/Covid-19/GENELGE-SIKCA-SORULAN-SORULAR-30122020.pdf) |
| 2–29 Mart 2021 | İstanbul yüksek risk grubunda: her gece 21:00–05:00; Cumartesi 21:00 → Pazartesi 05:00 | [İçişleri: 02.03.2021 genelgesi ve İstanbul'un risk grubu](https://icisleri.gov.tr/koronavirus-ile-mucadelede-kontrollu-normallesme-sureci) |
| 30 Mart → 14 Nisan 2021 19:00 | İstanbul çok yüksek risk grubuna geçti: hafta içi 21:00–05:00; Cuma 21:00 → Pazartesi 05:00 | [İçişleri/Sivil Toplumla İlişkiler: 30.03.2021, 81 ile genelge](https://www.siviltoplum.gov.tr/afyonkarahisar/81-il-valiligine-koronavirus-tedbirlerinin-gozden-gecirilmesi-genelgesi-gonderildi) |
| 14 Nisan 2021 19:00 → 29 Nisan 2021 19:00 | Hafta içi 19:00–05:00; Cuma 19:00 → Pazartesi 05:00 | [İstanbul Valiliğinin 14.04.2021 tarihli resmi yazısı ve kısmi kapanma genelgesi](https://cdn.istanbul.edu.tr/FileHandler2.ashx?f=kismi-kapanmatedbirleri-4.pdf) |
| 23 Nisan istisnası | 22 Nisan 2021 19:00 → 26 Nisan 2021 05:00 kesintisiz | [Bursa Valiliği: İçişleri 21.04.2021/7377 genelgesi](https://www.bursa.gov.tr/il-hifzissihha-kurul-karari-2021-27) |
| Tam kapanma | 29 Nisan 2021 19:00 → 17 Mayıs 2021 05:00 kesintisiz | [İçişleri: 29.04.2021 tarihli resmi belge](https://www.icisleri.gov.tr/kurumlar/icisleri.gov.tr/icerikYonetimi/haberler/2021/04/Gorev-Belgesi-Duzenlenmesi.pdf) |
| 17 Mayıs 2021 05:00 → 1 Haziran 2021 05:00 | Hafta içi 21:00–05:00; Cuma 21:00 → Pazartesi 05:00 | [İçişleri 16.05.2021/8160 genelgesi; İESOB yazı ekindeki kopya](https://iesob.tr/uploads/dosyalar/genelgeler/1664.pdf) |
| 1 Haziran 2021 05:00 → 1 Temmuz 2021 05:00 | Pazartesi–Cumartesi 22:00–05:00; Cumartesi 22:00 → Pazartesi 05:00 | [İçişleri 01.06.2021/8878 genelgesi; MEB sunucusundaki elektronik imzalı belge](https://incesusmtio.meb.k12.tr/meb_iys_dosyalar/68/01/704500/dosyalar/2021_06/01110527_Haziran_AyY_NormalleYme.pdf) |
| 1 Temmuz 2021 05:00 | Genel COVID sokağa çıkma kısıtlamasının sonu | [Resmi kaldırılma duyurusu](https://www.ego.gov.tr/tr/haber/5722/1-temmuz-2021-itibariyla-uygulanacak-toplu-ulasim-tedbirleri) |

Ulusal kurallar için İçişleri genelgelerinin resmi kurum sitelerindeki yayımları kullanıldı; Mart risk grupları ayrıca İstanbul'un adı geçen kaynaklarla doğrulandı. Bazı eski resmi sayfalar aralıklı HTTP 500/zaman aşımı hatası verdiğinden erişilebilen resmi yeniden yayımlar da kullanıldı. Yerel güvenlik/etkinlik yasakları bu COVID takviminde taranmadı.

08.11.2026 güncellemesi: Dört ilçe duyurusu bağlantısı genelge PDF'leriyle değiştirildi. Doğrulanabilen yerlerde Bakanlığın kendi alan adı kullanıldı; diğerlerinde aynı Bakanlık belgesinin üniversite, MEB veya meslek kuruluşu sunucusundaki kopyasına gidiliyor. Bu kopyalar Bakanlık sunucusunda barındırılıyor diye sunulmaz. Kaynak metinlerine göre tarih/saat kuralları değişmedi.

`curfews.csv` bitişik/örtüşen kısıtlama aralıklarını birleştirir. Birleşen satırın `source` alanında ilgili resmi bağlantılar ` | ` ile tutulur. `calendar.csv.curfew_hours`, bu aralıkların her günle kesişiminden hesaplanır; çift sayım yapılmaz.

## Kontrol gününde kullanımı

`control_days.py`, maç ve kontrol tarihinin `rel_hour=-3…+3` saatlerindeki yedi kısıtlama bayrağını karşılaştırır. Yalnızca aynı saatlerde aynı genel kısıtlama durumu olan adaylar tutulur. Sadece günlük toplam saatlerin eşitliğine bakılmaz. Gece yarısını geçen pencerelerde ertesi günün kısıtlamaları da hesaba katılır.
