# Proje Rehberi: Futbol Maçlarının İstanbul'daki Yerel Trafiğe Etkisi

> **Bu dosya ne işe yarar?** Bu dosya iki takım üyesinin (ve kullandıkları yapay zekâ asistanlarının)
> **ortak sözleşmesidir**. Bir kişi Claude, diğeri ChatGPT ile çalışıyor. İki AI'nin birbirinden habersiz,
> farklı sütun adlarıyla ya da farklı saat dilimleriyle kod yazması projeyi en çok bozabilecek şey.
> Bu yüzden **dosya adları, sütun adları, saat dilimi ve tanımlar burada sabitlenir**. Bir şeyi
> değiştirmek gerekirse önce takım arkadaşına sorulur, sonra bu dosya güncellenir.
>
> **ChatGPT kullanımı:** Bu dosyayı ChatGPT'ye ekleyin ve en alttaki "Başlangıç promptu" bölümünü ilk mesaj
> olarak yapıştırın.

Durum: **TASLAK (07.11.2026)**. "DOĞRULANACAK" yazan yerler henüz kontrol edilmedi.

---

## 1. Proje özeti ve teslimler

| Aşama | Tarih | İçerik |
|---|---|---|
| Faz 1 | **Pzt 09.11.2026 23:59** | Veri toplama, birleştirme, temizleme, feature engineering, istatistiksel analiz, kısa rapor, veri kullanım talimatları, kalite kontrolleri |
| Faz 2 | 30.11.2026 23:59 | ML modelleri, karşılaştırma, metrikler, IEEE formatında final rapor (Overleaf), sınıf sunumu |

Geç teslim: 24 saate kadar −%20, 48 saate kadar −%50, sonrası 0.
AI kullanımı serbest ama **raporda belirtilmeli** ve **her detayı biz açıklayabilmeliyiz**.
Hedef: ilk 3'e girip makale yayınlamak.

## 2. Araştırma sorusu ve hipotezler (taslak)

**Ana soru:** Büyük futbol maçları, stadyum çevresindeki geohash hücrelerinde maç öncesi, maç sırası ve maç
sonrası saatlerde ortalama trafik hızını anlamlı biçimde düşürüyor mu? Etki derbi, başlama saati, hafta günü,
organizasyon, hava durumu ve **seyirci varlığına** göre değişiyor mu?

| # | Hipotez | Nasıl test edilir |
|---|---|---|
| H1 | Maç pencerelerinde (özellikle maç öncesi −3…−1 saat ve maç sonrası +2…+3 saat) stadyum hücrelerinde ortalama hız, eşleştirilmiş kontrol günlerinden anlamlı biçimde düşüktür. | Eşleştirilmiş fark → Wilcoxon signed-rank + etki büyüklüğü |
| H2 | Derbilerde etki, derbi olmayan maçlardan büyüktür. | Grup karşılaştırması (Mann-Whitney) / regresyonda etkileşim terimi |
| H3 | Hafta içi akşam maçlarında etki, hafta sonu maçlarından büyüktür (iş çıkışı trafiğiyle çakışma). | Aynı |
| H4 | Etki stadyumdan uzaklaştıkça azalır: halka 0 > halka 1 > halka 2. | Halkaya göre etki karşılaştırması / trend testi |
| H5 | **Seyircisiz** (COVID dönemi) maçlarda anlamlı etki yoktur; seyircili maçlarda vardır. Yani etki taraftar kaynaklıdır. | Seyircili ve seyircisiz maçlarda etki farkı (doğal deney) |

H5 projenin "makalelik" kısmı. Bunun olabilmesi için İBB verisinin 2020-21 sezonunu kapsaması gerekiyor (DOĞRULANACAK).

## 3. Kapsam

### Stadyumlar
Koordinatlar yaklaşıktır. Google Maps'te doğrulayın ve stadyum alanı iki hücreye taşıyorsa ikisini de "halka 0" sayın.

| stadium_id | Stadyum | Ev sahibi | Semt | lat | lon | geohash6 |
|---|---|---|---|---|---|---|
| `FB` | Ülker Stadyumu (Şükrü Saracoğlu) | Fenerbahçe | Kadıköy | 40.9876 | 29.0369 | `sxk9hv` |
| `BJK` | Tüpraş Stadyumu | Beşiktaş | Dolmabahçe | 41.0394 | 28.9946 | `sxk97y` |
| `GS` | RAMS Park | Galatasaray | Seyrantepe | 41.1035 | 28.9907 | `sxk9gd` |
| `IBFK` (opsiyonel) | Başakşehir Fatih Terim | Başakşehir | Başakşehir | 41.0947 | 28.7936 | `sxk3z1` |

Başakşehir, "taraftarı az olan takım" olarak karşılaştırma grubu olabilir.

### Zaman
- Sezonlar: İBB verisinin kapsadığı tüm Süper Lig sezonları (tahmini 2020-21'den itibaren, DOĞRULANACAK).
- Organizasyonlar: Süper Lig, Türkiye Kupası, Avrupa kupaları (UCL/UEL/UECL), Süper Kupa (İstanbul'da oynandıysa).
- Seyircisiz dönem: Mart 2020'den 2021 yaz sonuna kadar Türkiye'de maçlar seyircisiz oynandı. Tam tarihleri kaynakla doğrulayın.

### Tanımlar
- **Derbi:** İki takım da {GS, FB, BJK} içindeyse `is_derby = 1`. (Trabzonspor maçları ayrıca `is_big_match` olarak işaretlenebilir.)
- **Halka (ring):** Stadyum hücresi = 0, etrafındaki 8 hücre = 1, sonraki 16 hücre = 2. `src/geo_utils.py → ring_cells()`.
- **Göreli saat (`rel_hour`):** Satırın saati − maçın başlama saati (saat cinsinden, tam sayı). Örn. 20:00 maçı için 18:00 → −2.
- **Maç pencereleri:** `pre` = rel_hour −3…−1, `during` = 0…+1, `post` = +2…+3. Maç devre arasıyla ~1 saat 50 dk sürer, bu yüzden 20:00 maçı ~21:50'de biter.

## 4. Ortak veri şemaları (SÖZLEŞME)

**Genel kurallar**
- Tüm zamanlar **Europe/Istanbul yerel saati**, sütun adı `datetime_local`, format `YYYY-MM-DD HH:00:00`.
  (Türkiye 2016'dan beri yaz saati uygulamıyor, UTC+3 sabit. Bu işimizi kolaylaştırır.)
- Sütun adları: küçük harf, `snake_case`, İngilizce.
- Takım kodları: `GS`, `FB`, `BJK`, `TS`, `IBFK`, … Diğer takımlar için tam adı kullanın (örn. `Konyaspor`).
- Ara/işlenmiş tablolar **parquet**, küçük referans tablolar CSV.
- Hız birimi km/s.

### 4.1 İBB trafik (ham) – DOĞRULANACAK
Beklenen ham sütunlar: `DATE_TIME, LONGITUDE, LATITUDE, GEOHASH, MINIMUM_SPEED, MAXIMUM_SPEED, AVERAGE_SPEED, NUMBER_OF_VEHICLES`.
İlk iş: bir aylık dosyayı açıp gerçek sütunları ve `DATE_TIME`'ın UTC mi yerel mi olduğunu kontrol edin.
Kontrol yöntemi: sabah zirvesi yerel saatle 08-09, akşam zirvesi 18-19 civarında olmalı.

### 4.2 `data/interim/traffic_stadium_cells.parquet` (Merve üretir)
| sütun | tip | açıklama |
|---|---|---|
| `datetime_local` | datetime | saat başı |
| `geohash` | str | 6 karakter |
| `stadium_id` | str | hücrenin bağlı olduğu stadyum |
| `ring` | int | 0, 1, 2 |
| `min_speed`, `max_speed`, `avg_speed` | float | km/s |
| `n_vehicles` | int | farklı araç sayısı (**göreli yoğunluk**, gerçek hacim değil) |

### 4.3 `data/interim/matches.csv` (Takım arkadaşı üretir)
| sütun | tip | açıklama |
|---|---|---|
| `match_id` | str | `{tarih}_{stadium_id}`, örn. `2023-10-21_FB` |
| `season` | str | `2023-24` |
| `date` | date | `YYYY-MM-DD` |
| `kickoff_local` | datetime | İstanbul saatiyle başlama, `YYYY-MM-DD HH:MM:00` |
| `stadium_id` | str | `FB` / `BJK` / `GS` / `IBFK` |
| `home_team`, `away_team` | str | takım kodu/adı |
| `competition` | str | `super_lig`, `turkiye_kupasi`, `ucl`, `uel`, `uecl`, `super_kupa`, `friendly` |
| `is_derby` | 0/1 | tanım yukarıda |
| `fans_allowed` | 0/1 | seyircisiz = 0 |
| `attendance` | int/boş | varsa seyirci sayısı |
| `home_goals`, `away_goals` | int | (sonuç, analizde açıklayıcı olarak kullanılabilir ama tahmin modelinde **kullanılmaz**, çünkü maçtan önce bilinmez) |
| `source` | str | verinin alındığı yer / URL |

Kaynak önerisi: FBref'te her takımın sezonluk "Scores & Fixtures (All Competitions)" sayfası, tarih, saat,
organizasyon, ev/deplasman ve **seyirci sayısını** tek tabloda veriyor. 3 takım × ~5 sezon = ~15 sayfa.
Tablo "Share & Export → Get table as CSV" ile alınabilir. Saatin hangi zaman diliminde olduğunu kontrol edin
ve rastgele 10 maçı TFF sitesiyle karşılaştırın (raporda "cross-validation of sources" olarak yazılır).
football-data.co.uk saatleri **İngiltere saati** veriyor, kullanılırsa dönüştürülmeli.

### 4.4 `data/interim/weather_hourly.csv` (Takım arkadaşı üretir)
Open-Meteo Historical API, her stadyum koordinatı için ayrı çekilir:
```
https://archive-api.open-meteo.com/v1/archive?latitude=40.9876&longitude=29.0369
  &start_date=2020-01-01&end_date=2025-12-31
  &hourly=temperature_2m,precipitation,rain,snowfall,wind_speed_10m,weather_code
  &timezone=Europe/Istanbul
```
Sütunlar: `datetime_local, stadium_id, temperature_2m, precipitation, rain, snowfall, wind_speed_10m, weather_code`.

### 4.5 `data/interim/calendar.csv` (Takım arkadaşı üretir)
Her gün için bir satır: `date, is_public_holiday, holiday_name, is_school_holiday, is_ramadan`.
Resmi tatiller için `holidays.Turkey()` Python paketi kullanılabilir. Okul tatilleri MEB takviminden elle girilir.
Arife günleri (yarım gün) ve köprü günleri de işaretlenmeli.

### 4.6 `data/processed/analysis_dataset.parquet` (birlikte)
Yukarıdakilerin birleşimi: her satır = bir hücre × bir saat. Takvim/hava/maç özellikleri eklenmiş hâliyle hem
istatistiğin hem Faz 2 modelinin girdisi olur.

## 5. Analiz tasarımı

### Neden kontrol günü gerekiyor?
Maç günü trafik yoğunsa bu maçtan mı, yoksa o saatin zaten yoğun olmasından mı? Bunu ayırmak için her maçı,
**maç olmayan ama mümkün olduğunca benzer** günlerle karşılaştırırız.

### Kontrol günü seçimi (ilk versiyon)
Her maç için:
1. Aynı hafta günü, maçtan önceki ve sonraki **±4 hafta** içindeki günler aday olur.
2. O gün o stadyumda (ve tercihen diğer büyük stadyumlarda) maç olmamalı.
3. Resmi tatil, arife veya okul tatili değişimi olmamalı.
4. (Gelişmiş) Yağış durumu benzer olmalı: maç günü yağışlıysa kontrol de yağışlı.
5. Aynı saatlerin (rel_hour −4…+4) hücre bazında ortalaması **baseline** olur.

**Etki** = maç günü hız − baseline hız. Ayrıca yüzde değişim de hesaplanır.

### İstatistiksel testler
- **Betimsel:** maç günü ve kontrol günü saatlik hız eğrileri, stadyum ve halka bazında; ısı haritası (saat × hafta günü); harita (folium).
- **Eşleştirilmiş test:** Her maç için tek bir fark değeri hesaplanır (örn. halka 0, `post` penceresi). Farklar normal dağılmayabileceği için **Wilcoxon signed-rank** (ana test) ve paired t-test (destekleyici) kullanılır. Etki büyüklüğü raporlanır (rank-biserial r veya Cohen's d).
- **Alt gruplar:** derbi/derbi değil, hafta içi/hafta sonu, başlama saati (≤19:00 / ≥20:00), yağışlı/kuru, seyircili/seyircisiz. **Mann-Whitney U** ile karşılaştırılır.
- **Regresyon (güçlü kısım):** `avg_speed ~ match_window × ring + saat + hafta günü + ay + hava + tatil` (statsmodels OLS, standart hatalar maç bazında kümelenir). Bu bir difference-in-differences benzeri yaklaşımdır ve tüm faktörleri aynı anda kontrol eder.
- **Çoklu test düzeltmesi:** Çok sayıda alt grup test edildiği için Benjamini-Hochberg (FDR) uygulanır.

### Faz 2 için hedef değişken (şimdiden düşünülmeli)
- Regresyon: `avg_speed` (hücre × saat).
- Sınıflandırma: `is_congested` = hız, o hücrenin o saat/hafta günü için normal dağılımının alt %20'sinde.
- Tahmin modelinde **maçtan sonra öğrenilen bilgi** (skor, gerçek seyirci) kullanılmaz. Buna data leakage denir.

## 6. Kalite kontrolleri (Faz 1'de raporlanacak)
- Ay başına satır sayısı, hücre başına eksik saat oranı.
- Tekrarlanan `(datetime_local, geohash)` satırı olmamalı.
- Hız aralığı (0 < hız < 200), negatif araç sayısı yok.
- Zaman dilimi kontrolü (sabah/akşam zirvesi doğru saatlerde mi?).
- Takım başına sezonluk iç saha maç sayısı makul mü? (Lig maçları için 17-20 arası.)
- Hava verisinde boşluk yok, değerler fiziksel olarak mantıklı.
- Kaynaklar arası çapraz kontrol (FBref ile TFF, rastgele 10 maç).

## 7. Çalışma ortamı

- **Kod:** GitHub'da **private** repo, iki kişi collaborator. Arayüz için GitHub Desktop veya VS Code'un Git paneli yeterli.
- **Veri:** GitHub'a **konmaz** (çok büyük, `.gitignore` engelliyor). Ortak bir Google Drive klasöründe `raw/`, `interim/`, `processed/` alt klasörleri tutulur. Herkes kendi bilgisayarındaki `data/` klasörüne indirir.
- **Python:** 3.11 veya 3.12, proje klasöründe `.venv` sanal ortamı, `pip install -r requirements.txt`.
- **Editör:** VS Code + Python + Jupyter eklentileri. Bilgisayar zorlanırsa Google Colab yedek seçenektir.
- **Büyük İBB dosyaları:** `duckdb` ile doğrudan CSV üzerinden SQL sorgusu yapılır (`WHERE geohash IN (...)`). Böylece tüm dosya belleğe yüklenmez.

### Repo yapısı
```
football-traffic-istanbul/
├── README.md               # projeyi nasıl çalıştıracağını anlatır
├── PROJE_REHBERI.md        # bu dosya
├── requirements.txt
├── data/                   # (git'e girmez) raw / interim / processed
├── notebooks/
│   ├── 01_ibb_coverage.ipynb        (Merve)
│   ├── 02_ibb_filter_stadiums.ipynb (Merve)
│   ├── 03_matches.ipynb             (Arkadaş)
│   ├── 04_weather_calendar.ipynb    (Arkadaş)
│   ├── 05_merge_features.ipynb      (Merve)
│   ├── 06_control_matching.ipynb    (Arkadaş)
│   ├── 07_descriptive.ipynb         (Arkadaş)
│   └── 08_inferential.ipynb         (birlikte)
├── src/
│   └── geo_utils.py        # geohash encode/decode/halka fonksiyonları
├── reports/figures/        # rapora girecek grafikler (png)
└── docs/
    ├── data_dictionary.md  # her sütunun açıklaması (teslimde zorunlu sayılır)
    └── AI_USAGE.md         # AI kullanım kaydı
```

### Git kuralları (basit tutalım)
1. Çalışmaya başlamadan önce **Pull**, bitirince **Commit + Push**.
2. **Herkes kendi notebook'unu düzenler.** Aynı `.ipynb` dosyasını iki kişi aynı anda değiştirirse birleştirmek çok zordur.
3. Ortak fonksiyonlar `src/` içine yazılır ve değişiklik takım arkadaşına haber verilir.
4. Commit mesajı ne yapıldığını söylesin: "İBB 2023 dosyaları filtrelendi" gibi.

## 8. İş bölümü (Faz 1)

| Gün | Merve | Takım arkadaşı |
|---|---|---|
| Cmt 07.11 | İBB kapsamını doğrula (hangi aylar var, sütunlar, zaman dilimi). Stadyum hücreleri ve halkalar. Filtreleme script'i. | Maç verisi (`matches.csv`): FBref + TFF kontrolü, derbi/seyirci alanları. |
| Paz 08.11 | Tüm ayları filtrele, `traffic_stadium_cells.parquet`. Birleştirme ve feature engineering. Kalite kontrolleri. | Hava (`weather_hourly.csv`) ve takvim (`calendar.csv`). Kontrol günü eşleştirme. Betimsel grafikler. |
| Pzt 09.11 | İstatistiksel testler + rapor (Data, Methodology bölümleri). | İstatistiksel testler + rapor (Results, grafikler). Data dictionary. |
| Pzt 20:00 | **Birlikte son kontrol ve teslim** (23:59'u beklemeyin). | |

## 9. AI kullanım kuralları
- Her önemli AI yardımı `docs/AI_USAGE.md` dosyasına yazılır: tarih, araç (Claude/ChatGPT), ne istendi, ne kullanıldı, **nasıl doğrulandı**.
- AI'nin yazdığı her kodu çalıştırıp çıktısına bakın. Sonuç mantıksızsa (hız 500 km/s gibi) sorgulayın.
- Her yöntem için "neden bunu seçtik, alternatifi neydi" cevabını bilin. Sunumda bu sorulacak.

## 10. Faz 1 teslim kontrol listesi
- [ ] Temiz, birleştirilmiş veri seti (`analysis_dataset.parquet`) ve paylaşım linki
- [ ] README: veri nasıl üretilir / kullanılır (adım adım)
- [ ] Data dictionary
- [ ] Kalite kontrol çıktıları (tablo/grafik)
- [ ] Betimsel analiz grafikleri
- [ ] Çıkarımsal testler ve yorumları (H1–H5)
- [ ] Kısa rapor (Overleaf IEEE şablonunda başlamak önerilir, final rapora dönüşür)
- [ ] AI kullanım beyanı

---

## Başlangıç promptu (ChatGPT'ye ilk mesaj olarak yapıştırın)

```
Bir veri bilimi ders projesinde bana yardım edeceksin. Ekte PROJE_REHBERI.md dosyası var.
Bu dosya iki kişilik ekibimizin ortak sözleşmesi. Takım arkadaşım aynı projede farklı bir AI asistanıyla
çalışıyor, bu yüzden:

1. Dosyadaki dosya adlarına, sütun adlarına, tiplere, saat dilimine (Europe/Istanbul) ve tanımlara
   (derbi, halka, rel_hour, maç pencereleri) harfiyen uy.
2. Şemayı değiştirmen veya yeni bir sütun eklemen gerekirse önce bana sor ve nedenini açıkla.
3. Ben veri bilimine yeniyim. Her adımı ve kodu açıkla: ne yapıyor, neden bu yöntemi seçtik,
   alternatifi ne, sonucu nasıl yorumlarım. Sunumda her detayı açıklayabilmem gerekiyor.
4. Kodları küçük, çalıştırılabilir parçalar hâlinde ver ve her parçadan sonra çıktıyı neye bakarak
   kontrol edeceğimi söyle.
5. Emin olmadığın bilgileri (örn. bir sitenin saat dilimi, bir maçın tarihi) uydurma; nasıl
   doğrulayacağımı söyle.

Benim görevlerim "8. İş bölümü" tablosundaki "Takım arkadaşı" sütunu. İlk iş: matches.csv'yi
oluşturmak. Nereden başlayalım?
```
