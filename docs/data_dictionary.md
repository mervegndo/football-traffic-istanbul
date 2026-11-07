# Data Dictionary

Her tablo için: kaynak, satır birimi (bir satır neyi temsil eder), satır sayısı, sütunlar (ad, tip, birim, açıklama, eksik değer oranı).
Şema taslakları PROJE_REHBERI.md bölüm 4'te. Veriler hazırlandıkça burası gerçek değerlerle doldurulacak.

## Emre'nin tabloları — 08.11.2026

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
