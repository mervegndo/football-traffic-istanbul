# Yöntem karşılaştırması: aynı etki, üç farklı karşı-olgu

`src/model_triangulation.py` tarafından üretildi.

## Soru

Maç günü hız düşüşü, "maç olmasaydı hız ne olurdu" sorusunu nasıl cevapladığımıza bağlı mı? Üç yöntem:

- **A) Kontrol günleri (Faz 1):** aynı hücreler ve saat, aynı haftanın günü ±1-4 hafta, medyan.
- **B) Panel sabit etkili model (M1):** A'daki eşleştirme + hava, tatil, okul tatili, Ramazan.
- **C) ML karşı-olgusu:** maç bilgisi verilmeyen LightGBM, test yılından önceki yıllarla eğitildi. Kontrol günü kullanmaz; "maç olmasaydı" hızını geçmiş örüntülerden tahmin eder.

Ortak örneklem: M1 ana örneklemindeki maçlardan ML test yıllarına (2023 ve 2024 - Ocak 2025) düşen **130** maç (halka 0-1). Her maç eşit ağırlıklı.

## Sonuç 1: pencere etkileri

| Pencere | A) Kontrol günleri (Faz 1) | B) Panel sabit etkili model (M1) | C) ML karşı-olgusu (LightGBM, maç bilgisi yok) |
|---|---|---|---|
| maç öncesi (-3..-1) | %-6,2 [-7,9; -4,4] | %-6,6 [-8,2; -4,9] | %-6,2 [-7,8; -4,7] |
| maç sırasında (0..+1) | %-5,8 [-7,2; -4,4] | %-5,1 [-6,6; -3,6] | %-5,4 [-6,6; -4,2] |
| maç sonrası (+2..+3) | %-14,4 [-16,5; -12,3] | %-14,7 [-16,9; -12,6] | %-14,9 [-17,2; -12,8] |

Karşılaştırma için M1 bütün örneklemde (276 maç, 2020-21 seyircisiz sezon dahil): maç öncesi %-4,9, maç sırasında %-3,4, maç sonrası %-10,5.

## Sonuç 2: maç başına uyum (A ile C)

| Pencere | Maç | Pearson r | Spearman r | Ortalama fark C - A (puan) [%95 GA] | Wilcoxon p (fark) |
|---|---|---|---|---|---|
| maç öncesi (-3..-1) | 130 | 0,79 | 0,79 | -0,00 [-1,15; 0,98] | 0,206 |
| maç sırasında (0..+1) | 130 | 0,82 | 0,80 | 0,38 [-0,44; 1,17] | 0,153 |
| maç sonrası (+2..+3) | 130 | 0,97 | 0,96 | -0,48 [-1,03; 0,06] | 0,025 |

## Kontroller

- A'nın maç günü hızı ile ML tablosundaki gerçek hız aynı saatlerde birebir aynı (en büyük fark 0,000000 km/s): iki yöntem aynı ölçüyü kullanıyor.
- Maçsız 81.500 saatte ML artığı ortalama %-0,24 (medyan %-0,15); akşam 16-23 arası %0,06. Yani ML karşı-olgusu maç olmayan saatlerde sistematik bir sapma yapmıyor.
- Plasebo: maçtan tam 7 gün önceki aynı saatlerde (o saat maç yoksa, 114 maç) C'nin maç sonrası etkisi ortalama %-0,20 (medyan %0,34).

![Yöntem karşılaştırması](figures/yontem_karsilastirma.png)

## Yorum

- Maç sonrası etki üç yöntemde de aynı büyüklükte: A %-14,4, B %-14,7, C %-14,9. Maç başına A ile C arasındaki korelasyon 0,97.
- C, kontrol günü kullanmayan, tamamen farklı bir karşı-olgu. Sonucun kontrol günü seçimimizden kaynaklanmadığını gösteriyor (yöntem üçlemesi / triangulation).
- B ile A arasındaki küçük fark, B'nin hava, tatil ve Ramazan gibi farkları düzeltmesinden ve log ölçeğinde çalışmasından geliyor.
- Sınır: C sadece test yıllarındaki maçlarda var (2023 ve sonrası, hepsi seyircili), bu yüzden ortak örneklemdeki etkiler bütün örneklemden (2020-21 seyircisiz sezon dahil) büyük.
