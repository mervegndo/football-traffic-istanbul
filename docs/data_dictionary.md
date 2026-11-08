# Data Dictionary

Her tablo için: kaynak, satır birimi (bir satır neyi temsil eder), satır sayısı, sütunlar (ad, tip, birim, açıklama, eksik değer oranı).
Kurallar ve tanımlar: `PROJE_REHBERI.md` bölüm 4. Tüm zamanlar **Europe/Istanbul yerel saati** (UTC+3).

> Bölüm sahipleri: **Merve** İBB tabloları ve birleşik tablolar (1–6), **Emre** maç, hava, takvim, kontrol günleri (7–11).
> Herkes sadece kendi bölümünü düzenler. Böylece Git'te çakışma olmaz.

---

## 1. `data/interim/traffic_cells.parquet` (Merve, `collect_ibb.py combine`)
- **Kaynak:** İBB Açık Veri Portalı, "Saatlik Trafik Yoğunluk Veri Seti", CKAN API ile 61 aylık CSV (01.2020–01.2025), 99,6 milyon ham satır.
- **Satır birimi:** bir stadyum halkasındaki bir geohash hücresi × bir saat. Ortak hücreler (BJK–KAS) her stadyum için ayrı satırdır.
- **Satır sayısı:** 4.335.900 · 113 farklı hücre · eksik değer yok (veri olmayan saatler satır olarak hiç yok).

| sütun | tip | birim | açıklama |
|---|---|---|---|
| `datetime_local` | datetime | saat | saatlik kutunun başlangıcı (İBB `DATE_TIME`) |
| `geohash` | str | – | 6 karakterlik geohash (~0,9 × 0,6 km) |
| `stadium_id` | str | – | FB, BJK, GS, IBFK, KAS |
| `ring` | int | – | 0 = stadyum hücresi, 1 = 8 komşu, 2 = sonraki 16 hücre |
| `min_speed` | int | km/s | o saatteki en düşük hız (medyan 6) |
| `max_speed` | int | km/s | o saatteki en yüksek hız (medyan 72; 250'ye kadar değerler var, sonuç değişkeni olarak kullanılmaz) |
| `avg_speed` | int | km/s | **ana sonuç değişkeni**, ortalama hız (medyan 32, aralık 1–171) |
| `n_vehicles` | int | araç | ölçülen araç sayısı. **Sadece göreli yoğunluk göstergesi**, gerçek trafik hacmi değil |

## 2. `data/interim/citywide_hourly.parquet` (Merve)
- **Satır birimi:** saat (tüm İstanbul) · 42.679 satır.
- `datetime_local`, `n_cells` (o saatte veri veren hücre sayısı, normalde ~2.450), `avg_speed_city` (hücrelerin ortalama hızı, km/s), `vehicles_city` (toplam araç).
- Kullanım: eksik saat tespiti, saat dilimi kontrolü, olası şehir geneli kontrol değişkeni. Haziran 2021'in son 10 gününde `n_cells` geçici olarak ~5.000.

## 3. `data/interim/ibb_coverage.csv` (Merve)
- **Satır birimi:** ay · 61 satır. Ayrıntı ve tablo: `docs/IBB_KAPSAM_OZETI.md`.
- Başlıca sütunlar: `ym`, `rows`, `cells_total`, `hours_expected`, `hours_present`, `hours_missing`, `missing_full_days`, `missing_partial_days`,
  `duplicate_rows_in_stadium_cells`, `speed_out_of_range_rows`, her stadyum için `<SID>__own_cell_present`, `<SID>__ring<k>_cells`, `<SID>__ring<k>_median_hours`.

## 4. `data/interim/cell_panel.csv` (Merve, `build_dataset.py panel`)
- **Satır birimi:** stadyum × hücre · 121 satır, 101'i panelde.

| sütun | açıklama |
|---|---|
| `stadium_id`, `geohash`, `ring` | hücre ve halkası |
| `hours_present` | tüm dönemde verisi olan saat sayısı |
| `share_hours` | `hours_present / 44.592` (01.01.2020–31.01.2025'teki tüm saatler) |
| `median_speed`, `median_vehicles` | hücrenin tipik hızı ve araç sayısı |
| `in_panel` | `share_hours ≥ 0,80` ise True (sabit hücre paneli) |
| `shared_with` | hücre başka bir stadyumun panelinde de varsa o stadyum (BJK↔KAS) |

## 5. `data/interim/stadium_hourly.parquet` (Merve, `build_dataset.py panel`)
- **Satır birimi:** stadyum × **her** saat (verisi olmayan saatler dahil) · 222.960 satır (5 × 44.592).

| sütun | açıklama | eksik |
|---|---|---|
| `n_panel_cells` | stadyumun panel hücre sayısı (FB 23, BJK 20, GS 22, IBFK 15, KAS 21) | – |
| `n_cells_present` | o saatte verisi olan panel hücresi sayısı (0 = veri yok) | – |
| `coverage` | `n_cells_present / n_panel_cells` | – |
| `speed_r0`, `speed_r1`, `speed_r2` | halka bazında hücrelerin basit ortalama hızı (km/s) | r0 %23,6 (BJK'nın halka 0'ı yok), diğerleri %4,4 |
| `speed_r01` | halka 0+1 ortalama hız, **H1'in ana ölçüsü** | %4,4 |
| `vehicles_r01` | halka 0+1 toplam araç (göreli) | %4,4 |

## 6. `data/processed/` tabloları (Merve, `build_dataset.py merge` / `events`)

**`analysis_dataset.parquet`** (`merge`): panel hücresi × saat, analiz dönemi 01.08.2020–31.01.2025 · **3.782.524 satır**, 95 hücre (101 panel satırı, 6 ortak hücre). Hava ve takvim eksiği yok.
`traffic_cells` sütunlarına ek olarak: `date`, `hour`, `dow` (0 = Pazartesi), `is_weekend`, `year_month`, `any_match_day` (o gün 5 stadyumdan birinde maç), `match_id`, `rel_hour` (−6…+6, sadece o stadyumun maçı etrafında; 425 maçın 419'unda trafik verisi var),
`window` (pre/during/post/outside), `season`, `home_team`, `away_team`, `is_derby`, `fans_allowed`, `overlap_same_day`, hava sütunları (stadyum × saat), takvim sütunları (gün).

**`match_windows.parquet`** (`events`): (maç veya kontrol günü) × `rel_hour` −6…+6, stadyum düzeyinde · 23.556 satır (425 maç günü + 1.387 kontrol günü).
`match_id`, `stadium_id`, `kickoff_local`, `date`, `kind` (match/control), `week_offset`, `rel_hour`, `datetime_local`, `window`, `stadium_hourly` sütunları, hava sütunları,
`window_coverage` (rel −3…+3 kapsamı), `valid` (kapsam ≥ %80), `any_match_day`, `is_public_holiday`, `is_arife`, `curfew_hours`.
Kontrol gününde maçın başlama **saati** kullanılır, yani aynı saatler karşılaştırılır. Bağımsız kontrol: 407/425 maç gününün kapsamı geçerli, 295 maç ≥3 geçerli kontrol gününe sahip (Emre'nin `control_days_audit.csv`'siyle aynı). Kontrol günlerinin hiçbiri maç günü ya da tatil/arife değil.

**`match_windows_cells.parquet`** (`events`): gün × panel hücresi × `rel_hour`, sadece verisi olan satırlar · 468.182 satır. Baseline hesabının ham girdisi.

**`match_effects.csv`** (`events`): **maç × pencere × halka grubu**, H1 ve H2–H6 testlerinin girdisi · 295 maç (H1 ana örneklem `eligible_h1 = 1`: 283 maç).
Hesap: (1) her hücre ve `rel_hour` için baseline = kontrol günlerindeki `avg_speed`'in **medyanı** (en az 3 kontrol değeri); (2) fark = maç günü − baseline;
(3) pencere içindeki eşleşmiş hücre-saatler üzerinden ortalama. Maç günü değeri ya da baseline'ı olmayan hücre-saat iki taraftan da dışarıda kalır.

| sütun | açıklama |
|---|---|
| `window` | pre (−3…−1), during (0…+1), post (+2…+3) |
| `ring_group` | `r01` (halka 0+1, **H1**), `r0`, `r1`, `r2` (H4) |
| `match_speed`, `baseline` | eşleşmiş hücre-saatlerin ortalama hızı, km/s |
| `diff_kmh`, `diff_pct` | `match_speed − baseline` ve `(match_speed / baseline − 1) × 100` |
| `n_cell_hours`, `n_cells` | farka giren hücre-saat ve hücre sayısı |
| `n_control_days` | maçın kontrol günü sayısı (3–8) |
| `is_derby`, `is_weekend`, `dow`, `fans_allowed`, `overlap_same_day`, `eligible_h1` | grup karşılaştırmaları için |

**`match_effects_hourly.csv`** (`events`): aynı hesap, maç × `rel_hour` (−6…+6) × halka grubu. Saatlik eğriler için.

---

## 7–11. Emre'nin tabloları (08.11.2026)

Tüm saatler `Europe/Istanbul` (UTC+3) yerel saatidir. CSV'lerde saat dilimi eki yazılmaz; bu, UTC oldukları anlamına gelmez. Hız birimi km/sa (km/h).

### matches.csv

Kaynak: TFF resmi sezon fikstürleri; script: `src/collect_fixtures.py`. Satır birimi bir Süper Lig maçı. 2020-21 sezonundan 31.01.2025'e kadar 1.684 benzersiz maç; hedef beş stadyumda 425 iç saha maçı. Diğer ev sahiplerinin `stadium_id` alanı boştur (1.259 satır); bu beklenen bir durumdur.

| Sütun | Tip / birim | Anlam |
|---|---|---|
| match_id | metin kimlik | TFF `macId`; benzersiz |
| season | metin | Örneğin `2020-21` |
| week | tam sayı | TFF lig haftası |
| kickoff_local | yerel tarih-saat | Gerçek dakika korunur; analizde saate aşağı yuvarlanır |
| home_team, away_team | metin | TFF'deki takım adları |
| stadium_id | metin veya boş | Ev sahibi kulübe göre FB/BJK/GS/IBFK/KAS; maçın gerçek sahası ayrıca teyit edilmiş bir koordinat alanı değildir |
| is_derby | 0/1 | İki takım da üç büyüklerden ise 1 |
| fans_allowed | 0/1 | 2020-21=0, sonraki sezonlar=1; kapasite veya gerçekleşen katılım sayısı değildir |
| home_goals, away_goals | tam sayı | Maç sonucu; tahmin girdisi yapılmaz |
| overlap_same_day | 0/1 | BJK ve KAS aynı tarihte iç saha oynarsa yalnızca bu iki maç 1; toplam 8 tarih, 16 maç |

Bu çıktıda skorlar ve zorunlu kimlik/saat alanları eksiksizdir. 2021-22'de seyirciye izin verilmesi [TFF duyurusuyla](https://www.tff.org/default.aspx?ftxtID=35556&pageID=204) kontrol edildi. Sezon bazında izin bayrağı, maça özel disiplin cezalarını temsil etmez.

### weather_hourly.csv

Kaynak: [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api); script: `src/collect_weather.py`. Beş stadyum × 39.480 saat = 197.400 satır. Dönem: 01.08.2020 00:00–31.01.2025 23:00. `(stadium_id, datetime_local)` benzersizdir; çıktıda boş değer yoktur.

İstek: `https://archive-api.open-meteo.com/v1/archive`, `start_date=2020-08-01`, `end_date=2025-01-31`, `timezone=Europe/Istanbul`. Enlem/boylamlar rehberdeki beş koordinattır. `models` parametresi gönderilmez (API varsayılanı); sabit bir model sürümü seçildiği iddia edilmez. Veriler istasyon ölçümü diye sunulmaz; tarihsel model/yeniden analiz verisidir.

| Sütun | Tip / birim | Anlam |
|---|---|---|
| datetime_local | yerel saat kutusu | `YYYY-MM-DD HH:00:00` |
| stadium_id | metin | FB/BJK/GS/IBFK/KAS |
| temperature_2m | ondalık, °C | 2 m sıcaklığı |
| precipitation | ondalık, mm | Toplam yağış |
| rain | ondalık, mm | Yağmur |
| snowfall | ondalık, cm | Kar yağışı |
| wind_speed_10m | ondalık, km/h | 10 m rüzgâr hızı |
| weather_code | tam sayı, WMO kodu | Hava durumu kategorisi |

Script yanıtın `timezone=Europe/Istanbul` ve `utc_offset_seconds=10800` olmasını zorunlu tutar. Ayrıca 01.01.2024 için bir API örneğinin saat dilimi, istek parametreleri ve birimleri `weather_request_metadata.json` içine kaydedildi. Bu örnek kontrolü, eski tam indirme yanıtlarının tamamının arşivlendiği anlamına gelmez.

### calendar.csv ve curfews.csv

Script: `src/collect_calendar.py`. Dönem 01.08.2020–31.01.2025; 1.645 günlük satır, 73 tatil tarihi, 8 dini bayram arifesi. Kaynaklar ve politika sınırları: [CALENDAR_SOURCES.md](CALENDAR_SOURCES.md).

| Tablo / sütun | Tip / birim | Anlam |
|---|---|---|
| calendar.date | ISO tarih | Günlük anahtar; benzersiz |
| is_public_holiday | 0/1 | Günün en az bir bölümü resmi tatil; yarım günler dahil |
| holiday_name | metin veya boş | Tatil yoksa boş; aynı güne gelen tatiller birlikte yazılır |
| is_arife | 0/1 | Ramazan/Kurban arifesi; 28 Ekim bu bayrağa girmez |
| curfew_hours | tam sayı, 0–24 saat | O gün genel COVID kısıtlaması altındaki saat sayısı |
| curfews.start_local, end_local | yerel tarih-saat | Başlangıç dahil, bitiş hariç kısıtlama aralığı |
| scope | metin | Faz 1'de yalnızca `genel`; yaşa bağlı kısıtlamalar eklenmedi |
| description | metin | Politika ve istisnanın açıklaması |
| source | resmi kaynak URL'si | Birleşen aralıklarda bağlantılar ` \| ` ile ayrılır |

`curfews.csv` 151 örtüşmeyen aralık içerir. Günlük kesişimler toplamı 2.778 saattir. Bu, hukuki genel kuralı temsil eder; muaf kişiler nedeniyle fiili hareketlilik sıfır varsayılmaz.

### control_days.csv ve denetim tabloları

Script: `src/control_days.py`. Ana dosya 1.387 satır; bir satır bir maçın bir kontrol tarihini temsil eder. 295 maç için 3–8 kontrol tarihi vardır. `match_id, control_date` çifti benzersizdir.

| Sütun | Tip | Anlam |
|---|---|---|
| match_id | metin kimlik | `matches.csv` bağlantısı |
| control_date | ISO tarih | Eşleştirilen kontrol günü |
| week_offset | tam sayı | Maç tarihine göre −4…−1 veya +1…+4 hafta |

Kapsam, Merve'nin `build_dataset.window_coverage` fonksiyonuyla hesaplanır: panel hücresi × −3…+3 saat penceresindeki mevcut veri / beklenen veri. En az %80 gerekir; doldurma yapılmaz. Gece yarısını geçen pencerenin dokunduğu bütün tarihlerde maç/tatil/arife kontrolü yapılır. Maç ve adayın yedi saatlik genel kısıtlama bayrakları da aynı olmalıdır.

`control_days_audit.csv` her hedef iç saha maçı için bir satır içerir (425): `match_id, stadium_id, kickoff_local, match_coverage, n_controls, overlap_same_day, retained, eligible_h1, exclusion_reason`. `n_controls`, minimum üç kontrol kuralı uygulanmadan önceki uygun aday sayısıdır. `retained`, eşleştirme koşullarının geçildiğini; `eligible_h1`, ayrıca ortak maç günü bayrağının 0 olduğunu belirtir. Sağlamlık analizleri için geçerli ortak maçlar ana bağlantı dosyasında tutulur.

`control_candidates.csv` 3.400 adayı ve ilk dışlama nedenini kaydeder: takvim dışı, herhangi bir hedef stadyumda maç günü, tatil/arife, düşük pencere kapsamı, farklı genel kısıtlama durumu. Maç düzeyindeki denetim, düşük maç kapsamı ve üçten az kontrol nedenlerinin ikisini birlikte tutabilir; bu sayılar doğrudan toplanmamalıdır.

`--weeks 2` seçeneği ±7/±14 gün sağlamlık eşleştirmesini `_2weeks` ekli dosyalara yazar. Ana dosyaları değiştirmez.

## 12. H1 ve placebo çıktıları (Emre, 08.11.2026)

Script: `src/analyze_h1.py`. Girdi: Merve'nin hücre düzeyinde en az üç kontrol medyanıyla ürettiği `match_effects.csv` ve `match_effects_hourly.csv`. H1 ana filtre: `ring_group == 'r01'` ve `eligible_h1 == 1`; pre/during/post için ayrı ayrı 283 maç. İstatistiksel birim maçtır.

| Dosya (`data/processed/`) | Satır birimi / içerik |
|---|---|
| `h1_tests.csv` | Ölçü × pencere (6): tek yönlü Wilcoxon, medyan ve %95 bootstrap aralıkları |
| `h1_sensitivity.csv` | Örneklem × ölçü × pencere: `paired_support80` ve `include_overlap` |
| `h1_by_stadium.csv` | Stadyum × pencere: betimsel maç sayısı, medyan km/sa ve yüzde fark |
| `h1_hourly_summary.csv` | `rel_hour` −6…+6: mevcut maç sayısı, hız ve baseline medyanları, eşleşmiş fark medyanı, noktasal aralık |
| `placebo_effects.csv` | Kaydırma × maç × pencere; yalnızca r01 |
| `placebo_audit.csv` | Kaydırma × başlangıçtaki H1 maçı (566): uygunluk ve dışlama nedeni |
| `placebo_control_days.csv` | Kaydırma × maç × yeniden seçilen kontrol tarihi |
| `placebo_tests.csv` | Kaydırma × ölçü × pencere (12): iki yönlü Wilcoxon ve aralıklar |
| `placebo_common_sample.csv` | Her kaydırmada aynı tamamlanmış maç kimliklerindeki gerçek ve sahte sonuçlar |
| `h1_analysis_manifest.json` | Tohum, bootstrap sayısı, yöntem seçenekleri, paket sürümleri, çalışma başındaki Git commit'i ve girdi/kod SHA-256 değerleri |
| `h1_input_validation.json` | İndirilen etki tablolarının satır sayıları, ana örneklem ve yerel `build_effects` ile yeniden üretim kontrolü |

Test tablolarında `scenario`, `metric`, `window`, `alternative`, `n_matches`, `n_match_dates`, işaret sayıları, `wilcoxon_statistic`, `p_raw`, `p_holm_metric`, `p_holm_all_metrics`, `median`, `ci_low`, `ci_high` bulunur. `n_zero_rank`, sıralamada 10 ondalığa yuvarlama sonrası sıfır sayısıdır. `date_cluster_ci_low/high`, yalnızca ana H1 tablosunda aynı takvim tarihindeki maçlar birlikte seçilerek hesaplanan duyarlılık aralığıdır; diğer tablolarda boş bırakılır.

Ana aile, `diff_kmh` için üç penceredir; Holm bunlara birlikte uygulanır. `diff_pct` ayrı destekleyici ailedir. `p_holm_all_metrics` her iki ölçü birlikte ele alınırsa çıkan daha geniş düzeltmeyi kaydeder. Placebo ana ailesi iki kaydırma × üç pencere = altı testtir. `placebo_common_sample.csv` düzeltmeleri her gerçek/sahte alt tablo içinde hesaplanır; bu dosya yeni birincil test ailesi değildir.

Bootstrap: 10.000 tekrar, sabit tohum 20261108; medyanın yüzdelik %95 aralığı, maç satırları birlikte yeniden seçilir. Aralıklar çoklu karşılaştırmaya göre düzeltilmemiştir. Kontrol medyanları sabit kabul edilir; kontrol verilerinin tekrar kullanımından doğan bağımlılık tamamen giderilmez.

`paired_support80`, her maç-pencerenin beklenen r01 hücre-saatlerinin en az %80'inin hem maç verisine hem en az üç kontrol değerine sahip olmasını ister; ana örneklemin tüm-panel kapsam kuralından farklı bir duyarlılıktır. Ana 849 satırın 12'si bunun altındadır. `include_overlap`, kontrol kurallarını geçen 12 ortak gün maçını geri ekler (295 maç).

Placebo: `kickoff_local` ve `date` birlikte ±24 saat kaydırılır; kontroller kaydırılmış tarihle aynı hafta gününden yeniden seçilir. Gerçek beş stadyumun maç tarihleri sabit dışlama listesi kalır (`select_controls(..., blackout_dates=...)`). Sahte pencerenin dokunduğu gerçek maç günü, tatil/arife veya takvim dışı tarih çıkarılır. Mevcut kapsam, genel kısıtlama eşleştirmesi ve en az üç kontrol kuralı yeniden uygulanır. Sonuç: −24 saat için 139, +24 saat için 148 maç.

Rapor: `reports/H1_ANALIZ_RAPORU.md`; grafikler: `reports/figures/h1_window_effects` ve `h1_hourly_curves` (PNG ve PDF). Saatlik üst panel iki ayrı hız medyanını, alt panel maç başına eşleşmiş fark medyanını gösterir; bu iki işlem aynı sonucu vermek zorunda değildir.
