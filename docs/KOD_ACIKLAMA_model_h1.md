# `src/model_h1.py` nasıl çalışıyor, neden böyle yazıldı

*22.11.2026 · Final aşaması, H1 regresyon modeli. İkiniz de okuyun: sunumda ve IEEE raporunda bu modelin her adımını
anlatabilmeniz gerekiyor. Yanında üç yardımcı script var: `collect_calendar_faz2.py` (okul tatili, Ramazan, iftar),
`collect_events.py` (stadyumdaki diğer etkinlikler) ve `report_model_h1.py` (rapor ve şekiller). Onlar en sonda.*

## Tek cümlede
Faz 1'deki "maç günü hızı ile aynı maçın kontrol günlerini karşılaştır" fikrini **bir regresyon** olarak kurar. Böylece
maç günü ile kontrol günleri arasında **günden güne değişen** başka farkları (yağmur, sıcaklık, okul tatili, Ramazan/iftar,
tatil, maraton) aynı anda düzeltir. Sonra etkinin **ne zaman** (saat saat) ve **hangi koşulda** (stadyum, derbi, seyirci,
hafta sonu, başlama saati) büyük olduğuna bakar ve sonucu placebo ile deplasman testinde sınar.

## Akış
```
load_inputs           → Faz 1 tabloları + calendar_faz2.csv + events.csv
drop_event_controls   → aynı stadyumda başka etkinlik olan kontrol günlerini çıkar
prepare               → yığılmış panel (maç günü + kontrol günleri, hücre × saat) + kontrol değişkenleri
M0, M1                → ana model (kontrol değişkensiz ve kontrol değişkenli), Holm
event_study           → saat saat etki (−6 … +6), öncü saat testi, stadyum stadyum
stadium_effects, M2   → stadyuma göre etki, etkileşim modeli (BH-FDR)
sağlamlık             → 7 alternatif kurulum + placebo ±24 saat + deplasman testi
report_model_h1       → reports/MODEL_H1_RAPORU.md ve reports/figures/model_*.png
```

---

## Önce fikir: Faz 1 ile Faz 2 arasındaki fark

Faz 1'de her maç için tek bir sayı hesapladık: *maç günü hızı − kontrol günlerinin medyanı*. Sonra 283 maçın bu
farklarına Wilcoxon testi uyguladık. Bu yaklaşım sağlam ama bir eksiği var. Diyelim maç günü yağmur yağdı, kontrol
günlerinde yağmadı. O zaman farkın bir kısmı maçtan değil yağmurdan gelir ve Faz 1 bunu ayıramaz.

Regresyonda aynı karşılaştırmayı yaparken yağmuru da modele koyarız. Model, "yağmurun her mm'si hızı ne kadar
düşürüyor" sorusunu **bütün günlerden** öğrenir ve maç etkisini bundan arındırır.

**Önemli sonuç:** Kontrol değişkenleri etkiyi neredeyse hiç değiştirmedi (M0 ile M1 arasındaki fark ≤ 0,13 puan).
Bu iyi haber. Faz 1'deki eşleştirme (aynı hafta günü, aynı saat, ±1-4 hafta) bu etkenleri zaten dengelemiş demek.

---

## Bölüm bölüm

### 1. `load_inputs()`: girdiler
- Faz 1'in bütün `data/interim` tabloları okunur. Yenileri `calendar_faz2.csv` ve `events.csv`.
- Bu ikisi yoksa script durmaz, uyarı yazar ve ilgili değişkenleri 0 kabul eder (`read_optional`). **Neden?** Biri eksik
  olduğunda modelin geri kalanı yine denenebilsin. Ama rapordaki sayılar ikisi de varken üretilmeli.

### 2. `stadium_event_dates()` + `drop_event_controls()`: kirli kontrol günlerini atmak
- Emre'nin kontrol günleri "o stadyumda Süper Lig maçı olmayan" günler. Ama aynı stadyumda o gün Avrupa kupası, Türkiye
  Kupası, milli maç, hazırlık maçı ya da başka bir takımın lig maçı olabilir. Örneğin Eyüpspor 2024-25'te Kasımpaşa'nın
  stadyumunda oynadı.
- O gün trafik zaten yavaştır. Kontrol günü olarak kullanılırsa baseline aşağı iner ve maç etkisi **olduğundan küçük**
  görünür. Bu yüzden bu günler çıkarılır. Toplam **44 kontrol günü** çıktı.
- **Ortak hücreler:** BJK ve KAS'ın 6 hücresi ortak. Kasımpaşa'daki bir etkinlik Beşiktaş'ın kontrol gününü de bozar
  (`SHARED` sözlüğü).
- Maç penceresi gece yarısını geçebilir (ör. 21:00 maçında +3 saat 00:00 olur). Bu yüzden pencerenin dokunduğu **bütün
  tarihlere** bakılır.
- Sağlamlıkta bu günler geri konup model yeniden kurulur (`R_keep_event_controls`). Sonuç neredeyse aynı.

### 3. `stacked_panel()`: "yığılmış eşleşmiş panel"
- Bir satır şu demek: **(maç, gün, hücre, göreli saat)**. Her maç için o maçın günü ve o maçın kontrol günleri **aynı
  tabloda** alt alta durur. "Yığılmış" (stacked) denmesinin sebebi bu.
- Kural Faz 1 ile birebir aynı: bir (maç, hücre, saat) grubu, **maç günü değeri varsa ve en az 3 kontrol günü değeri
  varsa** kullanılır (`MIN_CONTROLS = 3`). Böylece regresyon, Faz 1'deki fark hesabıyla aynı hücre-saatlere dayanır.
- Sadece halka 0-1 alınır (H1'in ana ölçüsü). Halka 2 sağlamlıkta ayrıca denenir.
- Sonuç: 80.286 satır, 276 maç, 14.161 grup. (283 maçın 7'si, etkinlikli kontrol günleri çıkınca hiçbir hücre-saatte
  3 kontrol değeri bulamadığı için düştü.)

### 4. `add_covariates()`: kontrol değişkenleri
Hepsi **saat düzeyinde** eklenir, çünkü maç günü ile kontrol günü arasında farklı olabilecek şeyler bunlar.

| Değişken | Nereden | Not |
|---|---|---|
| `precip_mm`, `temp_c`, `wind_kmh`, `snow` | Emre'nin `weather_hourly.csv` (Open-Meteo) | Kar 0/1 yapıldı, çünkü çok nadir |
| `holiday` | `calendar.csv` (resmi tatil veya arife) | Kontrol günleri zaten tatil değil, bu yüzden az satırda 1 |
| `school_holiday` | `calendar_faz2.csv` | MEB takvimi |
| `ramadan`, `pre_iftar`, `iftar` | `calendar_faz2.csv` | İftar saati kutusu ve bir önceki kutu |
| `city_event` | `events.csv`, `CITY` satırları | İstanbul Maratonu yol kapamaları |

- **Takvim değişkenlerinde saat kutusunun kendi tarihi** kullanılır. 21:00 maçının 00:00 kutusu ertesi güne aittir. O gün
  tatilse o kutu tatil sayılır.
- **`iftar_flags`:** İftar 19:13 ise 19:00-19:59 kutusu `iftar=1`, 18:00-18:59 kutusu `pre_iftar=1` olur. Ramazan'da
  iftardan hemen önce trafik sıkışır, iftar saatinde ise yollar boşalır. Model bunu gördü: iftar saatinde hız **+8,2 %**.
  Bu "beklenen" bir sonuç ve değişkenin doğru kodlandığını gösteriyor.
- Çıktı değişkeni `y = log(hız)`. **Neden log?** Etkiyi yüzde olarak okumak için. Hızı 60 km/s olan bir otoyol hücresinde
  3 km/s ile hızı 20 km/s olan bir mahalle hücresinde 3 km/s aynı şey değildir. Log ölçeğinde ikisi de "yüzde kaç düştü"
  diye karşılaştırılır. Sağlamlıkta km/s ölçeği de raporlanır.

### 5. `window_dummies()` ve `hour_dummies()`: maç etkisi değişkenleri
- `MAC_pre = 1` ise satır **maç gününe** ve **maç öncesi penceresine** (−3..−1) aittir. Kontrol günlerinde hep 0'dır.
  `MAC_during` (0..+1) ve `MAC_post` (+2..+3) de aynı.
- Olay çalışması için her saat için ayrı bir değişken var: `MAC_h-6` … `MAC_h+6`.

### 6. `fit_fe()`: sabit etkili regresyon (modelin kalbi)
Model:
```
log(hız) = b_pre·MAC_pre + b_during·MAC_during + b_post·MAC_post + g·(kontrol değişkenleri)
           + a[maç × hücre × saat] + hata
```
- `a[...]` **sabit etki** (fixed effect, FE). Her (maç, hücre, göreli saat) grubunun kendi seviyesi var demek. Örneğin
  "22.10.2023 FB maçı, Kadıköy'deki şu hücre, başlama saati" grubunun normal hızı 35 km/s olabilir, başka bir grubun 60.
- Bu binlerce sabiti tek tek tahmin etmek yerine **her değişkenden kendi grubunun ortalaması çıkarılır**
  (*demeaning* / *within* dönüşümü). Matematikte bu, her gruba ayrı bir dummy değişken koymakla **birebir aynı katsayıyı**
  verir. Bunu `tests/test_model_h1.py` içinde gerçekten kontrol ediyoruz.

**Küçük örnek (elle hesaplanabilir):** Bir grupta maç günü log hız 3,40, üç kontrol günü 3,50, 3,48, 3,52.
- Grup ortalaması 3,475. Ortalama çıkarılınca y: −0,075, +0,025, +0,005, +0,045.
- MAC: 1, 0, 0, 0 → ortalama 0,25 → ortalama çıkarılınca 0,75, −0,25, −0,25, −0,25.
- Eğim = Σ(MAC·y) / Σ(MAC²) = (−0,05625 − 0,01875) / 0,75 = **−0,10**.
- Bu tam olarak **maç günü − kontrol ortalaması** = 3,40 − 3,50. Yani kontrol değişkeni yokken model, Faz 1'deki
  farkların (log ölçeğinde, medyan yerine ortalama ile) ağırlıklı ortalamasını alıyor. Kontrol değişkenleri eklenince
  bu farklar yağmur, iftar gibi etkilerden arındırılıyor.

Diğer ayrıntılar:
- **Sabit terim yok**, çünkü grup ortalaması onu zaten aldı.
- **Grup içinde hiç değişmeyen değişken** (ör. bir maçın bütün günleri aynı okul döneminde) o grupta bilgi taşımaz. Hiçbir
  grupta değişmiyorsa tahmin edilemez ve otomatik çıkarılır (`dropped_terms`). Bu sette hiçbiri çıkmadı.
- **Standart hata maça göre kümelenmiş (cluster).** Aynı maçın satırları birbirinden bağımsız değil (aynı akşam, aynı
  hava). Kümeleme, "elimizde 80 bin bağımsız gözlem var" yanılgısını önler. Etkin örneklem 276 maçtır. Sabit etki grupları
  maçın içinde olduğu için ek serbestlik derecesi düzeltmesi gerekmez.

### 7. `match_weights()`: her maç eşit sayılsın
- Halka 0-1'de Kadıköy'ün 9, Beşiktaş'ın 5 hücresi var. Ağırlık olmasaydı çok hücreli stadyumlar sonucu domine ederdi.
- Ağırlık = 1 / (o maçın o penceredeki grup sayısı). Böylece her maç her pencerede **toplam 1** ağırlık alır. Bu, KARARLAR'daki
  "analiz birimi maç" kararının regresyondaki karşılığıdır.
- Ağırlık grubun içinde sabit olduğu için ortalama çıkarma işlemi bozulmaz.
- Sağlamlıkta ağırlıksız sürüm de var (`R_unweighted`): etki biraz daha büyük, çünkü o zaman Kadıköy'ün hücreleri daha çok sayılıyor.

### 8. `coef_table()` + `summarize_scenario()`: sayıları okunur hâle getirmek
- `b` log farkıdır. Yüzdeye çevirme: **100·(e^b − 1)**. Örneğin b = −0,097 → −9,2 %.
- %95 güven aralığı da aynı dönüşümle yüzdeye çevrilir.
- **Tek yönlü p** (H1'in yönü: hız düşer). b < 0 ise p_tek = p_iki / 2.
- **Holm düzeltmesi** 3 pencere üzerinde. H1 bir aile: "üç pencerenin en az birinde etki var" demek için üçünü birlikte
  düzeltmek gerekir. Faz 1 ile aynı kural.
- Placebo ve deplasman testlerinde **iki yönlü** p kullanılır, çünkü orada "etki yok" bekliyoruz ve iki yönde de sapma
  ilginçtir.

### 9. `event_study()`: saat saat etki ve öncü saat testi
- Pencere yerine her saat için ayrı katsayı tahmin edilir (−6 … +6).
- **Neden −6..−4?** Bu saatlerde maç trafiği henüz olmamalı. Orada da etki görürsek iki ihtimal var: ya taraftar çok erken
  geliyor ya da kontrol günleri maç gününden zaten farklı. Bu yüzden −6, −5, −4 katsayılarının **birlikte** sıfır olup
  olmadığı bir **Wald testi** ile sınanır.
- Sonuç: birlikte sıfır değiller (p < 0,0001). Ama aynı model **stadyum stadyum** kurulunca düşüşün en çok Kadıköy ve
  Seyrantepe'de olduğu, Başakşehir ve Kasımpaşa'da olmadığı görülüyor. Kontrol günü seçimi bozuk olsaydı her stadyumda
  görülmesi beklenirdi. Bu yüzden raporda "öncü etki, büyük stadyumlarda erken gelen taraftarla uyumlu ama kanıtlanmadı"
  diye yazılmalı. Etki +5 ve +6'da sıfıra dönüyor; bu da karşılaştırmanın kaymadığını destekliyor.
- Teknik not: Wald testi bir kısıt matrisi `R` ile yapılıyor. Kısıtı yazı olarak (`"MAC_h-6 = 0"`) vermek değişken
  adındaki `-` işareti yüzünden hata veriyordu.

### 10. `stadium_effects()` ve `heterogeneity()` (M2): etki hangi koşulda büyük?
- **Stadyum etkileri:** Her pencere değişkeni her stadyum için ayrı yazılır (`MAC_post@FB` gibi). Sonuç: maç sonrası
  Seyrantepe −20 %, Kadıköy −15 %, Beşiktaş −8 %, Kasımpaşa −1 %, Başakşehir 0.
- **Etkileşim modeli (M2):** `MAC_w × özellik`. Özellikler: başlama saati bandı (13-17, 20+), hafta sonu, derbi, seyircisiz
  2020-21 sezonu ve stadyum. **Referans maç:** Kadıköy, 19:00 başlama, hafta içi, derbi değil, seyircili. Etkileşim
  katsayısı "bu özellik varken etki referanstan kaç puan farklı" demektir. Pozitif sayı = düşüş daha küçük.
- 27 etkileşim testi var (3 pencere × 9 özellik). Bu yüzden **BH-FDR** ile düzeltilir (q değerleri). Bu kısım keşifsel.
- **Seyircisiz sezon dikkat:** 2020-21 pandemi kısıtlamalarıyla iç içe. "Seyirci yokken etki zayıf" gözlemi doğru ama
  nedensel yorum yapılmaz (KARARLAR).
- Başlama saati bandı, stadyum sabit tutulunca anlamlı değil. Faz 1'deki keşifsel bulguyla aynı: başlama saati etkisi
  aslında stadyum farkıydı.

### 11. `placebo_runs()`: sahte maç günü testi
- Maçlar 24 saat geri (−24) ve ileri (+24) kaydırılır, aynı model kurulur. Gerçek bir maç yokken etki **çıkmamalı**.
- Kurallar Emre'nin `analyze_h1.py` placebo'suyla aynı. Kaydırılan gün herhangi bir gerçek maç günü, tatil, arife ya da o
  stadyumda etkinlik günü ise kullanılmaz (`ordinary_day`). Sebebi `model_h1_placebo_audit.csv` dosyasında yazılı.
- Sahte günlerin kontrol günleri **Emre'nin `select_controls` fonksiyonu** ile seçilir, gerçek maç günleri yasaklı tarih
  olarak verilir. Yani kontrol seçimi için ikinci bir kural yazılmadı.
- Sonuç: 6 karşılaştırmanın hiçbiri Holm sonrası anlamlı değil. Hepsi ±1,2 %'in içinde.

### 12. `away_events()` + `away_run()`: deplasman testi (Faz 1'de yoktu)
- Soru: hız düşüşü "takımın maçı olduğu için mi" (ör. insanlar evde/kafede maç izliyor) yoksa "stadyumda maç olduğu için
  mi"?
- Test: 5 takım **deplasmandayken**, maç saatinde **kendi stadyumlarının** hücrelerine aynı model uygulanır. Stadyumda
  kalabalık yok ama takımın taraftarı yine maç izliyor.
- O gün stadyumun kendisinde (veya ortak hücreli komşusunda) maç ya da etkinlik varsa gün kullanılmaz.
- Sonuç: 251 deplasman maçında etki sıfıra yakın. **Hız düşüşü stadyumdaki maçtan geliyor**, takımın oynamasından değil.
  Bu, H1 için güçlü bir yanlışlama testi.

### 13. `main()`: sağlamlık senaryoları

| Senaryo | Ne değişiyor | Neden |
|---|---|---|
| `M0_no_covariates` | Kontrol değişkeni yok | Faz 1'e en yakın hâl, kontrol değişkenlerinin katkısını gösterir |
| `M1_kmh_scale` | y = km/s | Sunumda "kaç km/s" demek için |
| `R_unweighted` | Ağırlık yok | Ağırlık seçimi sonucu değiştiriyor mu? |
| `R_cluster_month` | SE aya göre kümelenmiş | Aynı kontrol günleri birden çok maçta kullanılabiliyor; daha muhafazakâr SE |
| `R_drop_2020_21` | Seyircisiz sezon yok | Pandemi sezonu sonucu bozuyor mu? |
| `R_keep_event_controls` | Etkinlikli kontrol günleri geri | Etkinlik temizliği sonucu değiştiriyor mu? |
| `R_include_overlap` | Aynı gün 2 maçlı günler dahil | Faz 1'de çıkarılan 16 maç |
| `R_controls_2weeks` | Kontrol ±1-2 hafta | Daha yakın kontroller (örneklem 112 maça düşüyor) |
| `R_ring2_spillover` | Halka 2 | Etki stadyumdan uzaklaştıkça azalıyor mu? |

Hepsinde sonuç aynı yönde. En büyük değişiklik 2020-21 çıkarılınca oluyor: etki büyüyor (maç sonrası −11,3 %).

### 14. Çıktılar ve `manifest.json`
- `data/processed/model_h1_results.csv`: bütün senaryolar ve pencereler (rapordaki ana tablo).
- `model_h1_covariates.csv`, `model_h1_event_study.csv`, `model_h1_stadium.csv`, `model_h1_heterogeneity.csv`.
- `model_h1_placebo_audit.csv`, `model_h1_away_audit.csv`: hangi sahte günün neden kullanılmadığı.
- `model_h1_manifest.json`: örneklem sayıları, Python/pandas/statsmodels sürümleri ve **girdi dosyalarının SHA-256 parmak
  izleri**. İkiniz aynı sonucu alamazsanız önce buna bakın: parmak izleri farklıysa girdiler farklıdır.

---

## Neden karma (mixed) model değil?
- Rastgele etki modeli, gruplar (ör. stadyumlar) bir "havuzdan rastgele çekilmiş" gibi varsayar ve grup varyansını tahmin
  eder. Bizde sadece **5 stadyum** var. 5 gruptan varyans güvenilir tahmin edilemez.
- Sabit etki daha az varsayımla aynı soruyu cevaplıyor: "aynı maç, aynı hücre, aynı saat; maç günü farklı mı?"
- Hoca sorarsa kısa cevap: *"Stadyum sayısı az ve bizi stadyumlar arası genelleme değil, maç günü ile kontrol günü
  arasındaki fark ilgilendiriyor. Bu yüzden grup içi karşılaştırma yapan sabit etkili model seçtik."*

## Sonuçları nasıl okuyalım? (örnek cümle)
> "Hava, Ramazan/iftar, okul tatili ve tatil etkileri düzeltildikten sonra, maç günlerinde stadyumun 0-1. halka hücrelerinde
> ortalama hız aynı maçın kontrol günlerine göre maç sonrası iki saatte %9,2 (%95 GA: 7,8-10,7) daha düşüktü."

Dikkat: "maç trafiği %9 artırır" demeyin. Ölçtüğümüz şey **hız**, trafik hacmi değil.

## Hoca sorabilir
- **"Faz 1'deki medyan ile regresyon sonucu neden farklı?"** Regresyon bir ortalama tahmin ediyor. Büyük stadyumlardaki güçlü
  düşüşler ortalamayı medyandan daha negatif yapıyor. Raporda iki sayı yan yana. Yön ve sıralama aynı.
- **"Kontrol değişkenleri neden etkiyi değiştirmedi?"** Eşleştirme (aynı hafta günü, aynı saat, ±1-4 hafta) zaten benzer
  günleri seçiyor. Kontrol değişkenleri "kalan" farkı düzeltiyor ve o fark küçük.
- **"Okul tatili neden anlamsız?"** Kontrol günleri maça ±1-4 hafta yakın olduğu için çoğu aynı okul dönemine düşüyor. Değişkenin
  grup içinde değiştiği satır az.
- **"Kontrol günleri birden çok maçta kullanılıyor, bu sorun değil mi?"** Kısmen. Maça göre kümeleme bunu tam yakalamaz, bu
  yüzden aya göre kümelenmiş SE de raporlandı. Aralık genişliyor ama sonuç değişmiyor.

---

## Yardımcı scriptler

### `src/collect_calendar_faz2.py` → `data/interim/calendar_faz2.csv`
- Gün başına bir satır: `school_holiday`, `school_period`, `ramadan`, `iftar_local`.
- Tarihler kodun içinde sabit (`SCHOOL_BREAKS`, `RAMADAN`). Her aralığın kaynağı `SOURCES` sözlüğünde ve
  `docs/CALENDAR_SOURCES_FAZ2.md` dosyasında. Script internete bağlanmaz.
- **İftar saati** = İstanbul'da gün batımı (NOAA güneş formülü, `sunset_local`) + 7 dakika temkin. Diyanet vaktinden birkaç
  dakika sapabilir. Model saat kutusu (ör. 19:00-19:59) kullandığı için bu sapma sonucu değiştirmez.
- `check_against_calendar`: Ramazan'ın son günü, `calendar.csv`'deki Ramazan Bayramı arifesiyle aynı mı? Değilse script
  durur. İki ayrı kaynağın birbirini doğrulaması.

### `src/collect_events.py` → `data/interim/events.csv`
- 5 stadyumda Süper Lig **dışı** maçlar (Avrupa, kupa, milli maç, hazırlık, aynı stadı kullanan başka kulübün lig maçı)
  ve 5 İstanbul Maratonu.
- Kaynak İngilizce Wikipedia'daki `{{Football box}}` şablonları. **Neden Wikipedia?** TFF ve UEFA sayfaları otomatik
  okumaya kapalı. Wikipedia'nın API'si açık ve her maçın stadyum adı yazılı.
- Depoda bir **anlık görüntü** var: `data/external/events_wikipedia_2020_2025.csv` (159 satır). Script normalde bundan
  çalışır, böylece sonuç Wikipedia sonradan değişse de aynı kalır. `--refresh` Wikipedia'dan yeniden indirir ve
  anlık görüntüyle farkı yazar.
- Saat biliniyorsa etkinlik penceresi başlama −3 … +4 saat (maç penceresiyle aynı). Bilinmiyorsa bütün gün.
- Wikipedia tarihi TFF tarihinden ±1 gün farklı olan 4 lig maçı (ertelenen/iptal edilen) listeden elle değil, kuralla
  çıkarıldı: `round` alanı sayı olan ve aynı stadyumda ±1 gün içinde lig maçı olan satır alınmaz.

### `src/report_model_h1.py` → `reports/MODEL_H1_RAPORU.md` ve şekiller
- `model_h1.py` sonunda otomatik çalışır. Tek başına da çalışır (`python src/report_model_h1.py`): CSV'lerden raporu
  yeniden yazar, modeli yeniden kurmaz.
- Rapordaki **sayılar her çalıştırmada CSV'den** yazılır. **Yorum cümleleri** (ör. "Kadıköy ve Seyrantepe'de büyük") bu
  veriye bakılarak yazıldı. Veri değişirse cümleleri kontrol edin.

## Testler (`tests/test_model_h1.py`)
`python -m unittest discover -s tests -v` ile Faz 1'in 10 testiyle birlikte çalışır. Yeni 15 test:
- Bilinen bir etki (−0,10) ve yağmur etkisi (−0,02) ile yapay veri üretilir; `fit_fe` ikisini de geri buluyor mu?
- Grup ortalaması çıkarma = her gruba dummy koyma (aynı katsayı, 10 basamak).
- Tek grupta katsayı = maç günü − kontrol ortalaması (yukarıdaki elle hesap).
- Grup içinde değişmeyen değişken otomatik çıkıyor mu? Her maçın ağırlığı her pencerede 1 mi?
- 3'ten az kontrol değeri olan hücre-saat kullanılmıyor mu? KAS'taki etkinlik BJK'nın kontrol gününü de çıkarıyor mu?
- İftar ve iftar öncesi saat kutuları doğru mu? Gün batımı yaz ve kışta mantıklı mı? Ramazan 29-30 gün mü?
- Okul tatilleri Cumartesi başlayıp Pazar mı bitiyor, deprem uzatması 17.02.2023'te mi bitiyor?
- Wikipedia şablon ayrıştırıcısı ve etkinlik kategorileri doğru mu? (Bu test, son alanın kapanış `}}` işaretini de
  içine aldığı bir hatayı yakaladı; düzeltildi.)
