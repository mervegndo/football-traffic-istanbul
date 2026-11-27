# Yol kapama duyuruları (İBB UYM) ve maç etkisi

*`src/model_closures.py` tarafından üretildi. Sayıların hepsi `data/processed/kapama_*.csv` dosyalarında.*

## Veri

- Kaynak: İBB Açık Veri Portalı, "Ulaşım Yönetim Merkezi Trafik Duyuruları Verisi" (27.11.2026'da okundu), `data/external/uym_duyurular_2020_2025.csv`: 5 duyuru türü, 01.07.2020-31.01.2025, stadyumlara en çok 4 km: **825 duyuru**, 484 tanesi bir stadyumun halka 0-2'sinde.
- Kategori başlıktaki kelimelerden çıkarıldı (kurallar `model_closures.py` başında):

| Kategori | Duyuru | Halka 0-2'de |
|---|---|---|
| Maç / futbol | 190 | 127 |
| Konser | 1 | 0 |
| Etkinlik (maraton, miting, tören, protokol...) | 116 | 37 |
| Bakım, onarım, yapım | 208 | 146 |
| Köprü açma (Haliç köprüleri gece deniz trafiğine açılıyor) | 37 | 37 |
| Sebep yazmıyor / diğer | 273 | 137 |

- UYM her kapamayı kaydetmiyor ve kayıt alışkanlığı yıllara göre değişiyor (aşağıdaki kapsam tablosu). Bu yüzden "duyuru yok" kapama olmadığı anlamına gelmez.

## 1. Mekanizma: maç günü yol kapamaları (keşifsel)

190 maç/futbol duyurusundan 116 tanesi 105 iç saha maçımıza bağlandı. Başakşehir ve Kasımpaşa maçları için hiç kapama duyurusu yok.

Kapama duyurusu olan maç payı (seyircili maçlar):

| Stadyum | 2021-22 | 2022-23 | 2023-24 | 2024-25 |
|---|---|---|---|---|
| BJK | 19/19 | 16/16 | 12/19 | 4/10 |
| FB | 3/19 | 4/17 | 15/19 | 6/9 |
| GS | 0/19 | 6/18 | 13/19 | 7/11 |
| IBFK | 0/19 | 0/16 | 0/19 | 0/10 |
| KAS | 0/19 | 0/18 | 0/19 | 0/10 |

İlk kapama duyurusunun maç başlamasına göre zamanı (saat, eksi = önce):

| Stadyum | Maç | Medyan | Çeyrekler arası |
|---|---|---|---|
| BJK | 51 | -4,2 | -4,4 .. -3,7 |
| FB | 28 | -3,7 | -4,6 .. -2,9 |
| GS | 26 | -2,1 | -3,2 .. -1,4 |

Duyurularda geçen yollar:

| Stadyum | Yol | Duyuru | Maç |
|---|---|---|---|
| BJK | Dolmabahçe / Bomonti tüneli | 49/59 | 45 |
| BJK | Stadyum çevresi | 26/59 | 21 |
| GS | Stadyum çevresi | 7/27 | 7 |
| GS | TEM Seyrantepe | 2/27 | 2 |

![Kapama mekanizması](figures/kapama_mekanizma.png)

Okuma: ilk kapama duyurusu çoğunlukla maçtan 2-4 saat önce geliyor. Bu, M1'in "maç öncesi" penceresi (-3..-1) ve olay çalışmasındaki erken yavaşlama (-4'ten itibaren) ile aynı zaman. Yani yol kapamaları erken yavaşlamanın olası açıklamalarından biri; ama tek başına kanıt değil, çünkü kapama ve erken gelen seyirci aynı saatlere düşüyor.

Kapama duyurusu olan ve olmayan maçların etkisi (aynı stadyum-sezon içinde, seyircili maçlar, maç başına fark %; HC1 standart hata, iki yönlü p, BH-FDR):

| Model | Pencere | Maç (kapamalı) | Ortalama: kapamalı / kapamasız | Fark, puan [%95 GA] | p | q |
|---|---|---|---|---|---|---|
| A: stadyum x sezon + derbi | Maç öncesi (-3..-1) | 96 (45) | -10,1 / -12,1 | 0,5 [-3,6; 4,7] | 0,7988 | 0,7988 |
| A: stadyum x sezon + derbi | Maç sırası (0..+1) | 96 (45) | -7,1 / -7,8 | 1,8 [-1,4; 5,0] | 0,2679 | 0,4018 |
| A: stadyum x sezon + derbi | Maç sonrası (+2..+3) | 96 (45) | -20,8 / -20,9 | 1,8 [-0,9; 4,6] | 0,1899 | 0,4018 |
| B: A + seyirci (10 bin) | Maç öncesi (-3..-1) | 87 (40) | -11,7 / -12,8 | -0,2 [-4,3; 3,9] | 0,9281 | 0,9281 |
| B: A + seyirci (10 bin) | Maç sırası (0..+1) | 87 (40) | -8,1 / -8,0 | 1,2 [-2,1; 4,4] | 0,4906 | 0,7359 |
| B: A + seyirci (10 bin) | Maç sonrası (+2..+3) | 87 (40) | -21,8 / -21,4 | 1,4 [-1,1; 3,9] | 0,2848 | 0,7359 |

Aynı stadyum ve sezonda, kapama duyurusu olan maçların etkisi olmayanlardan anlamlı biçimde farklı değil (hiçbir pencerede q < 0,05 yok). İki olası açıklama: (a) UYM kapamaların hepsini kaydetmiyor, yani "duyuru yok" maçların bir kısmında da yol kapanmış olabilir; (b) kapamanın ek etkisi seyirci trafiğinin etkisinin yanında küçük.

Dikkat: kapama kararı maçın büyüklüğüne ve riskine göre veriliyor (derbi, kalabalık, Avrupa maçı), ayrıca UYM'nin kayıt tutma alışkanlığı değişiyor. Fark nedensel okunmamalı.

## 2. events.csv'de olmayan futbol günleri

Maçlarımıza bağlanmayan futbol duyuruları 62 (stadyum, gün) çifti veriyor; **9** tanesi events.csv'de yok (Avrupa kupası, başka takımların bu stadyumdaki maçları, açık antrenman). Bu günler sağlamlık senaryolarında kontrol günü olarak kullanılmadı.

| Stadyum | Gün | Duyuru | events.csv'de | İlk başlık |
|---|---|---|---|---|
| BJK | 01.04.2022 | 2 | hayır | Dolmabahçe Tüneli, Vodafone Park Stadyumunda yapılacak olan antrenman nedeniyle tünel her  |
| BJK | 13.11.2022 | 3 | hayır | VODAFONE PARK FUTBOL MÜSABAKASI |
| BJK | 05.10.2023 | 2 | hayır | Beşiktaş Park Stadyumu'nda oynanacak futbol müsabakası nedeniyle stadyum çevresinde 14:30  |
| BJK | 09.11.2023 | 2 | hayır | Beşiktaş Tüpraş Stadyumunda yapılacak müsabaka nedeni ile stadyum çevresi trafiğe kapatılm |
| BJK | 30.11.2023 | 1 | hayır | Beşiktaş Tüpraş Stadyumu'nda yapılacak olan müsabaka nedeniyle stadyum çevresi ve Dolmabah |
| BJK | 09.11.2024 | 1 | hayır | Beşiktaş Tüpraş Stadyumu’nda yapılacak olan futbol müsabakası nedeniyle stadyum çevresi ve |
| GS | 05.07.2020 | 1 | hayır | TEM Seyrantepe Yanyol Galatasaray A.Ş. - Trabzonspor A.Ş. takımları arasında oynananacak o |
| GS | 20.09.2023 | 1 | hayır | TEM Seyrantepe RAMS PARK Stadyumunda gerçekleşecek olan futbol müsabakası sebebiyle stat ç |
| GS | 24.10.2023 | 1 | hayır | Ali Sami Yen Spor Kompleksi RAMS Park Stadyumunda gerçekleşen futbol müsabakası nedeniyle  |

## 3. H1 sonucu yol kapamalarına karşı sağlam mı?

- Başka futbol günü yüzünden çıkan kontrol günü: **6** (M1'deki 1301 kontrol gününden).
- Penceresi (-3..+3) maç dışı bir etkinlik/konser kapamasına değen maç: **0**, kontrol günü: **5**.
- Sebebi açık maç dışı bir kapamaya (etkinlik, konser, bakım) değen maç: **2**; herhangi bir maç dışı kapamaya değen kontrol günü: **20**.

Tablodaki maç sayısı, kendisi çıkarılan maçlardan biraz daha fazla düşebilir: kontrol günleri çıkarılınca bazı maçların en az 3 kontrol günü kuralını sağlayan hücre-saati kalmıyor. Çıkarılan maç ve kontrol günlerinin listesi `data/processed/kapama_cikarilanlar.csv`.

Kontrol: buradaki M1_main, `model_h1.py` sonucuyla en fazla 0.0e+00 puan farklı (aynı model).

| Senaryo | Pencere | Maç | Kontrol günü | Etki % [%95 GA] | Holm p (tek yönlü) |
|---|---|---|---|---|---|
| M1 (ana sonuç) | pre | 276 | 1301 | -4,95 [-6,04; -3,85] | <0,0001 |
| M1 (ana sonuç) | during | 276 | 1301 | -3,38 [-4,35; -2,40] | <0,0001 |
| M1 (ana sonuç) | post | 276 | 1301 | -10,52 [-11,99; -9,03] | <0,0001 |
| Başka futbol günleri de etkinlik günü | pre | 272 | 1295 | -5,06 [-6,16; -3,95] | <0,0001 |
| Başka futbol günleri de etkinlik günü | during | 272 | 1295 | -3,42 [-4,41; -2,43] | <0,0001 |
| Başka futbol günleri de etkinlik günü | post | 272 | 1295 | -10,46 [-11,94; -8,95] | <0,0001 |
| + etkinlik/konser kapamalı günler çıkarıldı | pre | 270 | 1290 | -5,09 [-6,19; -3,98] | <0,0001 |
| + etkinlik/konser kapamalı günler çıkarıldı | during | 270 | 1290 | -3,38 [-4,36; -2,38] | <0,0001 |
| + etkinlik/konser kapamalı günler çıkarıldı | post | 270 | 1290 | -10,39 [-11,88; -8,88] | <0,0001 |
| + bütün maç dışı kapamalar çıkarıldı | pre | 265 | 1265 | -5,12 [-6,24; -3,99] | <0,0001 |
| + bütün maç dışı kapamalar çıkarıldı | during | 265 | 1265 | -3,36 [-4,36; -2,35] | <0,0001 |
| + bütün maç dışı kapamalar çıkarıldı | post | 265 | 1265 | -10,55 [-12,05; -9,02] | <0,0001 |
| + konser akşamları da çıkarıldı | pre | 247 | 1173 | -5,05 [-6,23; -3,86] | <0,0001 |
| + konser akşamları da çıkarıldı | during | 247 | 1173 | -3,25 [-4,29; -2,20] | <0,0001 |
| + konser akşamları da çıkarıldı | post | 247 | 1173 | -10,22 [-11,78; -8,64] | <0,0001 |

Stadyum bazında (maç sonrası penceresi, %):

| Stadyum | M1 (ana sonuç) | Başka futbol günleri de etkinlik günü | + etkinlik/konser kapamalı günler çıkarıldı | + bütün maç dışı kapamalar çıkarıldı | + konser akşamları da çıkarıldı |
|---|---|---|---|---|---|
| FB | -14,76 (n=55) | -14,76 (n=55) | -14,76 (n=55) | -14,75 (n=55) | -14,76 (n=55) |
| BJK | -14,40 (n=53) | -13,99 (n=50) | -13,75 (n=49) | -13,84 (n=49) | -13,55 (n=44) |
| GS | -20,37 (n=57) | -20,38 (n=57) | -20,37 (n=57) | -20,35 (n=57) | -19,57 (n=52) |
| IBFK | -0,20 (n=58) | -0,19 (n=58) | -0,21 (n=58) | -0,21 (n=58) | -0,22 (n=58) |
| KAS | -1,31 (n=53) | -1,45 (n=52) | -1,22 (n=51) | -1,06 (n=46) | -0,43 (n=38) |

## Sınırlılıklar

- UYM her kapamayı kaydetmiyor; kayıt alışkanlığı yıllara ve stadyumlara göre değişiyor (Beşiktaş maçları 2021-23'te neredeyse hep kayıtlı, Başakşehir ve Kasımpaşa hiç).
- Duyurunun başlangıç saati, kapamanın değil duyurunun saati. Önceden yapılan duyurular için kapamanın son 12 saatte olduğu varsayıldı; başlıkta saat aralığı varsa o kullanıldı.
- Kategori başlıktaki kelimelerden çıkarıldı; sebep yazmayan duyurular (D) maç günlerinde maçın kendisi için olabileceğinden maçları çıkarmak için kullanılmadı.
- Duyurunun koordinatı kapanan yolun bir noktası; uzun bir tünelin (ör. Dolmabahçe-Bomonti) etkisi bu noktanın hücresinden daha geniş bir alana yayılabilir.
