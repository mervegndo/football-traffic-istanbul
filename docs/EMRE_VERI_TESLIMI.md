# Emre veri teslimi — 08.11.2026

## Hazır olanlar

Çalışma kopyası OneDrive dışında: `C:\Users\emre-\Documents\GitHub\football-traffic-istanbul`. Merve'nin `69074ff` güncellemesi alındı. Drive'daki `FoDS Project/interim` klasöründen beş dosya indirildi: `traffic_cells.parquet`, `ibb_coverage.csv`, `citywide_hourly.parquet`, `cell_panel.csv`, `stadium_hourly.parquet`.

- Fikstür: 1.684 lig maçı, hedef beş stadyumda 425 iç saha maçı. `overlap_same_day`, BJK ve KAS'ın 8 ortak tarihinde yalnızca 16 ilgili maçta 1'dir.
- Hava: 197.400 saatlik satır, 5 stadyum, eksik değer/yinelenen anahtar yok. İstek `timezone=Europe/Istanbul` kullanıyor; örnek gerçek API yanıtı da UTC+3 döndü.
- Takvim: 1.645 gün, 73 tatil tarihi ve 8 arife. Yarım gün resmi tatiller günlük bayrakta tatil kabul edildi.
- Genel COVID kısıtlamaları: resmi kaynakları bulunan 151 örtüşmeyen aralık. `calendar.curfew_hours` günlük kesişimden türetildi. Kaynak ve kapsam açıklaması `CALENDAR_SOURCES.md` içinde.
- Kontrol günleri: ana ±1–4 hafta kuralı uygulandı; `window_coverage` doğrudan Merve'nin `build_dataset.py` dosyasından kullanıldı.

## Gerçek veride eşleştirme sonucu

| Stadyum | İç saha maçı | Eşleştirme koşullarını geçen | Ortak günler çıkarılınca H1'e aday |
|---|---:|---:|---:|
| BJK | 84 | 61 | 55 |
| FB | 84 | 56 | 56 |
| GS | 87 | 58 | 58 |
| IBFK | 84 | 58 | 58 |
| KAS | 86 | 62 | 56 |
| **Toplam** | **425** | **295** | **283** |

295 maç için 1.387 kontrol günü bağlantısı var. Kontrol sayısı maç başına 3–8; 93 maçın 3, 62 maçın 4, 49 maçın 5, 44 maçın 6, 25 maçın 7 ve 22 maçın 8 kontrolü var.

130 maç eşleştirmeden çıktı: 112'sinde yalnızca üçten az kontrol, 14'ünde yalnızca düşük maç penceresi kapsamı, 4'ünde ikisi birden. Bu 130 maç çıkarıldıktan sonra kalan 12 ortak gün maçı H1 ana örnekleminden çıkarılıyor. Böylece 283 maç aday kalıyor; bu sayı henüz nihai H1 testindeki örneklem veya anlamlılık sonucu değildir.

±7/±14 gün sağlamlık eşleştirmesi de hazır: 118 maç, 396 kontrol bağlantısı; ortak günler çıkarılınca 116 H1 adayı. Bu çeşitte örneklem küçüldüğünden sonuçlar karşılaştırılırken ortak maç kümesi ayrıca kullanılmalı; örneklem değişimiyle kontrol kuralının etkisi birbirine karıştırılmamalı.

Kontrol günü kuralları: aynı hafta günü ±1–4 hafta; herhangi bir hedef stadyumda maç, tatil/arife, %80'den düşük pencere kapsamı veya farklı genel kısıtlama durumu varsa aday çıkarılıyor. Gece yarısını geçen pencerenin dokunduğu tarihler de inceleniyor. Kısıtlama karşılaştırması toplam saat sayısıyla değil, yedi göreli saat bayrağının birebir eşitliğiyle yapılıyor.

## Dosyalar ve kontrol

[Ortak Drive interim klasörü](https://drive.google.com/drive/folders/1qyuIctvKl5sHLZnIiyjcfJ8WODOLfmH5) aktarım konumudur. Emre çıktıları: `matches.csv`, `weather_hourly.csv`, `calendar.csv`, `curfews.csv`, `control_days.csv`. Denetim için `control_days_audit.csv`, `control_candidates.csv`, `emre_validation.json`, `weather_request_metadata.json` da üretildi. Veriler Git dışında; kod, testler ve açıklamalar repoda.

Altı otomatik kontrol geçti: TFF adı/ayrıştırma ve ortak gün bayrağı; hava saat dilimi; tatil ve kısıtlama sınırları; aday dışlama kuralları; minimum üç kontrol ve ortak günlerin sağlamlık için korunması; eksik maç penceresi ve gece yarısı. Gerçek İBB dosyasında 4.335.900 satırda stadyum–hücre–saat tekrarı, zorunlu alan eksiği veya geçersiz ortalama hız bulunmadı. `stadium_hourly` 222.960 satır ve benzersiz stadyum–saat anahtarı içeriyor.

```powershell
# Proje kökünde, Python 3.13 sanal ortamıyla:
.\.venv\Scripts\python.exe src/collect_fixtures.py
.\.venv\Scripts\python.exe src/collect_weather.py
.\.venv\Scripts\python.exe src/collect_calendar.py
.\.venv\Scripts\python.exe src/control_days.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v

# Kontrol günü kuralının ±7/±14 gün çeşidi:
.\.venv\Scripts\python.exe src/control_days.py --weeks 2
```

Fikstür komutu yerel TFF HTML önbelleğini kullanır; `--refresh` verilmedikçe yeniden indirmez. Hava komutu tekrar çalıştırılırsa API'ye tekrar istek yapar. Mevcut hava CSV'sinin tam tarih/saat kapsamı kontrol edildi.

## Merve'nin birleştirmesine geçiş

`control_days.csv` şeması değişmedi: `match_id, control_date, week_offset`. Geçerli ortak gün maçları sağlamlık analizi için bağlantı dosyasında bulunur; H1 ana analizinde `matches.overlap_same_day == 0` uygulanmalı. Tam nedenler ve `eligible_h1` bayrağı audit dosyasında.

`calendar.csv` yeni rehberdeki beş sütunu kullanır: `date, is_public_holiday, holiday_name, is_arife, curfew_hours`. H5'in saatlik dışlaması günlük toplamdan değil `curfews.csv` başlangıç/bitiş aralıklarından yapılmalı. Hava varsayılan model seçimi ve birimleri `data_dictionary.md` dosyasında.

Baseline rehbere göre hücre × göreli saat bazında kontrol günlerinin medyanıdır. Önce stadyum ortalaması alıp sonra günler arasında medyan almak her zaman aynı sonucu vermez. Hücre düzeyindeki eşleştirme ve kalan eksik hücrelerin nasıl ortalandığı `merge/events` aşamasında korunmalı.

Merve'nin `build_dataset.py merge/events` adımıyla analiz girdisi geldikten sonra H1 Wilcoxon, Holm düzeltmesi, bootstrap güven aralığı, placebo ve saatlik eğriler çalıştırılacak. Bu teslimde bu analizlerin etkisi veya p değeri hesaplanmadı.
