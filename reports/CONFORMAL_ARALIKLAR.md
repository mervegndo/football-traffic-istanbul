# Conformal tahmin aralıkları: LightGBM tahminleri ne kadar güvenilir?

`src/ml_conformal.py` tarafından üretildi.

## Veri ve yöntem

- Kalibrasyon: Kat 1 (test 2023) (40.819 saat). Test: Kat 2 (test 2024-01..2025-01) (43.775 saat). İki katta da tahminler modelin eğitimde görmediği bir yıla ait (ml_predict.py, kayan başlangıç).
- Aralık = tahmin +- q. q, kalibrasyondaki mutlak hataların sonlu örneklem düzeltmeli yüzdeliği.
- Standart: bütün saatler için tek q. Mondrian: her stadyum x {maç penceresi (-3..+3), normal saat} için ayrı q (grup koşullu conformal).
- Maç bilgisi yok = pred_MLB, maç bilgisi var = pred_MLM (ikisi de LightGBM).

## Kapsama ve genişlik (%90 aralık, test yılı)

| Yöntem | Normal saatler | Maç penceresi | Maç sonrası | Genişlik, normal (km/s) | Genişlik, maç penceresi (km/s) |
|---|---|---|---|---|---|
| Standart, maç bilgisi yok | %92,1 | %69,3 | %51,4 | 6,8 | 6,8 |
| Standart, maç bilgisi var | %92,5 | %82,3 | %70,8 | 6,8 | 6,8 |
| Mondrian, maç bilgisi yok | %92,7 | %93,6 | %80,5 | 6,7 | 16,5 |
| Mondrian, maç bilgisi var (ana) | %92,9 | %95,3 | %91,4 | 6,7 | 12,2 |

Test yılında maç penceresinde 644, maç sonrasında 185 saat var. Genişlik = 2q.

### Stadyum bazında, maç penceresi (%90 aralık, ana yöntem)

| Stadyum | Saat | Kapsama | Genişlik (km/s) | Standart, maç bilgisi yok: kapsama |
|---|---|---|---|---|
| GS | 140 | %100,0 | 24,7 | %32,1 |
| FB | 120 | %98,3 | 13,4 | %44,2 |
| BJK | 133 | %91,0 | 7,5 | %80,5 |
| KAS | 121 | %92,6 | 5,6 | %100,0 |
| IBFK | 130 | %94,6 | 8,5 | %92,3 |

### Farklı güven düzeylerinde (ana yöntem)

| Hedef | Tüm saatler | Maç penceresi | Maç sonrası |
|---|---|---|---|
| %80 | %85,0 | %91,1 | %82,2 |
| %90 | %92,9 | %95,3 | %91,4 |
| %95 | %96,5 | %98,6 | %97,3 |

## Maç düzeyi: maç sonrası yavaşlama tahmini ve %90 aralığı

| Stadyum | Kalibrasyon maçı | Test maçı | Aralık (+- km/s) | Kapsama | Tahmini yavaşlama (ort.) | Gerçek yavaşlama (ort.) | Aralığı tamamen sıfırın altında |
|---|---|---|---|---|---|---|---|
| GS | 18 | 19 | 13,8 | %100 | -10,4 | -14,3 | %16 |
| FB | 17 | 17 | 7,3 | %100 | -5,0 | -6,4 | %0 |
| BJK | 15 | 19 | 6,9 | %100 | -2,0 | -3,9 | %0 |
| KAS | 19 | 17 | 3,0 | %94 | -1,3 | -0,4 | %0 |
| IBFK | 13 | 19 | 3,5 | %100 | -0,3 | 0,2 | %0 |

Yavaşlama km/s cinsinden, eksi = yavaşlama. Gerçek yavaşlama = gerçek hız - maç bilgisi olmayan tahmin.

![Conformal aralıklar](figures/conformal_araliklar.png)

## Yorum

- Maçı bilmeyen modelin standart aralıkları normal saatlerde tutuyor (%92,1) ama maç sonrasında çöküyor (%51,4). Yani maç bilgisi olmadan verilen bir güven aralığı, tam da gerektiği saatlerde yanıltıcı.
- Maç bilgisi eklemek tek başına yetmiyor (maç sonrası %70,8). Maç saatleri normal saatlerden daha belirsiz; bunu ayrı kalibre etmek gerekiyor.
- Mondrian + maç bilgisi: kapsama normal saatlerde %92,9, maç sonrasında %91,4. Maç penceresinde ortalama genişlik 12,2 km/s; maç bilgisi olmayan Mondrian aralığı 16,5 km/s. Maç bilgisi aralığı daraltıyor.
- Stadyumlar arasında belirsizlik çok farklı (tablo): büyük stadyumlarda aralık geniş, küçüklerde dar.
- Maç düzeyinde aralıklar geniş: kalibrasyonda stadyum başına sadece 13-19 maç var. Daha çok sezonla daralır.
- Sınır: saatlik hatalar birbirine bağlı; garanti saat başına ortalama kapsama içindir. Test yılı kalibrasyon yılından biraz daha kolay (model daha çok veriyle eğitildi), bu yüzden kapsama hedefin biraz üstünde.
