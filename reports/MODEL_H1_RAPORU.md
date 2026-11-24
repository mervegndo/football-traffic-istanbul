# H1 regresyon modeli: maç günü hız etkisi (final aşaması taslağı)

Bu dosya `python src/model_h1.py` ile otomatik üretilir. Sayılar her çalıştırmada CSV'lerden yeniden yazılır; yorum cümleleri sayılara bakılarak yazıldı, veri değişirse kontrol edin. Kodun sade anlatımı: [docs/KOD_ACIKLAMA_model_h1.md](../docs/KOD_ACIKLAMA_model_h1.md).

## 1. Kısa özet

- **H1 desteklendi.** Hava, Ramazan/iftar, okul tatili ve tatil etkileri düzeltildikten sonra da maç günü halka 0-1 hızları kontrol günlerinden düşük: maç öncesi -4,8 %, maç sırası -2,7 %, maç sonrası -9,2 % (276 maç; Holm sonrası 3/3 pencere p<0,05).
- Kontrol değişkenleri etkiyi neredeyse hiç değiştirmiyor (M0 ile M1 arasındaki fark ≤ 0,13 puan). Yani Faz 1'deki eşleştirme (aynı hafta günü, aynı saat, ±1-4 hafta) zaten bu etkenleri büyük ölçüde dengelemiş.
- Yanlışlama testleri temiz: ±24 saat placebo ve deplasman testinde 9 karşılaştırmanın 0 tanesi Holm sonrası anlamlı. Etkiler sıfıra yakın ve hepsi ±1,5 %'in içinde.
- Etki stadyuma göre çok farklı: Kadıköy ve Seyrantepe'de büyük, Beşiktaş'ta maç sonrası belirgin, Başakşehir (otoyol hücreleri) ve Kasımpaşa'da küçük ya da yok.
- Dikkat: olay çalışmasında başlamadan 4-6 saat önce de hız düşük (−6, −5, −4 saatleri birlikte sıfır: Wald p = <0,0001). Bu düşüş en çok Kadıköy ve Seyrantepe'de, Başakşehir ve Kasımpaşa'da yok. Erken gelen taraftar hareketliliğiyle uyumlu, ama ayrıca kanıtlanmış değil (bölüm 6).

## 2. Veri ve örneklem

- Birim: (maç, gün, hücre, göreli saat). Her maç için maç günü ve o maçın kontrol günleri aynı tabloda. Ana model tablosu 80.286 satır ve 14.161 sabit etki grubu (maç × hücre × göreli saat) içeriyor.
- H1 örneklemi Faz 1 ile aynı kuraldan geliyor (283 maç). Yeni olarak aynı stadyumda Avrupa/kupa/milli/hazırlık maçı ya da başka bir takımın lig maçı olan **44 kontrol günü** çıkarıldı. Bu yüzden 7 maçın hiçbir hücre-saatinde 3 kontrol değeri kalmadı ve ana model 276 maçla kuruldu. Etkinlikli günleri tutan sürüm sağlamlık tablosunda.
- Eşleştirme kuralı Faz 1 ile aynı: bir hücre-saat, maç günü değeri ve en az 3 kontrol günü değeri varsa kullanılır.
- Yeni değişkenler: okul tatili ve Ramazan/iftar (`collect_calendar_faz2.py`, MEB ve Diyanet tarihleri), etkinlikler (`collect_events.py`, Wikipedia; 159 stadyum etkinliği ve 5 İstanbul Maratonu).

## 3. Model

```
log(hız)  =  b_pre·MAÇ_pre + b_during·MAÇ_during + b_post·MAÇ_post
           + g1·yağış + g2·sıcaklık + g3·rüzgâr + g4·kar + g5·tatil + g6·okul tatili
           + g7·Ramazan + g8·iftar öncesi saat + g9·iftar saati + g10·şehir etkinliği
           + a[maç × hücre × göreli saat]  +  hata
```

- `MAÇ_w` = 1 ise satır maç gününe ve o pencereye ait, kontrol günlerinde 0.
- `a[...]` sabit etkisi: her grup kendi ortalamasıyla karşılaştırılır. Böylece maç günü yalnızca aynı maçın, aynı hücrenin, aynı saatteki kontrol günleriyle kıyaslanır. Stadyum, sezon, hafta günü, başlama saati, hücrenin otoyol olması gibi maç boyunca sabit her şey bu terimin içinde kalır.
- `b_w` log farkıdır; yüzdeye çevirmek için 100·(e^b − 1).
- Her maç her pencerede eşit ağırlık alır (KARARLAR: analiz birimi maç). Standart hatalar maça göre kümelenir.
- H1 ailesi üç pencere, tek yönlü test (hız düşer), Holm düzeltmesi.
- Karma (mixed) model kullanılmadı: sadece 5 stadyum var, 5 gruptan rastgele etki varyansı güvenilir tahmin edilemez. Sabit etki aynı soruyu daha az varsayımla cevaplıyor.

## 4. Ana sonuçlar (H1)

| Pencere | n maç | M1 etki | %95 GA | M1 km/s | Holm p (tek yönlü) | M0 etki | Faz 1 medyan / ortalama |
|---|---|---|---|---|---|---|---|
| Maç öncesi (−3..−1) | 276 | -4,75 % | [-5,90; -3,60] | -1,28 km/s | <0,0001 | -4,62 % | -2,83 % / -4,16 % |
| Maç sırası (0..+1) | 276 | -2,68 % | [-3,80; -1,54] | -1,11 km/s | <0,0001 | -2,57 % | -2,01 % / -2,75 % |
| Maç sonrası (+2..+3) | 276 | -9,25 % | [-10,72; -7,75] | -3,36 km/s | <0,0001 | -9,16 % | -5,04 % / -8,70 % |

Faz 1 sütunu, aynı maçların `match_effects.csv` farklarının medyanı ve ortalamasıdır. Regresyon katsayısı bir ortalamadır; Faz 1'in ana ölçüsü ise medyandı. Büyük stadyumlardaki güçlü düşüşler ortalamayı medyandan daha negatif yapar, bu yüzden iki sayı birebir aynı olmak zorunda değil. Yön ve büyüklük sırası (maç sonrası > maç öncesi > maç sırası) aynı.

## 5. Kontrol değişkenleri

Katsayılar yaklaşık yüzde etkidir (100·b). Bunlar ana sorunun cevabı değil, modelin mantıklı davranıp davranmadığını gösteren kontrollerdir.

| Değişken | Etki (%, yaklaşık) | %95 GA | p (iki yönlü) |
|---|---|---|---|
| Yağış (mm/saat) | -1,11 | [-2,03; -0,18] | 0,0194 |
| Sıcaklık (°C) | -0,17 | [-0,27; -0,08] | 0,0004 |
| Rüzgâr (km/s) | 0,02 | [-0,03; 0,07] | 0,5053 |
| Kar yağışı var (0/1) | 1,76 | [-5,10; 8,63] | 0,6151 |
| Resmi tatil / arife (0/1) | -1,66 | [-8,93; 5,62] | 0,6555 |
| Okul tatili (0/1) | 0,21 | [-0,73; 1,16] | 0,6561 |
| Ramazan günü (0/1) | 3,37 | [2,01; 4,73] | <0,0001 |
| Ramazan, iftardan önceki saat (0/1) | 0,90 | [-1,13; 2,93] | 0,3856 |
| Ramazan, iftar saati (0/1) | 8,17 | [6,04; 10,30] | <0,0001 |
| Şehir geneli etkinlik saati (0/1) | -8,33 | [-20,93; 4,26] | 0,1946 |


- İftar saatinde yollar belirgin şekilde hızlanıyor (8,2 %) ve Ramazan günleri genel olarak biraz daha hızlı (3,4 %). Bu beklenen bir sonuç ve değişkenin doğru kodlandığını gösteriyor.
- Yağışın her mm'si hızı yaklaşık -1,1 % düşürüyor.
- Okul tatili katsayısı küçük ve belirsiz. Kontrol günleri ±1-4 hafta içinden seçildiği için maç ve kontrol günlerinin çoğu aynı okul dönemine düşüyor, yani bu değişkenin değiştiği satır az.

## 6. Olay çalışması (saat saat etki)

![Olay çalışması](figures/model_event_study.png)

| rel_hour | Etki (%) | %95 GA |
|---|---|---|
| -6 | -1,39 | [-2,14; -0,62] |
| -5 | -1,95 | [-2,81; -1,07] |
| -4 | -3,64 | [-4,77; -2,48] |
| -3 | -3,63 | [-4,82; -2,43] |
| -2 | -4,21 | [-5,50; -2,91] |
| -1 | -5,93 | [-7,32; -4,52] |
| 0 | -2,74 | [-4,05; -1,42] |
| 1 | -2,27 | [-3,38; -1,16] |
| 2 | -11,49 | [-13,16; -9,79] |
| 3 | -6,16 | [-7,84; -4,44] |
| 4 | -1,77 | [-2,99; -0,54] |
| 5 | -0,28 | [-1,34; 0,80] |
| 6 | 0,11 | [-0,71; 0,93] |

- Etki +4'ten sonra kayboluyor (+5 ve +6 saatleri sıfırdan ayırt edilemiyor). Kontrol günleri maç gecesinin geç saatlerinde maç gününe benziyor; bu, karşılaştırmanın sistematik olarak kaymadığını destekliyor.
- −6, −5, −4 saatlerinde de düşüş var (-1,4, -1,9, -3,6 %). Stadyumlara bakınca (aşağıdaki şekil ve bölüm 7'deki son sütun) bu düşüş en çok Kadıköy'de, sonra Seyrantepe ve Beşiktaş'ta; Başakşehir ve Kasımpaşa'da yok. Kalabalığı en büyük stadyumlarda taraftarın saatler önce gelmesiyle (kortej, stat çevresinde toplanma) uyumlu. Eğer sorun kontrol günlerinin kötü seçilmesi olsaydı tüm stadyumlarda görülmesi beklenirdi. Yine de bunu doğrudan test etmedik; raporda "öncü etki" olarak dürüstçe yazılmalı. KARARLAR'daki açık nokta (FB 22.10.2023'te düşüşün −4'te başlaması) tüm maçlarda da görülüyor.

![Olay çalışması, stadyumlara göre](figures/model_event_study_stadium.png)

## 7. Etki hangi koşulda büyük? (M2, keşifsel)

### Stadyumlara göre

| Stadyum | n maç | Maç öncesi (−3..−1) | Maç sırası (0..+1) | Maç sonrası (+2..+3) | −6..−4 ort. (%) |
|---|---|---|---|---|---|
| Kadıköy (FB) | 55 | -12,0 [-14,2; -9,7] | -4,4 [-5,9; -2,9] | -14,8 [-17,2; -12,3] | -6,3 |
| Beşiktaş (BJK) | 53 | -1,3 [-3,9; 1,3] | 1,4 [-2,3; 5,1] | -7,8 [-10,5; -4,9] | -2,1 |
| Seyrantepe (GS) | 57 | -8,1 [-11,2; -5,0] | -8,1 [-10,5; -5,7] | -20,4 [-23,6; -17,0] | -3,3 |
| Başakşehir (IBFK) | 58 | -0,1 [-0,9; 0,7] | -0,1 [-1,3; 1,2] | -0,2 [-1,6; 1,2] | 0,9 |
| Kasımpaşa (KAS) | 53 | -1,8 [-3,5; -0,2] | -1,8 [-3,9; 0,4] | -1,4 [-3,2; 0,5] | -0,7 |

![Stadyum ve deplasman](figures/model_stadium.png)

### Etkileşim modeli

Referans maç: Kadıköy (FB), 19:00-19:59 başlama, hafta içi, derbi değil, seyircili. Referans maçın etkisi: öncesi -13,5 %, sırası -5,0 %, sonrası -13,3 %. Tablodaki sayılar bu referansa göre yüzde PUAN farkıdır (pozitif = düşüş daha küçük). q: 27 etkileşim testinin tamamı üzerinde BH-FDR. * = q<0,05.

| Özellik | Maç öncesi (−3..−1) | Maç sırası (0..+1) | Maç sonrası (+2..+3) |
|---|---|---|---|
| Başlama 13-17 | -0,0 (q=0,987) | -2,4 (q=0,151) | -3,0 (q=0,146) |
| Başlama 20+ | 2,0 (q=0,228) | -1,4 (q=0,428) | -2,1 (q=0,304) |
| Hafta sonu | -0,8 (q=0,601) | 1,4 (q=0,332) | -3,6 (q=0,023) * |
| Derbi | 1,2 (q=0,784) | -0,4 (q=0,897) | -6,0 (q=0,055) |
| Seyircisiz (2020-21) | 5,8 (q=0,000) * | 3,2 (q=0,059) | 9,6 (q=0,000) * |
| Stadyum BJK | 11,3 (q=0,000) * | 5,8 (q=0,010) * | 7,9 (q=0,000) * |
| Stadyum GS | 4,0 (q=0,061) | -3,7 (q=0,023) * | -6,8 (q=0,002) * |
| Stadyum IBFK | 13,0 (q=0,000) * | 4,8 (q=0,000) * | 15,6 (q=0,000) * |
| Stadyum KAS | 11,3 (q=0,000) * | 3,3 (q=0,023) * | 14,7 (q=0,000) * |

- Stadyum farkları en güçlü açıklayıcı. Diğer her şey sabitken Başakşehir ve Kasımpaşa'da düşüş referanstan çok daha küçük, Seyrantepe'de maç sırası ve sonrası daha büyük.
- Seyircisiz 2020-21 sezonunda düşüş belirgin şekilde daha küçük. Bu sezon pandemi kısıtlamalarıyla iç içe olduğu için nedensel yorum yapılmaz (KARARLAR); "seyirci yokken etki zayıflıyor" ile tutarlı bir betimlemedir.
- Başlama saati bandı, stadyum ve diğer değişkenler sabit tutulunca anlamlı değil (Faz 1 keşifsel bulgusuyla aynı).
- Maç sonrası penceresinde hafta sonu maçlarında düşüş 3,6 puan daha büyük (q=0,023). Derbilerde de daha büyük (6,0 puan) ama q=0,055, yani 0,05 sınırının hemen üstünde: "olası" diye yazılmalı.

## 8. Sağlamlık ve yanlışlama testleri

![Sağlamlık](figures/model_robustness.png)

| Senaryo | n maç | Maç öncesi (−3..−1) | Maç sırası (0..+1) | Maç sonrası (+2..+3) | Holm p (pre, during, post) |
|---|---|---|---|---|---|
| M0: kontrol değişkeni yok | 276 | -4,62 [-5,78; -3,45] | -2,57 [-3,69; -1,43] | -9,16 [-10,65; -7,65] | <0,0001, <0,0001, <0,0001 |
| M1: ana model | 276 | -4,75 [-5,90; -3,60] | -2,68 [-3,80; -1,54] | -9,25 [-10,72; -7,75] | <0,0001, <0,0001, <0,0001 |
| Ağırlıksız (hücre-saat eşit) | 276 | -5,44 [-6,62; -4,24] | -3,19 [-4,25; -2,11] | -9,59 [-11,12; -8,04] | <0,0001, <0,0001, <0,0001 |
| SE aya göre kümelenmiş | 276 | -4,75 [-6,04; -3,46] | -2,68 [-3,91; -1,43] | -9,25 [-11,28; -7,17] | <0,0001, <0,0001, <0,0001 |
| 2020-21 sezonu hariç | 217 | -5,72 [-7,03; -4,39] | -3,30 [-4,54; -2,04] | -11,29 [-12,98; -9,57] | <0,0001, <0,0001, <0,0001 |
| Etkinlikli kontrol günleri dahil | 283 | -4,73 [-5,84; -3,60] | -2,69 [-3,78; -1,58] | -9,15 [-10,59; -7,68] | <0,0001, <0,0001, <0,0001 |
| Ortak gün maçları dahil | 286 | -4,69 [-5,81; -3,56] | -2,63 [-3,73; -1,53] | -9,01 [-10,44; -7,55] | <0,0001, <0,0001, <0,0001 |
| Kontrol ±1-2 hafta | 112 | -3,49 [-5,29; -1,67] | -3,41 [-5,24; -1,55] | -8,45 [-10,92; -5,91] | 0,0002, 0,0002, <0,0001 |
| Halka 2 (dış halka) | 276 | -2,27 [-3,03; -1,50] | -0,81 [-1,54; -0,07] | -4,15 [-5,05; -3,23] | <0,0001, 0,0163, <0,0001 |
| Placebo −24 saat | 137 | -0,82 [-1,79; 0,16] | -0,52 [-1,58; 0,55] | -0,65 [-1,42; 0,14] | 0,3060, 0,3362, 0,3060 |
| Placebo +24 saat | 144 | -1,21 [-2,48; 0,08] | -1,01 [-2,13; 0,11] | -0,13 [-1,28; 1,04] | 0,1956, 0,1956, 0,8325 |
| Deplasman testi | 251 | -0,78 [-1,67; 0,11] | 0,41 [-0,48; 1,31] | -0,53 [-1,43; 0,37] | 0,2623, 0,4902, 0,4902 |

- Ana sonuç bütün sağlamlık senaryolarında aynı yönde ve benzer büyüklükte. En büyük değişiklik 2020-21 hariç tutulunca (etki büyüyor, çünkü seyircisiz sezon etkiyi zayıflatıyordu) ve ±2 hafta kontrolde (örneklem küçülüyor, aralıklar genişliyor).
- Halka 2'de (stadyumdan daha uzak hücreler) etki yaklaşık yarıya iniyor: etki stadyuma yaklaştıkça artıyor.
- Placebo: maçlar bir gün kaydırıldığında (Emre'nin Faz 1 kurallarıyla aynı seçim) etki sıfıra yakın. Testler iki yönlü, Holm ile.
- Deplasman testi (Faz 1'de yapılmamıştı): 5 takım deplasmandayken, maç saatinde kendi stadyumlarının hücrelerinde aynı model. Stadyumun kendisinde (veya ortak hücreli komşusunda) o gün maç ya da etkinlik varsa gün kullanılmadı. Etki sıfıra yakın: hız düşüşü takımın kendisinden değil, stadyumdaki maçtan geliyor.

Deplasman testi, stadyumlara göre:

| Stadyum | n deplasman | Maç öncesi (−3..−1) | Maç sırası (0..+1) | Maç sonrası (+2..+3) |
|---|---|---|---|---|
| Kadıköy (FB) | 53 | -0,7 [-2,1; 0,8] | 1,3 [0,1; 2,5] | 0,2 [-0,8; 1,2] |
| Beşiktaş (BJK) | 45 | -2,0 [-4,6; 0,7] | -0,1 [-2,6; 2,5] | -0,8 [-3,6; 2,2] |
| Seyrantepe (GS) | 48 | -2,8 [-5,1; -0,5] | 0,6 [-2,0; 3,3] | -1,2 [-3,4; 1,1] |
| Başakşehir (IBFK) | 56 | 0,7 [-0,3; 1,7] | 0,9 [-0,1; 1,8] | 0,9 [-0,2; 2,0] |
| Kasımpaşa (KAS) | 49 | 0,6 [-1,5; 2,8] | -0,8 [-3,0; 1,5] | -2,1 [-4,4; 0,3] |

## 9. Sınırlılıklar

- Gözlemsel çalışma: maç günleri rastgele atanmadı. Sabit etkiler ve kontroller bilinen farkları düzeltir, bilinmeyenleri düzeltemez.
- Kontrol günleri birden fazla maçta tekrar kullanılabiliyor. Maça göre kümelenmiş SE bunu tamamen yakalamaz; aya göre kümelenmiş sürüm daha geniş aralık veriyor ama sonuç değişmiyor.
- Hava verisi stadyum noktası için tek değer (Open-Meteo, 9-25 km çözünürlük).
- Etkinlik listesi Wikipedia'dan; konserler ve diğer büyük etkinlikler yok. İstanbul Maratonu saatleri yaklaşık.
- Okul tatili tarihleri ulusal MEB takvimi; 2020-21 yılının çoğu uzaktan eğitimdi.
- İftar saati gün batımı formülünden (+7 dk temkin), Diyanet vaktinden birkaç dakika sapabilir; saat kutusu kullanıldığı için önemsiz.

## 10. Yeniden üretim

```powershell
.\.venv\Scripts\python.exe src/collect_calendar_faz2.py
.\.venv\Scripts\python.exe src/collect_events.py
.\.venv\Scripts\python.exe src/model_h1.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Sürümler ve girdi SHA-256 değerleri: `data/processed/model_h1_manifest.json`. Python 3.13.18, pandas 3.0.5, statsmodels 0.15.0.
