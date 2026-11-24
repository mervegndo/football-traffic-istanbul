# `ml_predict.py`: makine öğrenmesi kısmının sade anlatımı

Sonuçlar: [reports/ML_RAPORU.md](../reports/ML_RAPORU.md).

## Hangi soruyu cevaplıyor?

Regresyon (M1) şunu söyledi: maç günü stadyum çevresinde hız düşüyor (maç sonrası yaklaşık %9). Bu **açıklama** sorusu.

ML kısmı başka bir soru soruyor: **"Bir trafik tahmin sistemi maç takvimini bilseydi, tahminleri ne kadar iyileşirdi?"** Bu bir **tahmin** sorusu. İkisi birbirini tamamlıyor:

- M1: "maç trafiği yavaşlatıyor mu, ne kadar?" (nedensel tarafa yakın)
- ML: "bu bilgi pratikte işe yarıyor mu?" (uygulama tarafı)

Literatürle bağlantı: Olug ve ark. (2024) aynı İBB verisiyle tahmin yapıyor ama maç bilgisi kullanmıyor. Korkmaz ve ark. (2026) LightGBM + SHAP + yıllara göre ileri doğrulama kullanıyor; biz aynı protokolü izliyoruz.

## Veri

- Bir satır = bir stadyum × bir saat. 5 stadyum, Ağustos 2020 – Ocak 2025.
- Hedef (tahmin edilen şey): halka 0-1 hücrelerinin ortalama hızı (km/s), `stadium_hourly.parquet` dosyasındaki `speed_r01`.
- Hücrelerin %80'inden azında veri olan saatler çıkarıldı (ortalama birkaç hücreye kalınca gürültülü olur).

## Özellikler (modele verilen bilgiler)

**Temel özellikler** (iki modelde de var):
- Takvim: saat, hafta günü, ay, hafta sonu, zaman eğilimi (yıllar içinde trafik değişiyor).
- Tatil, arife, okul tatili, Ramazan, iftar saati ve bir önceki saat, sokağa çıkma kısıtı.
- Hava: sıcaklık, yağış, rüzgâr, kar.
- **Gecikmeli hızlar (lag):** 24 saat önceki hız, 1 hafta önceki aynı saatin hızı, son 4 haftanın aynı saat medyanı. Bunlar "bu yolun normali ne?" bilgisini taşıyor.

**Maç özellikleri** (sadece ikinci modelde): bu saatte bu stadyumda maç var mı, başlamaya göre kaçıncı saat (−6..+6), derbi mi, seyirci var mı, başlama saati, stadyumda başka etkinlik (Avrupa maçı, kupa, konser).

**Neden 1 saat önceki hızı kullanmıyoruz?** Maç sırasında 1 saat önceki hız zaten maçtan etkilenmiş olur; model maç bilgisi olmadan da "az önce yavaştı, şimdi de yavaş" diyebilir. Bu, maç bilgisinin değerini ölçmemizi bozar. Ayrıca gerçek kullanım "yarın akşam ne olacak?" gibi bir gün önceden planlama.

## Modeller

| Model | Ne yapar |
|---|---|
| B0 tarihsel ortalama | Eğitim döneminde aynı stadyum, aynı hafta günü, aynı saatin ortalaması. En basit tahmin. |
| B1 geçen hafta | Bir hafta önceki aynı saatin hızı. |
| LightGBM, maç bilgisi yok | Temel özelliklerle gradient boosting. |
| LightGBM + maç bilgisi | Aynı model, aynı ayarlar + maç özellikleri. |

**LightGBM nedir?** Çok sayıda küçük karar ağacını sırayla kurar; her yeni ağaç öncekilerin hatasını düzeltmeye çalışır (gradient boosting). Tablo verisinde genelde en iyi sonuçları veren yöntemlerden biri. Amaç fonksiyonu olarak L1 (mutlak hata) kullandık, çünkü değerlendirme ölçümüz MAE ve L1 aykırı değerlere daha az duyarlı.

**Adil karşılaştırma:** İki LightGBM'in tek farkı maç özellikleri. Ayarlar, eğitim verisi, test verisi aynı. Bu yüzden aradaki hata farkı = maç bilgisinin katkısı.

## Değerlendirme: yıllara göre ileri doğrulama

Zaman serisinde rastgele bölme yapılmaz; gelecekten öğrenip geçmişi tahmin etmek hile olur. Onun yerine:

- **Kat 1:** 2020-08 .. 2022 ile eğit, 2023'ü tahmin et.
- **Kat 2:** 2020-08 .. 2023 ile eğit, 2024 – Ocak 2025'i tahmin et.

Test yılı eğitimde hiç görülmüyor. Kaç ağaç kurulacağına (erken durdurma) eğitim döneminin son %10'una bakarak karar veriliyor; test verisi bu kararda da kullanılmıyor.

**Ölçüler:**
- **MAE** (ortalama mutlak hata, km/s): "tahmin ortalama kaç km/s şaşıyor". Kolay anlaşılır.
- **RMSE:** büyük hataları daha çok cezalandırır.
- **R²:** hedefin değişkenliğinin ne kadarını açıkladığımız.

Hepsi dört alt kümede: tüm saatler, maçsız saatler, maç penceresi (−3..+3), maç sonrası (+2..+3).

**Maç başına test:** Her test maçı için iki modelin pencere MAE'sini hesaplıyoruz. Fark = kazanç. Bu farklar üzerinde:
- **Wilcoxon işaretli sıra testi** (tek yönlü): "kazanç sistematik olarak sıfırdan büyük mü?" Normal dağılım varsaymaz.
- **Bootstrap %95 güven aralığı:** maçları 5000 kez yeniden örnekleyip ortalama kazancın aralığını buluyoruz.

## Yorumlama: SHAP

ML modelleri "kara kutu" diye eleştirilir. SHAP her tahmini şöyle böler:

`tahmin = ortalama tahmin + özellik 1'in katkısı + özellik 2'nin katkısı + ...`

Bu katkılar oyun teorisindeki Shapley değerlerine dayanıyor: her özelliğin, tüm olası özellik sıralamalarındaki ortalama marjinal katkısı. LightGBM bunu ağaçlar için hızlı ve kesin hesaplıyor (`predict(..., pred_contrib=True)`), ayrıca bir paket kurmaya gerek yok.

Biz maç özelliklerinin katkılarını topluyor ve başlamaya göre saate (rel_hour) göre ortalamasını alıyoruz. Bu bir çeşit **"ML olay çalışması"**. Regresyondaki olay çalışmasıyla aynı şekli vermesi, iki bağımsız yöntemin aynı sonuca vardığını gösteriyor. Bu raporda güçlü bir argüman.

**Önemli:** SHAP nedensellik göstermez. "Model bu bilgiyi böyle kullandı" der. Nedensel yorum M1'den gelir; ML onu destekler.

## Çalıştırma

```powershell
.\.venv\Scripts\python.exe src/ml_predict.py      # tablo + 4 LightGBM eğitimi + rapor (birkaç dakika)
.\.venv\Scripts\python.exe src/report_ml.py       # sadece rapor ve şekilleri yeniden yazmak için
```

Sonuçlar `deterministic=True` ve sabit tohumla (seed) üretiliyor; aynı paket sürümleriyle aynı sayılar çıkmalı.

## Sunumda sorulabilecek sorular

- *"Neden derin öğrenme değil?"* Veri tablo halinde ve görece küçük (yaklaşık 190 bin satır). Bu tür veride gradient boosting genelde daha iyi ve yorumlanması (SHAP) daha kolay. Literatür (Korkmaz 2026) de aynı tercihi yapıyor.
- *"Tüm saatlerde fark neden bu kadar küçük?"* Maç saatleri verinin çok küçük bir kısmı. Asıl ölçü maç saatlerindeki iyileşme.
- *"Aşırı uyum (overfitting) var mı?"* Test yılları eğitimde hiç görülmedi ve iki farklı yılda da iyileşme var.
- *"Hava verisi gerçekleşen değer, gerçek bir sistemde bilinmez."* Doğru; sınırlılık olarak yazıldı. İki model de aynı hava verisini kullandığı için karşılaştırma etkilenmez.
