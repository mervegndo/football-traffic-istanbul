# H1 ve placebo analiz sonuçları — Emre / 08.11.2026

## H1: önceden belirlenen ana test

H1 örneklemi `ring_group == 'r01'` ve `eligible_h1 == 1`: her pencerede 283 maç. Negatif fark maç günü daha düşük hız demektir. Baseline her hücre × göreli saat için en az üç kontrol değerinin medyanıdır; eşleşmiş hücre-saatler maç düzeyine ortalanır.

| Ölçü | Pencere | n | Medyan | %95 bootstrap GA | Ham p | Holm p (3 test) |
|---|---|---|---|---|---|---|
| diff_kmh | Maç öncesi | 283 | -0.89 | [-1.25, -0.70] | 1.106e-13 | 2.211e-13 |
| diff_kmh | Maç sırası | 283 | -0.83 | [-1.17, -0.56] | 2.76e-11 | 2.76e-11 |
| diff_kmh | Maç sonrası | 283 | -2.08 | [-2.58, -1.50] | 6.062e-26 | 1.819e-25 |
| diff_pct | Maç öncesi | 283 | -3.01 | [-4.11, -1.44] | 2.204e-14 | 4.408e-14 |
| diff_pct | Maç sırası | 283 | -2.33 | [-3.25, -1.21] | 3.924e-12 | 3.924e-12 |
| diff_pct | Maç sonrası | 283 | -6.58 | [-10.38, -4.21] | 2.677e-28 | 8.03e-28 |

Ana km/sa ailesinde Holm sonrası p<0,05 olan pencere sayısı: 3/3. Bu gözlemsel karşılaştırma tek başına nedensellik kanıtı değildir.

Basit yorum: kontrol günleri maçın olmadığı benzer günlerdir; baseline bu günlerden hesaplanan karşılaştırma hızıdır. Medyan, maç farkları sıralandığında ortadaki değerdir. Holm, üç pencereyi test ederken yanlış alarm olasılığını denetler. Bootstrap, maçları tekrar seçerek medyanın belirsizliğini hesaplar. En büyük medyan düşüş maç sonrasındadır; bu, pencereler arası farkın ayrıca test edildiği anlamına gelmez.

`diff_kmh` üç penceresi tek birincil ailedir. H1 yönü düşük hız olduğu için Wilcoxon alternatifi `less` olarak sabitlendi. `diff_pct` üç testi destekleyici ayrı ailedir. Her iki ölçünün altı testi birlikte düzeltilmiş p değerleri de CSV'de bulunur; destekleyici sonuçlar ek bir birincil hipotez diye sunulmaz.

## Yöntem ve belirsizlik

Wilcoxon: `zero_method='wilcox'`, `method='auto'`, süreklilik düzeltmesi yok. Yalnızca sıralamada farklar 10 ondalığa yuvarlanır. Sıfır fark sayısı tabloda kaydedilir. 10,000 bootstrap tekrarı; tohum 20261108; yeniden örnekleme birimi maçtır. Medyan için yüzdelik %95 aralıklar kullanılır; bunlar eşzamanlı/multiplicity düzeltilmiş aralıklar değildir.

Wilcoxon fark dağılımının sıfır çevresindeki simetrisini sınar; keyfi dağılımlarda doğrudan medyan=0 testi diye yorumlanmaz. Maçlar aynı takvim gününü veya kontrol verilerini paylaşabilir. Aynı gün maçlarını birlikte yeniden örnekleyen tarih kümesi bootstrap aralıkları `h1_tests.csv` içinde duyarlılık olarak verildi. Bunlar kontrol günlerinin tekrar kullanımından doğan tüm bağımlılığı gidermez; Wilcoxon p değerleri bağımsızlık varsayımına bağlıdır. Bootstrap da eşleştirilmiş baseline'ları sabit tutar.

[SciPy Wilcoxon yöntemi](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.wilcoxon.html) ve [Holm uygulaması](https://www.statsmodels.org/stable/generated/statsmodels.stats.multitest.multipletests.html).

## Kalite ve duyarlılık

283 × 3 pencere satırının 11 tanesinde eşleşmiş r01 hücre-saat kapsamı %80'in altında; en düşük oran %50.0. Ana örneklem rehberdeki tüm-panel pencere kuralına sadık kalır. `paired_support80` duyarlılığı bu satırları çıkarır. `include_overlap`, geçerli ortak gün maçlarını geri alır. Bunlar `h1_sensitivity.csv` içinde ayrı adlandırılmıştır.

| Sağlamlık örneklemi | Pencere | n | Medyan km/sa | %95 GA | Holm p (3 test) |
|---|---|---|---|---|---|
| paired_support80 | Maç öncesi | 283 | -0.89 | [-1.24, -0.69] | 2.211e-13 |
| paired_support80 | Maç sırası | 282 | -0.83 | [-1.17, -0.53] | 3.726e-11 |
| paired_support80 | Maç sonrası | 273 | -1.83 | [-2.39, -1.38] | 1.909e-23 |
| include_overlap | Maç öncesi | 295 | -0.89 | [-1.23, -0.70] | 7.923e-14 |
| include_overlap | Maç sırası | 295 | -0.83 | [-1.17, -0.56] | 8.384e-12 |
| include_overlap | Maç sonrası | 295 | -2.06 | [-2.58, -1.50] | 8.198e-27 |

Aynı maç gününü paylaşan maçlar birlikte yeniden örneklendiğinde elde edilen km/sa aralıkları:

| Pencere | Benzersiz maç tarihi | Tarih kümesi bootstrap %95 GA |
|---|---|---|
| Maç öncesi | 241 | [-1.25, -0.69] |
| Maç sırası | 241 | [-1.17, -0.53] |
| Maç sonrası | 241 | [-2.54, -1.50] |

| Stadyum | n (her pencere) | pre medyan km/sa | during | post |
|---|---|---|---|---|
| BJK | 55 | -0.61 | -0.71 | -2.67 |
| FB | 56 | -3.41 | -1.21 | -5.42 |
| GS | 58 | -2.46 | -4.55 | -12.08 |
| IBFK | 58 | 0.14 | 0.12 | 0.67 |
| KAS | 56 | -0.57 | -0.40 | -0.56 |

Stadyum tablosu betimseldir; stadyumlar arası farkın istatistiksel testi değildir. Sonuç her stadyumda aynı değildir: IBFK medyanları pozitiftir. BJK'nın halka 0 hücresinde veri bulunmadığından r01 sonucu yalnızca halka 1 hücrelerine dayanır.

## Saatlik eğriler

![Pencere etkileri](figures/h1_window_effects.png)

![Saatlik eğriler](figures/h1_hourly_curves.png)

Saatlik bantlar noktasal güven aralıklarıdır; saat saat yeni hipotez testleri yapılmadı. Üst paneldeki iki medyanın farkı, alt paneldeki maç başına farkların medyanına eşit olmak zorunda değildir.

−6…−4 saatlerinde de betimsel hız farkı negatiftir. Bu, erken maç hareketliliğini veya eşleşmeyen gün koşullarını yansıtabilir; bu analiz ikisini ayıramaz. Paralel eğilim varsayımının doğrulandığı söylenmez.

## ±24 saat placebo

Kickoff ve `date` birlikte ±24 saat kaydırıldı. Aynı hafta gününü koruyan ±1–4 haftalık kontroller yeniden seçildi. Gerçek maç günleri listesi kaydırılmadı. Sahte pencerenin dokunduğu tarihte beş hedef stadyumdan birinde gerçek maç, tatil/arife veya takvim dışı gün varsa sahte olay çıkarıldı. Maç ve kontrol kapsamı, kısıtlama eşleşmesi ve minimum üç kontrol yeniden uygulandı. Bu muhafazakâr seçim placebo örneklemini azaltır.

Farkın iki yönde de sıfırdan ayrılması uyarı olduğundan placebo Wilcoxon alternatifi `two-sided` seçildi. İki kaydırma × üç pencere birlikte altı testlik aile oluşturur; yüzde ölçüsü ayrı destekleyici ailedir. On iki testin tamamına göre Holm da çıktı tablosundadır.

| Sahte olay | Pencere | n | Medyan km/sa | %95 GA | Holm p (6 test) |
|---|---|---|---|---|---|
| placebo_minus24 | Maç öncesi | 139 | -0.26 | [-0.50, -0.06] | 0.333 |
| placebo_minus24 | Maç sırası | 139 | -0.22 | [-0.50, 0.25] | 0.5957 |
| placebo_minus24 | Maç sonrası | 139 | -0.08 | [-0.42, 0.17] | 0.333 |
| placebo_plus24 | Maç öncesi | 148 | -0.21 | [-0.47, 0.04] | 0.1301 |
| placebo_plus24 | Maç sırası | 148 | -0.18 | [-0.53, 0.00] | 0.05012 |
| placebo_plus24 | Maç sonrası | 148 | 0.00 | [-0.29, 0.17] | 0.5957 |

Placebo km/sa ailesinde Holm sonrası p<0,05 olan karşılaştırma: 0/6. Anlamlılık bulunmaması sıfır etki veya yöntemin doğruluğunun kanıtı değildir; örneklem ve aralıklarla birlikte okunmalıdır. Anlamlı bir placebo sonucu varsa ana etkinin yorumu sınırlandırılır; sonuç saklanmaz.

`placebo_audit.csv` tüm dışlamaları kaydeder. `placebo_common_sample.csv`, her kaydırmada kalan aynı maç kimlikleri üzerindeki gerçek ve sahte sonuçları verir; farklı örneklem büyüklükleri doğrudan etki farkı diye yorumlanmaz.

## Kısıtlama kaynakları

İlçe özetleri yerine İçişleri genelgelerinin asıl metinleri veya resmi açıklamalarına geçildi. Bazı genelge PDF'leri üniversite, MEB okulu veya meslek odası sunucusundaki kopyalardır; hepsinin İçişleri alan adında olduğu iddia edilmez. `curfews.csv` içindeki 151 aralığın başlangıç, bitiş ve kapsam değerleri değişmedi; toplam 2.778 saat aynıdır. Kaynak dökümü: [CALENDAR_SOURCES.md](../docs/CALENDAR_SOURCES.md).

## Yeniden üretim

```powershell
.\.venv\Scripts\python.exe src/analyze_h1.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Sayısal sonuçlar `data/processed/h1_*.csv`, `placebo_*.csv`; girdi SHA-256 değerleri, paket sürümleri ve yöntem seçenekleri `h1_analysis_manifest.json` dosyasında. Beş rastgele maçın 15 pencere hesabı ham hücre verisinden bağımsız döngüyle karşılaştırıldı. Grafiklerin PNG ve PDF sürümleri `reports/figures/` içinde.
