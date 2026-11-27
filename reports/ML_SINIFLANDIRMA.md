# Anormal yavaşlama sınıflandırması ve hata analizi

Bu dosya `python src/ml_classify.py` ile otomatik üretilir.

## 1. Kısa özet

- Hedef: bir stadyum-saatte hız, son 4 haftada aynı saatin medyanından %15'ten fazla düşükse 'anormal yavaşlama'. Test yıllarında anormal oranı tüm saatlerde %2,2, maç saatlerinde (-3..+3) %23,2. Sınıflar dengesiz olduğu için ana ölçü PR-AUC.
- Maç saatlerinde en iyi model **LightGBM + maç bilgisi**: PR-AUC 0,697 (maç bilgisi olmadan 0,433; rastgele tahminin değeri 0,232). F1 0,58, kesinlik 0,43, duyarlılık 0,90.
- Maç bilgisi üç yöntemde de maç saatlerindeki PR-AUC'yi artırıyor: Lojistik regresyon 0,380 → 0,658; Random Forest 0,441 → 0,626; LightGBM 0,433 → 0,697.
- Basit kural ('kendi stadyumunda maç varsa +2 ve +3 saat anormaldir'): maç saatlerinde F1 0,48, kesinlik 0,44, duyarlılık 0,54.
- Hata analizi: hız tahmin modeli en çok **Seyrantepe (GS)** maçlarında yanılıyor (maç penceresi MAE 4,59 km/s), en az **Kasımpaşa (KAS)** maçlarında (1,24 km/s). Ayrıntılar bölüm 5'te.

## 2. Kurulum

- Satırlar ve katlar `ml_predict.py` ile aynı; referansı (son 4 hafta medyanı) olmayan saatler çıkarıldı (187.578 stadyum-saat).
- Seçimler eğitimin zamanca son %10'unda yapıldı: lojistik regresyonda C ∈ {0,1; 1; 10} (PR-AUC'ye göre), LightGBM'de ağaç sayısı (erken durdurma), her modelde F1'i en yüksek yapan olasılık eşiği. Sonra model tüm eğitimle yeniden eğitildi. Test yılı hiçbir seçimde kullanılmadı.
- Sınıf ağırlığı kullanılmadı: olasılıkların kalibre kalması için. Dengesizlik eşik seçimiyle ele alındı.

## 3. Sonuç tabloları

### Tüm saatler (n = 84.474, anormal oranı %2,2)

| Model | PR-AUC | ROC-AUC | Brier | Kesinlik | Duyarlılık | F1 |
|---|---|---|---|---|---|---|
| Sabit oran | 0,022 | 0,500 | 0,0214 | – | 0,00 | – |
| Kural | 0,057 | 0,541 | 0,0223 | 0,44 | 0,08 | 0,14 |
| Lojistik regresyon, maç bilgisi yok | 0,093 | 0,761 | 0,0207 | 0,06 | 0,50 | 0,11 |
| Lojistik regresyon + maç bilgisi | 0,184 | 0,798 | 0,0195 | 0,13 | 0,41 | 0,19 |
| Random Forest, maç bilgisi yok | 0,139 | 0,835 | 0,0203 | 0,14 | 0,26 | 0,19 |
| Random Forest + maç bilgisi | 0,235 | 0,859 | 0,0192 | 0,26 | 0,34 | 0,29 |
| LightGBM, maç bilgisi yok | 0,130 | 0,834 | 0,0201 | 0,10 | 0,49 | 0,17 |
| LightGBM + maç bilgisi | 0,245 | 0,865 | 0,0186 | 0,23 | 0,36 | 0,28 |

### Maç penceresi (-3..+3) (n = 1.231, anormal oranı %23,2)

| Model | PR-AUC | ROC-AUC | Brier | Kesinlik | Duyarlılık | F1 |
|---|---|---|---|---|---|---|
| Sabit oran | 0,232 | 0,500 | 0,2184 | – | 0,00 | – |
| Kural | 0,343 | 0,664 | 0,2681 | 0,44 | 0,54 | 0,48 |
| Lojistik regresyon, maç bilgisi yok | 0,380 | 0,636 | 0,2051 | 0,30 | 0,53 | 0,38 |
| Lojistik regresyon + maç bilgisi | 0,658 | 0,842 | 0,1362 | 0,40 | 0,86 | 0,55 |
| Random Forest, maç bilgisi yok | 0,441 | 0,713 | 0,1874 | 0,42 | 0,35 | 0,38 |
| Random Forest + maç bilgisi | 0,626 | 0,858 | 0,1346 | 0,39 | 0,96 | 0,55 |
| LightGBM, maç bilgisi yok | 0,433 | 0,731 | 0,2011 | 0,39 | 0,55 | 0,45 |
| LightGBM + maç bilgisi | 0,697 | 0,864 | 0,1193 | 0,43 | 0,90 | 0,58 |

'Sabit oran' her saate aynı olasılığı verir: PR-AUC'si anormal oranına eşittir (taban çizgisi), ROC-AUC 0,5 ve hiçbir saati 'anormal' demediği için kesinlik/duyarlılık tanımsızdır.

![PR eğrileri](figures/ml_class_pr.png)

## 4. Karmaşıklık matrisi ve kalibrasyon

| Alt küme | Model | Doğru normal (TN) | Yanlış alarm (FP) | Kaçırılan (FN) | Yakalanan (TP) |
|---|---|---|---|---|---|
| Tüm saatler | Lojistik regresyon + maç bilgisi | 77.378 | 5.255 | 1.077 | 764 |
| Tüm saatler | Random Forest + maç bilgisi | 80.838 | 1.795 | 1.224 | 617 |
| Tüm saatler | LightGBM + maç bilgisi | 80.417 | 2.216 | 1.177 | 664 |
| Maç penceresi (-3..+3) | Lojistik regresyon + maç bilgisi | 580 | 365 | 39 | 247 |
| Maç penceresi (-3..+3) | Random Forest + maç bilgisi | 515 | 430 | 11 | 275 |
| Maç penceresi (-3..+3) | LightGBM + maç bilgisi | 596 | 349 | 28 | 258 |

![Karmaşıklık matrisi](figures/ml_class_confusion.png)

![Kalibrasyon](figures/ml_class_calibration.png)

- Kalibrasyon: model '%30 olasılık' dediğinde gerçekten saatlerin yaklaşık %30'u anormal mi? Çizgi köşegene ne kadar yakınsa olasılıklar o kadar güvenilir. Brier skoru bunun sayısal özeti (düşük = iyi).

## 5. Hata analizi: hız tahmini hangi maçlarda yanılıyor?

LightGBM + maç bilgisi (`ml_predict.py`), test maçlarının pencere (-3..+3) MAE'si. İşaretli hata = tahmin − gerçek; pozitif = model hızı yüksek tahmin etti, yani yavaşlamanın bir kısmını kaçırdı. p: gruplar arasında MAE farkı için Kruskal-Wallis testi (keşifsel).

| Grup | Düzey | Maç | Ortalama MAE | Medyan MAE | Ortalama işaretli hata | Yavaşlamayı eksik tahmin edilen maç | p |
|---|---|---|---|---|---|---|---|
| Stadyum | Başakşehir (IBFK) | 32 | 1,65 | 1,49 | -0,04 | %47 | <0,0001 |
| Stadyum | Beşiktaş (BJK) | 34 | 1,64 | 1,65 | 0,55 | %74 | <0,0001 |
| Stadyum | Kadıköy (FB) | 34 | 2,25 | 2,00 | 1,53 | %91 | <0,0001 |
| Stadyum | Kasımpaşa (KAS) | 36 | 1,24 | 1,14 | -0,32 | %39 | <0,0001 |
| Stadyum | Seyrantepe (GS) | 40 | 4,59 | 4,20 | 2,93 | %78 | <0,0001 |
| Derbi | Derbi | 13 | 3,39 | 2,53 | 1,97 | %62 | 0,0185 |
| Derbi | Derbi değil | 163 | 2,26 | 1,81 | 0,92 | %66 | 0,0185 |
| Başlama saati | 17:00-19:59 | 85 | 2,50 | 1,90 | 1,34 | %72 | <0,0001 |
| Başlama saati | 20:00+ | 63 | 2,50 | 2,01 | 0,84 | %65 | <0,0001 |
| Başlama saati | <17:00 | 28 | 1,52 | 1,21 | 0,29 | %50 | <0,0001 |
| Gün | Hafta içi | 53 | 2,31 | 1,89 | 0,49 | %60 | 0,8554 |
| Gün | Hafta sonu | 123 | 2,36 | 1,84 | 1,21 | %68 | 0,8554 |
| Yağış | Kuru | 151 | 2,29 | 1,85 | 0,91 | %64 | 0,5487 |
| Yağış | Yağışlı (>0,5 mm) | 25 | 2,65 | 1,80 | 1,50 | %76 | 0,5487 |
| Sezon | 2022-23 | 44 | 2,85 | 2,01 | 1,65 | %73 | 0,0653 |
| Sezon | 2023-24 | 86 | 2,29 | 1,86 | 1,01 | %66 | 0,0653 |
| Sezon | 2024-25 | 46 | 1,96 | 1,71 | 0,33 | %59 | 0,0653 |

![Hata grupları](figures/ml_error_groups.png)

**En çok yanılınan 10 maç**

| Tarih | Maç | Stadyum | MAE (km/s) | İşaretli hata |
|---|---|---|---|---|
| 04.06.2023 19:00 | Galatasaray – Fenerbahçe | Seyrantepe (GS) | 12,57 | 12,57 |
| 23.04.2023 19:00 | Galatasaray – Vavacars Fati̇h Karagümrük | Seyrantepe (GS) | 8,79 | 8,79 |
| 08.12.2023 20:00 | Galatasaray – Yukatel Adana Demi̇rspor | Seyrantepe (GS) | 7,77 | 6,55 |
| 10.11.2024 16:00 | Galatasaray – Samsunspor | Seyrantepe (GS) | 7,08 | 7,08 |
| 16.09.2023 20:00 | Galatasaray – Yilport Samsunspor | Seyrantepe (GS) | 6,99 | 6,99 |
| 05.05.2024 19:00 | Galatasaray – Ems Yapi Si̇vasspor | Seyrantepe (GS) | 6,74 | 6,74 |
| 21.01.2023 19:00 | Galatasaray – Fraport Tav Antalyaspor | Seyrantepe (GS) | 6,72 | 6,72 |
| 01.04.2023 20:30 | Galatasaray – Adana Demi̇rspor | Seyrantepe (GS) | 5,77 | 3,84 |
| 30.09.2023 19:00 | Galatasaray – Mke Ankaragücü | Seyrantepe (GS) | 5,77 | 5,24 |
| 03.11.2023 20:00 | Galatasaray – Kasimpaşa | Seyrantepe (GS) | 5,56 | 4,94 |

- Bu maçlarda olağandışı bir şey (kaza, yol çalışması, güvenlik önlemi, maç sonrası kutlama) olup olmadığı haber arşivinden kontrol edilebilir. Model bu tür bilgileri görmüyor.

## 6. Sınırlılıklar

- 'Anormal' tanımı bir eşiğe bağlı (%15). `--threshold` ile farklı eşik denenebilir.
- Referans (son 4 hafta medyanı) geçmiş haftalardaki maçları da içerebilir; medyan bunu büyük ölçüde törpüler.
- Hava verisi gerçekleşen değer; gerçek bir uyarı sisteminde hava tahmini kullanılırdı.
- Hata analizi keşifseldir; gruplar birbirinden bağımsız değil (ör. derbiler çoğunlukla FB ve GS'de).

## 7. Yeniden üretim

```powershell
.\.venv\Scripts\python.exe src/ml_predict.py
.\.venv\Scripts\python.exe src/ml_classify.py
```

Seçilen eşikler: {"Kat 1 (test 2023)|Sabit oran": 0.5, "Kat 1 (test 2023)|Kural": 0.5, "Kat 1 (test 2023)|Lojistik regresyon | yok": 0.031, "Kat 1 (test 2023)|Random Forest | yok": 0.133, "Kat 1 (test 2023)|LightGBM | yok": 0.037, "Kat 1 (test 2023)|Lojistik regresyon | maç": 0.071, "Kat 1 (test 2023)|Random Forest | maç": 0.124, "Kat 1 (test 2023)|LightGBM | maç": 0.053, "Kat 2 (test 2024-01..2025-01)|Sabit oran": 0.5, "Kat 2 (test 2024-01..2025-01)|Kural": 0.5, "Kat 2 (test 2024-01..2025-01)|Lojistik regresyon | yok": 0.024, "Kat 2 (test 2024-01..2025-01)|Random Forest | yok": 0.114, "Kat 2 (test 2024-01..2025-01)|LightGBM | yok": 0.046, "Kat 2 (test 2024-01..2025-01)|Lojistik regresyon | maç": 0.037, "Kat 2 (test 2024-01..2025-01)|Random Forest | maç": 0.18, "Kat 2 (test 2024-01..2025-01)|LightGBM | maç": 0.221}. Seçilen ayarlar: {"Kat 1 (test 2023)|Lojistik regresyon | yok": {"C": 10.0}, "Kat 1 (test 2023)|Random Forest | yok": {}, "Kat 1 (test 2023)|LightGBM | yok": {"rounds": 227}, "Kat 1 (test 2023)|Lojistik regresyon | maç": {"C": 10.0}, "Kat 1 (test 2023)|Random Forest | maç": {}, "Kat 1 (test 2023)|LightGBM | maç": {"rounds": 300}, "Kat 2 (test 2024-01..2025-01)|Lojistik regresyon | yok": {"C": 1.0}, "Kat 2 (test 2024-01..2025-01)|Random Forest | yok": {}, "Kat 2 (test 2024-01..2025-01)|LightGBM | yok": {"rounds": 100}, "Kat 2 (test 2024-01..2025-01)|Lojistik regresyon | maç": {"C": 1.0}, "Kat 2 (test 2024-01..2025-01)|Random Forest | maç": {}, "Kat 2 (test 2024-01..2025-01)|LightGBM | maç": {"rounds": 131}}. Sürümler: {"python": "3.13.14", "scikit-learn": "1.9.1", "lightgbm": "4.7.0", "pandas": "3.1.1"}.