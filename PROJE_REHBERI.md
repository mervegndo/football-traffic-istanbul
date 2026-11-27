# Proje Rehberi (Ortak Sözleşme) · v2

*Futbol Maçlarının İstanbul'daki Yerel Trafiğe Etkisi · Merve + Emre · 07.11.2026 akşamı*

> **Bu dosya ne işe yarar?** İki kişinin ve kullandıkları iki farklı AI'nin (Claude ve ChatGPT) **aynı tanımlar, aynı
> dosya adları ve aynı sütun adlarıyla** çalışmasını sağlayan ortak sözleşme. Bir şeyi değiştirmek gerekirse önce takım
> arkadaşına sorulur, sonra bu dosya güncellenir. ChatGPT/Claude'a bu dosyayı verin ve en alttaki başlangıç promptunu kullanın.
>
> **v2'de ne değişti?** Emre'nin geri bildirimi işlendi: tek birincil hipotez (H1), diğerleri keşifsel; kontrol günü,
> saat yuvarlama ve halka kuralları kesinleşti; pandemi uyarısı eklendi; Faz 1 kapsamı daraltıldı; iş bölümü sadeleşti;
> stadyum koordinatları Wikipedia'dan düzeltildi. Kararların gerekçeleri için `KARARLAR.md`.

---

## 1. Teslimler ve kurallar
| Aşama | Tarih | İçerik | Rapor biçimi |
|---|---|---|---|
| Faz 1 | Pzt 09.11.2026 23:59 | Veri hazırlama + istatistiksel analiz + kısa rapor | **Hocanın verdiği Word şablonu** (`Project Report Template.docx`, kaynakça **APA**) |
| Final | 30.11.2026 23:59 | Modelleme + final rapor + sunum | Hocanın proje metnine göre **IEEE** şablonu (Overleaf) |

Geç teslim: 24 saate kadar −%20, 48 saate kadar −%50. AI kullanımı serbest ama raporda belirtilmeli ve her detayı ikimiz de açıklayabilmeliyiz.

## 2. Araştırma sorusu ve hipotezler

**Soru:** Süper Lig maçlarında stadyum çevresindeki geohash hücrelerinde ortalama trafik hızı, maç öncesi, sırası ve sonrasında benzer maçsız günlere göre düşüyor mu? Bu etki hangi koşullarda büyüyor veya küçülüyor?

**Birincil hipotez (tek ana test)**
> **H1:** Halka 0 ve 1'deki hücrelerde ortalama hız, maç günlerinde eşleştirilmiş kontrol günlerine göre düşüktür.
> Üç pencerede ayrı test edilir: `pre` (−3…−1 saat), `during` (0…+1), `post` (+2…+3).
> Üç test **Holm** yöntemiyle düzeltilir. Etki büyüklüğü (medyan fark, km/s ve %) ve **%95 bootstrap güven aralığı** raporlanır.

**Keşifsel hipotezler** (sonuçları "keşifsel" diye raporlanır, Benjamini-Hochberg FDR düzeltmesi uygulanır)
| # | Hipotez | Not |
|---|---|---|
| H2 | Derbilerde etki daha büyüktür. | Grup farkı **doğrudan** test edilir (iki grubun etki farkı), "birinde anlamlı, ötekinde değil" yeterli değildir. |
| H3 | Hafta içi akşam maçlarında etki hafta sonuna göre daha büyüktür. | Aynı |
| H4 | Etki uzaklıkla azalır (halka 0 > 1 > 2). | Halka bir mahalle düzeyi göstergesidir, kesin km değil. |
| H5 | Seyircisiz maçlarda (2020-21) etki, seyircili maçlardan küçüktür. | ⚠️ Pandemi dönemi: sokağa çıkma kısıtlamaları ve değişen ulaşım alışkanlıkları var. Karşılaştırma **yüzde fark** üzerinden, **kısıtlama dışı saatlerde**, etkileşim terimiyle yapılır. "Etki taraftar kaynaklıdır" gibi kesin bir nedensel iddia **kurulmaz**. |
| H6 | Şehir içi stadyumlarda etki otoyol kenarındakilerden büyüktür. | Ölçülebilir tanım: hücrenin gece (02–05) medyan hızı > 60 km/s ise "otoyol ağırlıklı". 5 stadyumla sınırlı, keşifsel. |

**Sağlamlık kontrolleri**
- **Placebo:** Aynı analizi maçtan 24 saat önce ve sonra aynı saatlere "sahte maç" koyarak tekrarlamak. Etki çıkmamalı.
- **Deplasman testi:** Takım deplasmandayken kendi stadyum hücrelerinde etki çıkmamalı.
- **Kontrol günü kuralı:** Ana kural yerine sadece ±7/±14 gün (Feng ve ark., 2026) kullanıldığında sonuç değişiyor mu?
- **Saat yuvarlama:** Başlama saati `floor` yerine en yakın saate yuvarlandığında sonuç değişiyor mu?

## 3. Kapsam
- **Stadyumlar (5):** Fenerbahçe, Beşiktaş, Galatasaray, Başakşehir, Kasımpaşa. Kapsam sorunu çıkarsa geri dönüş planı: 3 büyükler.
- **Sezonlar:** 2020-21 → Ocak 2025 (İBB verisinin bittiği ay). Sadece **Süper Lig**.
- **Faz 2'ye ertelenenler:** Kupa ve Avrupa maçları, seyirci sayısı, okul tatili, Ramazan, milli maç ve maraton gibi büyük etkinlikler, OSM yol ağı, toplu taşıma verisi.

### Stadyumlar
Koordinatlar İngilizce Wikipedia'dan alındı. Beşiktaş'ınki alınamadı, eski script'ten geliyor. **Hepsini Google Maps'te kontrol edin.**

| stadium_id | Stadyum | Ev sahibi (TFF'deki ad) | lat | lon | geohash6 | Not |
|---|---|---|---|---|---|---|
| `FB` | Ülker (Şükrü Saracoğlu) | Fenerbahçe | 40.98778 | 29.03694 | `sxk9hv` | |
| `BJK` | Tüpraş Stadyumu | Beşiktaş | 41.03917 | 28.99417 | `sxk97y` | 27.11.2026'da düzeltildi: eski değer (41.0391, 29.0073) ~1,1 km doğudaki, verisi olmayan `sxk9kn` hücresine düşüyordu. Stadyum `sxk97y`/`sxk97z` sınırında; ikisi de halka 0-1'de |
| `GS` | RAMS Park | Galatasaray | 41.10278 | 28.99056 | `sxk9gd` | Otoyol (TEM) ağırlıklı olabilir |
| `IBFK` | Başakşehir Fatih Terim | Başakşehir | 41.12278 | 28.80861 | `sxk3zw` | Otoyol ağırlıklı olabilir |
| `KAS` | Recep Tayyip Erdoğan | Kasımpaşa | 41.03278 | 28.97250 | `sxk97m` | |

## 4. Kesinleşmiş tanımlar ve kurallar

**Saat dilimi:** Tüm zamanlar Europe/Istanbul (UTC+3, 2016'dan beri yaz saati yok). **61 ayın hepsinde doğrulandı (07.11): İBB `DATE_TIME` yerel saattir.** Gerekçe: (1) hiçbir ayın hafta içi hız profilinde 3 saatlik kayma yok, normal aylarda akşam en yavaş saat 18, sabah 8; (2) `collect_ibb.py tzcheck` ile bilinen maç akşamlarında hız düşüşü başlama saatine hizalı, en büyük düşüş `rel_hour` +2/+3'te. Ayrıntı: `docs/IBB_KAPSAM_OZETI.md`. Kullanılan maç saatleri TFF verisi gelince tekrar kontrol edilecek.

**Göreli saat (`rel_hour`) ve saat yuvarlama:** `rel_hour = floor(saat) − floor(kickoff)`. Yani başlama saatini içeren saatlik kutu 0'dır. Örnek: 20:45 maçında 20:00–20:59 kutusu `rel_hour = 0`. Pencereler `pre` = −3…−1, `during` = 0…+1, `post` = +2…+3.

**Halka (ring):** `src/geo_utils.py → ring_cells()` ile stadyumun kendi hücresinden hesaplanır (0 = kendi hücresi, 1 = 8 komşu, 2 = sonraki 16). Kendi hücresi veride yoksa (Beşiktaş) o stadyum halka 1–2 ile temsil edilir ve bu raporda yazılır. Halka bir mahalle düzeyi göstergesidir, kesin mesafe değil.

**Ortak hücreler (kesinleşti 07.11):** Beşiktaş ve Kasımpaşa halkaları 6 hücrede çakışıyor (`sxk97s, sxk97t, sxk97w, sxk97x, sxk97y, sxk97z`). Bu hücreler iki stadyumda da kullanılır: `traffic_cells.parquet`'te her stadyum için ayrı satır olarak durur, her maç kendi stadyumunun hücreleriyle analiz edilir. Kontrol günü kuralı 5 stadyumdan herhangi birinde maç olan günleri zaten çıkardığı için diğer stadyumun maçı kontrol gününe karışmaz. BJK ve KAS'ın aynı gün iç sahada oynadığı **8 tarih (16 maç: 8 BJK + 8 KAS)** `overlap_same_day = 1` ile işaretlenir. Bu maçlar **H1 ana analizinden çıkarılır**, sağlamlık kontrolünde dahil edilerek tekrar test edilir.

**Sabit hücre paneli (kesinleşti 07.11):** Her stadyum için yalnızca saatlerin en az %80'inde verisi olan hücreler kullanılır. Böylece maç ve kontrol günleri **aynı hücrelerle** karşılaştırılır. **Payda:** İBB verisinin tamamındaki saatler (01.01.2020–31.01.2025, 44.592 saat). Analiz dönemiyle (01.08.2020–31.01.2025, 39.480 saat) hesaplandığında da panel birebir aynı çıkıyor. **Duyarlılık:** Panel seçimi %72–88 (tüm dönem) ve %78–89 (analiz dönemi) eşik aralığında değişmiyor. Bu sadece *panelin* değişmediğini söyler. *Etki sonuçlarının* eşiğe duyarsız olduğu, analiz %70 ve %90 ile tekrarlanmadan iddia edilmez. **Raporlanacak hücre sayıları** (halka 0 / 1 / 2): FB 1/8/14, BJK 0/5/15, GS 1/7/14, IBFK 1/5/9, KAS 1/8/12. Panel dışı kalanlar: Haziran 2021'deki geçici hücreler, BJK `sxk9kq` (%30), IBFK `sxk9bj` (%71) ve `sxk3zm` (%23). Panel, seçilen hücrelerdeki saatlik eksikleri tek başına çözmez. Onu aşağıdaki pencere kapsamı kuralı ele alır. Uygulama: `build_dataset.py panel` → `cell_panel.csv`.

**Ana sonuç değişkeni:** `avg_speed` (km/s). `n_vehicles` sadece **göreli yoğunluk** göstergesidir. "Araç sayısı arttı" gibi ifade kullanılmaz.

**Kontrol günü kuralı (ana kural):**
1. Adaylar: maçla **aynı hafta günü**, maçtan **±1, ±2, ±3, ±4 hafta** önce ve sonra (en fazla 8 gün).
2. Çıkarılanlar: 5 stadyumdan herhangi birinde maç olan günler, resmi tatil ve arife günleri, o pencerede trafik kapsaması %80'in altında olan günler (kapsam tanımı aşağıda). **Öneri (07.11):** Penceredeki genel sokağa çıkma kısıtlaması durumu maç gününden farklı olan günler de çıkarılır.
3. Kalan adayların **medyanı**, hücre × `rel_hour` bazında baseline olur.
4. En az **3 kontrol günü** kalmazsa o maç analizden çıkar ve sayısı raporlanır.

**Eksik veri:** Maç penceresinde eksik saat **doldurulmaz**. Penceredeki kapsaması %80'in altındaki maçlar çıkarılır ve sayısı raporlanır. Eksik saat asla 0 hız sayılmaz.

**Kapsam tanımı (öneri, 07.11):** Pencere = `rel_hour` −3…+3 (7 saat, gece yarısını geçebilir). **Kapsam = verisi olan (panel hücresi × saat) / (panel hücre sayısı × 7).** Aynı formül maç gününe ve kontrol günlerine uygulanır (kontrol gününde maçın başlama saati kullanılır). Örnek: FB'nin 23 panel hücresi var, 161 hücre-saatin en az 129'unda veri olmalı. Hazır fonksiyon: `from build_dataset import load_stadium_hourly, window_coverage`.

**Analiz birimi:** İstatistiksel test için birim **maç**. Her maç ve her pencere için tek bir fark değeri üretilir (maç günü hızı − baseline). Binlerce hücre-saat satırı bağımsız gözlem gibi sayılmaz. Regresyonda standart hatalar **maç bazında kümelenir**.

**Regresyon (ikincil analiz, Merve):** Veri, maç günleri ve onların kontrol günlerindeki `rel_hour` −4…+4 saatleri.
`avg_speed ~ match_day × window + C(stadium) × C(hour) + C(dow) + C(year_month) + yağış + sıcaklık`, SE maç bazında kümelenmiş.
`match_day × window` katsayısı "maç günü bu pencerede kontrol gününe göre ne kadar farklı" sorusunu cevaplar. Bunu difference-in-differences diye adlandırırsak varsayımlarını (paralel eğilim: maç öncesi saatlerde iki grup benzer seyretmeli) grafikle gösteririz.

**Pandemi dönemi:** 2020-21 sezonu `period = "covid_no_fans"` olarak işaretlenir. Sokağa çıkma kısıtlamalarının tarih ve saatleri resmi kaynaktan doğrulanıp `calendar.csv`'ye eklenir. Kısıtlama saatlerindeki gözlemler H5'te kullanılmaz.

## 5. Ortak veri şemaları
Genel: sütunlar küçük harf `snake_case`, zamanlar `datetime_local` (`YYYY-MM-DD HH:00:00`), ara tablolar parquet, küçük tablolar CSV.

**`data/interim/traffic_cells.parquet`** (Merve, `collect_ibb.py`)
`datetime_local, geohash, stadium_id, ring, min_speed, max_speed, avg_speed, n_vehicles`

**`data/interim/ibb_coverage.csv`** (Merve): her ay için `ym, hours_present, hours_expected, missing_full_days, missing_partial_days`, ayrıca stadyum başına hücre kapsaması.

**`data/interim/citywide_hourly.parquet`** (Merve): `datetime_local, n_cells, avg_speed_city, vehicles_city` (şehir geneli kontrol).

**`data/interim/cell_panel.csv`** (Merve, `build_dataset.py panel`): `stadium_id, geohash, ring, hours_present, median_speed, median_vehicles, share_hours, in_panel, shared_with`

**`data/interim/stadium_hourly.parquet`** (Merve, `build_dataset.py panel`): stadyum × **her** saat (verisi olmayan saatler dahil): `datetime_local, stadium_id, n_panel_cells, n_cells_present, coverage, speed_r0, speed_r1, speed_r2, speed_r01, vehicles_r01`. Hızlar panel hücrelerinin basit ortalaması. `speed_r01` H1'in ana ölçüsü.

**`data/interim/matches.csv`** (Emre, `collect_fixtures.py`)
| sütun | açıklama |
|---|---|
| `match_id` | TFF `macId` |
| `season` | `2023-24` |
| `week` | hafta |
| `kickoff_local` | `YYYY-MM-DD HH:MM:00` |
| `home_team`, `away_team` | TFF'deki adlar |
| `stadium_id` | ev sahibine göre (`FB/BJK/GS/IBFK/KAS`, diğerleri boş) |
| `is_derby` | iki takım da {Galatasaray, Fenerbahçe, Beşiktaş} ise 1 |
| `fans_allowed` | 2020-21 = 0, sonrası 1 (geçiş tarihleri doğrulanacak) |
| `home_goals`, `away_goals` | sadece betimsel, **tahmin modelinde kullanılmaz** (maçtan önce bilinmez) |

**`data/interim/weather_hourly.csv`** (Emre, `collect_weather.py`)
`datetime_local, stadium_id, temperature_2m, precipitation, rain, snowfall, wind_speed_10m, weather_code`  
API isteğinde `timezone=Europe/Istanbul` olmalı (yoksa saatler UTC gelir). Raporda: Open-Meteo Historical Weather API, varsayılan model ayarı, istek parametreleri `docs/data_dictionary.md`'de.

**`data/interim/calendar.csv`** (Emre, `collect_calendar.py`)
`date, is_public_holiday, holiday_name, is_arife, curfew_hours` (`curfew_hours` = o gün genel kısıtlama altındaki saat sayısı, `curfews.csv`'den türetilir). *Öneri (07.11), eski `curfew_start_hour/curfew_end_hour` yerine.*

**`data/interim/curfews.csv`** (Emre, öneri 07.11): her kısıtlama aralığı bir satır: `start_local, end_local, scope, description, source`. Örn. hafta sonu yasağı tek satır: Cuma 21:00 → Pazartesi 05:00. `scope` = `genel` (herkes) / `yas` (yaşa bağlı). Faz 1'de sadece `genel` kullanılır. Her satırda resmî kaynak linki zorunlu, varsayımla doldurulmaz.

**`data/interim/control_days.csv`** (Emre): `match_id, control_date, week_offset`

**`data/processed/analysis_dataset.parquet`** (Merve, `build_dataset.py`): hücre × saat, tüm özellikler birleşik.

## 6. Kod yapısı ve ortam
```
football-traffic-istanbul/
├── PROJE_REHBERI.md, KARARLAR.md, README.md, requirements.txt, requirements-lock.txt
├── legacy/                 # eski data_pipeline.py (referans, buradan parçalar taşınıyor)
├── src/
│   ├── geo_utils.py        # geohash + halka (hazır)
│   ├── collect_ibb.py      # Merve
│   ├── collect_fixtures.py # Emre
│   ├── collect_weather.py  # Emre
│   ├── collect_calendar.py # Emre
│   ├── control_days.py     # Emre
│   └── build_dataset.py    # Merve
├── notebooks/              # 01_..., herkes kendi notebook'unu düzenler
├── reports/figures/
└── docs/ (data_dictionary.md, AI_USAGE.md, LITERATUR.md)
```
- **Python 3.13**, proje klasöründe `.venv`. Paketler `pip install -r requirements-lock.txt` ile kurulur (iki bilgisayarda aynı sürümler).
- **Repo OneDrive/Drive ile senkronize olan bir klasörde durmaz** (örn. `C:\Users\<ad>\Documents\GitHub\`).
- Veri GitHub'a girmez. Ham İBB verisi indirenin bilgisayarında kalır, sıkıştırılmış yedeği Drive'a konur (açılıp kontrol edilir). İşlenmiş küçük dosyalar Drive'da paylaşılır.
- Git: çalışmadan önce Pull, bitince Commit + Push. Herkes kendi dosyasını düzenler. Ortak dosya değişikliği önce haber verilir.

## 7. İş bölümü
| | Merve | Emre |
|---|---|---|
| Veri | İBB: tüm aylar, saat dilimi doğrulama, hücre/halka tablosu, kapsam raporu, ham veri yedeği | Fikstür (TFF, 5 sezon Süper Lig), hava, resmi tatil + pandemi kısıtlamaları |
| Hazırlama | Birleştirme + feature engineering + kalite kontrolleri | Kontrol günü eşleştirme |
| Analiz | Regresyon + deplasman testi + harita/şehir geneli grafikleri | H1 Wilcoxon + keşifsel testler + placebo + saatlik hız eğrileri |
| **Ortak** | Veri birleştirme kontrolü, kalite kontrolü, data dictionary, rapor yazımı ve son okuma | |

**Çapraz kontrol:** Herkes diğerinin kodunu en az bir kere okuyup çalıştırır ve "sunumda anlatabilirim" diyene kadar sorar.

## 8. Zaman çizelgesi (Pazartesi'ye iş yok)
| Zaman | Merve | Emre |
|---|---|---|
| **Cmt 18:00–19:00** | `legacy/` ve dokümanları commit + push, `requirements-lock.txt` üret | Repo'yu senkron dışı klasöre clone, `.venv` (3.13), lock dosyasından kurulum |
| **Cmt 19:00–23:30** | `collect_ibb.py` (API'den ay listesi), 2 yerel ayla test, saat dilimi doğrulama, **tam indirmeyi başlat** | `collect_fixtures.py` (eski TFF scraper'ını 5 sezona genişlet), `collect_weather.py`, `collect_calendar.py` |
| **Gece** | İndirme + sıkıştırılmış yedek | |
| **Paz 08:30** | 🔄 Ortak kontrol: tablolar şemaya uyuyor mu? | |
| **Paz 09:00–11:00** | `build_dataset.py` + kalite kontrolleri | `control_days.py` + placebo kurgusu |
| **Paz 11:00–13:00** | Regresyon + deplasman testi + haritalar | H1 testleri + keşifsel testler + saatlik eğriler |
| **Paz 13:00** | 🔄 Teslim noktası: veri seti, grafikler ve sonuçlar hazır | |
| Paz öğleden sonra → Pzt | Rapor yazımı ve tampon zaman | |

## 9. Kalite kontrolleri (raporlanacak)
Ay başına satır ve eksik saat; tekrar eden `(datetime_local, geohash)` yok; 0 < hız < 200; saat dilimi kontrolü; sezon başına takım iç saha maç sayısı makul; hava verisinde boşluk yok; rastgele 10 maç TFF sitesiyle elle karşılaştırılır; çıkarılan maç sayısı ve nedenleri.

## 10. AI kullanımı
`docs/AI_USAGE.md` dosyasına tarih, kişi, araç, ne için kullanıldı ve nasıl doğrulandı yazılır. AI çıktısı çalıştırılıp kontrol edilmeden kullanılmaz.

---

## Başlangıç promptu (ChatGPT veya Claude'a ilk mesaj)
```
Bir veri bilimi ders projesinde bana yardım edeceksin. Ekteki PROJE_REHBERI.md iki kişilik ekibimizin ortak
sözleşmesi. Takım arkadaşım farklı bir AI asistanıyla çalışıyor, bu yüzden:
1. Dosya adlarına, sütun adlarına, saat dilimine ve tanımlara (rel_hour, halka, kontrol günü kuralı, pencereler,
   analiz birimi) harfiyen uy. Değiştirmen gerekirse önce bana sor ve nedenini açıkla.
2. Veri bilimine yeniyim. Her adımı ve kodu açıkla: ne yapıyor, neden bu yöntem, alternatifi ne, sonucu nasıl yorumlarım.
3. Kodu küçük, çalıştırılabilir parçalar hâlinde ver ve her parçadan sonra çıktıyı neye bakarak kontrol edeceğimi söyle.
4. Emin olmadığın bilgileri uydurma, nasıl doğrulayacağımı söyle.
Benim görevlerim "7. İş bölümü" tablosundaki [Merve / Emre] sütunu ve "8. Zaman çizelgesi". legacy/data_pipeline.py
dosyasında daha önce yazılmış ve kısmen test edilmiş kod var, mümkünse onu temel al. Nereden başlayalım?
```
