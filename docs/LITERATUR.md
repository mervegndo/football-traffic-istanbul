# Literatür Taraması: Spor Etkinlikleri ve Kentsel Trafik

*Futbol Maçlarının İstanbul'daki Yerel Trafiğe Etkisi · 07.11.2026*

Bu dosya, rapor şablonundaki **2. RELATED WORK** bölümünün yapısına göre düzenlendi:
2.1 Existing Systems → 2.2 Overall Problems of Existing Systems → 2.3 Comparison (Tablo 2.1).
Sonda **APA formatında kaynakça** var (şablon APA istiyor).

> **Doğrulama durumu:** Her çalışmanın yanında ne kadarını okuduğum yazıyor.
> **[Özet]** = sadece özet/metadata okundu. **[Tam metin]** = makalenin tamamı okundu. **[Hafızadan]** = alanda bilinen
> standart kaynak, bu oturumda içeriğini okumadım (Google Scholar'dan doğrulayın).
> Paywall'lu makalelerin (ScienceDirect, SAGE, Wiley) tam metnine okul kütüphanesi üzerinden erişebilirsiniz.
> Rapora bir sayı yazmadan önce o sayıyı makaleden kontrol edin.

---

## 2.1 Existing Systems (Mevcut çalışmalar)

Literatürü 5 gruba ayırdım. Hocanın şablonu "aynı problemi farklı yöntemle çözen", "aynı yöntemi farklı problemde kullanan"
ve "benzer problem" çalışmalarını istiyor. Bu gruplar tam olarak bunlara karşılık geliyor.

### A. Spor etkinliklerinin trafiğe etkisi: nedensel/ekonometrik çalışmalar (aynı problem)

**1. Humphreys & Tsiukes (2026): Londra, Premier League** [Özet] ⭐ *en yakın çalışma*
- **Veri:** Londra'daki yüksek frekanslı **loop detector** (yola gömülü sensör) hız verisi, 2015–2016. Olay verisi Premier League maç günleri.
- **Yöntem:** Reduced-form regresyon, **event-time analysis** (maça göre saat saat etki) ve **placebo testleri** (maçtan 24 saat önce ve sonra sahte "maç" tanımlayıp etki çıkmadığını göstermek).
- **Bulgular:** Maç günlerinde ortalama hız **%4** düşüyor. Maçtan sonraki 3 saatte düşüş **%7,7**. Etki stadyuma **1 mil (~1,6 km)** içinde en güçlü ve **tek şeritli yollarda** yoğunlaşıyor. Placebo testlerinde anlamlı etki yok.
- **Bize katkısı:** (1) Bizim "halka" hipotezimiz (H4) ile birebir aynı yönde bir bulgu. Karşılaştırma yapabiliriz. (2) Placebo testi yöntemini aynen almalıyız. (3) Bizim 1,5 km yarıçap seçimimiz bu çalışmayla tutarlı.

**2. Humphreys & Pyun (2018): ABD, MLB (beyzbol)** [Özet]
- **Veri:** MLB takımı olan 25 ABD metropolünde 1990–2014 kentsel hareketlilik verisi (günlük araç-mil) ve seyirci sayısı.
- **Yöntem:** **Instrumental variable (IV)** regresyonu. Seyirci sayısı içsel (endojen) kabul ediliyor, yani trafik de seyirciyi etkileyebilir.
- **Bulgular:** Ortalama seyirci düzeyinde günlük araç-mil **~%6,9**, trafik sıkışıklığı **%2** artıyor.
- **Bize katkısı:** Seyirci sayısının trafiğe etkisinin ölçülebildiğini gösteriyor. Bizim seyircili/seyircisiz karşılaştırmamız (H5) bunun "doğal deney" versiyonu.

**3. Hwang, Humphreys & Pyun (2025): New York, Yankee Stadium** [Özet]
- **Veri:** 280.000+ NYC taksi yolculuğu (biniş/iniş zamanı ve yeri), hafta içi akşamlar, Mart–Eylül 2019.
- **Bulgular:** Maç günlerinde yolculuk süresi genel olarak **%1,3** uzun. Stadyum bölgesinden geçen yolculuklarda **%6,3**, maç öncesi yolculuklarda **%17** uzun. Kayıp zamanın yerel ekonomik maliyeti yılda **~2 milyon $**.
- **Bize katkısı:** Etkinin **maç öncesinde** daha büyük olduğunu gösteriyor, yani bizim `pre` penceremiz önemli. Ekonomik maliyet hesabı Discussion bölümünde fikir verebilir.

**4. Feng ve ark. (2026): Manchester, Old Trafford** [Tam metin kısmen]
- **Veri:** A56 yolunun 6,1 km'lik kesitinde 6 otomatik trafik sayacı (hız, akış, doluluk), 2023-24 sezonu.
- **Yöntem:** Maç günlerini **maçtan 7 ve 14 gün önceki/sonraki** kontrol günleriyle karşılaştırma. Sonrasında SUMO mikro-simülasyonuyla şerit yönetimi senaryoları.
- **Bulgular:** Hafta içi maç günlerinde akış **+%13,30**, hız **−%5,77**. Hafta sonu akış **+%4,38**, hız **−%4,74** (makalenin gövdesinden, doğrulayın). Değişken şerit uygulaması gecikmeyi **%47,43**'e kadar azaltabiliyor.
- **Bize katkısı:** (1) **Kontrol günü seçimi** için hazır ve savunulabilir bir kural: aynı hafta günü, ±7 ve ±14 gün. (2) Hafta içi etkinin hafta sonundan büyük çıkması bizim H3 hipotezimizi destekliyor.

**5. Giuliano & Lu (2021): Planlı büyük etkinliklerin trafik etkisi** [Künye başka bir makalenin kaynakçasından, içerik okunmadı]
- Transportation Research Record'da planlı büyük etkinliklerin trafik etkisini analiz eden çalışma. İçeriğini okuyamadım. Kütüphaneden bakıp eklemeye değer.

**6. Propheter (2020): Etkinlik trafiğinin polis müdahale süresine etkisi** [Künye, içerik okunmadı]
- Stadyum etkinliklerinin yarattığı sıkışıklığın **acil servis müdahale sürelerini** uzattığını inceliyor. Discussion bölümünde "bu neden önemli" argümanı için iyi bir kaynak.

### B. Planlı özel etkinlikler için trafik tahmini: makine öğrenmesi (aynı problem, ML tarafı)

**7. Kwoczek, Di Martino & Nejdl (2014): Köln** [Özet]
- **Veri:** Köln şehir merkezi, 7 aylık trafik verisi, planlı özel etkinlikler (stadyum, konser vb.).
- **Yöntem:** İki ML tabanlı yöntem (özetlerde isim verilmiyor). Literatürde k-NN tabanlı olduğu biliniyor, tam metinden doğrulayın.
- **Bulgular:** Mevcut tahmin yöntemlerinden **%35** daha iyi performans.
- **Bize katkısı:** "Normal tahmin modelleri etkinlik günlerinde başarısız oluyor, etkinlik bilgisi eklemek tahmini iyileştiriyor" argümanının temel kaynağı. Faz 2'de "maç özellikleri eklenince model ne kadar iyileşiyor" sorusunu bu argümana dayandırabiliriz.

**8. Kwoczek, Di Martino & Nejdl (2015): "Stuck Around the Stadium?"** [Özet]
- **Veri:** Almanya'da iki stadyum, 2013/14 Bundesliga sezonu maçları. Yol bazında maç günü ve normal gün trafiği.
- **Yöntem:** Her yol segmenti için **yapay sinir ağı sınıflandırıcısı** ("bu yol maçtan etkileniyor mu?"), leave-one-out çapraz doğrulama.
- **Bulgular:** F-ölçüsü **0,97**'ye kadar.
- **Bize katkısı:** "Hangi hücreler etkileniyor?" sorusu bizim için de bir sınıflandırma problemi olabilir (Faz 2 için alternatif hedef değişken).

**9. Tempelmeier, Dietze & Demidova (2020): "Crosstown Traffic", Hannover** [Künye doğrulandı, içerik okunamadı]
- Planlı özel etkinliklerin kentsel trafiğe etkisini (nerede ve ne kadar) **denetimli öğrenmeyle** tahmin ediyor. GeoInformatica'da yayımlanmış. Kütüphaneden tam metne bakın.

**10. Rodrigues, Borysov, Ribeiro & Pereira (2018): Singapur, toplu taşıma** [Özet]
- **Veri:** Akıllı kart (toplu taşıma) kayıtları + web'den otomatik toplanan etkinlik bilgisi.
- **Yöntem:** Gauss süreci bileşenli **Bayesci toplamsal model**. Toplam yolculuğu "rutin" ve "etkinliğe bağlı" bileşenlere ayırıyor.
- **Bulgular:** En iyi baseline'a göre R²'de **%26**'ya kadar iyileşme.
- **Bize katkısı:** "Rutin trafik + maç etkisi" ayrıştırması bizim kontrol günü mantığımızın model tabanlı versiyonu. Faz 2'de toplu taşıma verisi eklersek doğrudan referansımız.

**11. Santanam, Trasatti, Van Hentenryck & Zhang (2021): Atlanta, metro** [Özet]
- **Veri:** Atlanta şehir merkezindeki iki stadyum, MARTA metro kart verisi.
- **Yöntem:** Yolcu kümeleme + doğrusal regresyon + **random forest** ile yolcu tahmini, sonra sefer optimizasyonu.
- **Bize katkısı:** Random forest'ın etkinlik günü tahmininde makul bir baseline olduğunu gösteriyor.

### C. İstanbul trafik verisiyle yapılan çalışmalar (aynı veri, farklı problem)

**12. Olug, Kaya, Tugay & Oguducu (2024): IBB Traffic Graph Data** [Tam metin] ⭐ *aynı veri seti*
- **Veri:** İBB'nin **2.451 konumdan saatlik** verisi: min/maks/ortalama hız ve geçen araç sayısı. Bizim kullandığımız veri setiyle aynı yapı. Ek olarak yaka, ilçe, otoyol/şehir içi ve nüfus yoğunluğu.
- **Yöntem:** İkili tıkanıklık sınıflandırması. Özellikler **1 saat önceki ve 1 hafta önceki** yoğunluk (lag özellikleri). Komşu sensörlerden graf kurup GLEE ile node embedding. Modeller LR, KNN, RF, XGBoost, CatBoost, LightGBM, ExtraTrees.
- **Bulgular:** En iyi model (GLEE + ExtraTrees + feature engineering): Accuracy **0,9653**, F1 **0,9282**, AUROC **0,9877**. Lag özellikleri tek başına doğruluğu **0,7841**'den **0,9551**'e çıkarıyor.
- **Bize katkısı:** (1) Faz 2'de **doğrudan karşılaştırılabilir bir baseline**. Şablon "literatürle karşılaştırın" diyor, işte bu. (2) Lag özelliklerinin ne kadar güçlü olduğunu gösteriyor, mutlaka kullanmalıyız. (3) **Hiç etkinlik/hava değişkeni kullanmıyor.** Bizim katkımız tam olarak bu boşluk.

**13. Korkmaz, Çelik & Tümen (2026): İstanbul trafik olaylarının etkisi** [Tam metin] ⭐ *metodoloji şablonu*
- **Veri:** İBB Trafik Yönetim Merkezi'nin saatlik trafik indeksi (0–100), 2022–2024, **38.430 olay** (kaza, yol çalışması). Olaylar 500 m yarıçap ve saat bazında eşleştirilmiş.
- **Hedef değişken:** Δ Trafik (%) = (T_olay − T_normal) / T_normal × 100. T_normal sadece olay öncesi veriden hesaplanıyor (data leakage önlemi).
- **Yöntem:** Random Forest, XGBoost, LightGBM. Baseline'lar: küme+saat ortalaması, karar ağacı, Ridge. **Rolling-origin validation** (2022'de eğit → 2023'te test, 2022-23'te eğit → 2024'te test). Bootstrap güven aralıkları, Bonferroni düzeltmeli **Wilcoxon** testleri, **SHAP**.
- **Bulgular:** LightGBM R² **0,506**, tarihsel ortalama baseline R² **0,100**. Zamansal özellikler tahmin gücünün **%65,2**'sini oluşturuyor.
- **Bize katkısı:** Faz 2 için neredeyse hazır bir değerlendirme protokolü: zamana göre bölme, baseline karşılaştırması, istatistiksel test, SHAP ile açıklama. Ayrıca "normal trafiğe göre yüzde sapma" hedef değişkeni bizim kontrol günü yaklaşımımızla uyumlu.

**14. Yaman, Başeğmez Sezer & Sezer (2021): İstanbul trafik yoğunluğu modellemesi** [Özet]
- İBB'nin 336 güzergâh verisiyle (Ocak 2020) ön çalışma. Gece 00:00–07:00 arasında yoğunluğun %93 doğrulukla düşük olduğunu raporluyor. Zayıf bir çalışma, sadece "İstanbul verisiyle yapılan önceki çalışmalar" listesinde anılabilir.

**15. Sardoğan, Sevinç, Karaş & Nurunnabi (2026): İstanbul günlük trafiğinin görselleştirilmesi** [Tam metin]
- İBB açık verisiyle 2016–2024 günlük sensör sayımlarının harita görselleştirmesi (Folium, Mapbox, Power BI). Modelleme yok. 2020–21'de pandemi düşüşü, Avrupa yakasının Asya yakasından yoğun olduğu raporlanıyor. Betimsel analizde **Folium** kullanımımız için referans.

### D. Benzer tasarımlar: doğal deneyler ve stadyumların dışsal etkileri (benzer yöntem, farklı problem)

**16. Kurland, Johnson & Tilley (2014): Stadyum çevresinde suç, doğal deney** [Künye doğrulandı, içerik okunamadı]
- Wembley çevresinde maç olan ve olmayan günleri karşılaştırarak suçun **stadyumun kendisinden mi kalabalıktan mı** kaynaklandığını ayırmaya çalışan doğal deney. Bizim H5 (seyircisiz maç) mantığımızla aynı: *"Etkiyi yaratan bina mı, insanlar mı?"*

**17. Bryson, Dolton, Reade, Schreyer & Singleton (2021): Seyircisiz maçlar** [Künye doğrulandı, içerik okunamadı]
- COVID dönemi seyircisiz maçları **doğal deney** olarak kullanıp seyircinin maç sonucu ve hakem kararlarına etkisini ölçüyor. **Seyircisiz maçları doğal deney olarak kullanmanın literatürde kabul gördüğünü** gösteren kaynak. Bizim H5'i savunurken kullanacağız.

**18. Watanabe, Yan & McLeod (2023): NFL maçları ve hava kirliliği** [Tam metin kısmen]
- **Veri:** 32 NFL takımının iç saha maçları 2014–2018, EPA hava kalitesi istasyonları, seyirci sayısı, hava durumu (sıcaklık, rüzgâr, yağış).
- **Yöntem:** Stadyum, hafta günü, yılın haftası ve yıl **sabit etkili** panel regresyon. **Deplasman maçı falsifikasyon testi** (takım deplasmandayken etki çıkmamalı).
- **Bulgular:** Ortalama bir NFL maçı ozonu **~%2** artırıyor.
- **Bize katkısı:** (1) Sabit etkili regresyon tasarımı bizim regresyon modelimiz için şablon. (2) **Deplasman maçı falsifikasyonu** çok akıllıca bir kontrol: Fenerbahçe deplasmandayken Kadıköy'de etki görmemeliyiz. Bunu ekleyelim.

### E. Karıştırıcı değişken: hava durumu

**19. Tsapakis, Cheng & Bolbol (2013): Londra, hava durumu ve seyahat süresi** [Künye doğrulandı, içerik okunmadı]
- Yağmur ve karın Londra'da kentsel seyahat sürelerini ne kadar uzattığını ölçüyor. Hava durumunu neden kontrol ettiğimizi gerekçelendirmek için.

**20. Koetse & Rietveld (2009): Hava durumu ve ulaşım, literatür özeti** [Hafızadan]
- Hava koşullarının trafik hızı, kaza ve talep üzerindeki etkisine dair ampirik bulguların derlemesi. Aynı amaçla.

### Motivasyon için güncel İstanbul haberleri (akademik değil)
- Milliyet (01.12.2025, İHA/AA kaynaklı): Fenerbahçe–Galatasaray derbisi öncesinde, İBB verilerine göre Kadıköy'de trafik yoğunluğu **%85**'e ulaştı. Mesai çıkışı ve yağmurla birleşti. Bu haber üç değişkenimizi (maç, hafta içi akşam, yağış) aynı anda gösteriyor. Introduction'da motivasyon olarak kullanılabilir.
- Derbi günlerinde stadyum çevresinde **yol kapatmaları** yapılıyor (birçok haber var). Bu, etkinin mekanizmalarından biri ve Discussion'da anılabilir.

---

## 2.2 Overall Problems of Existing Systems (Literatürdeki boşluklar)

Taradığım kadarıyla mevcut çalışmaların sınırlılıkları şunlar. Bunlar raporda **"bizim katkımız"** olarak sunulacak:

1. **Coğrafi boşluk:** Çalışmalar ağırlıkla ABD, İngiltere ve Almanya'da. Kıtalararası köprü darboğazları olan ve stadyumları şehrin içinde kalan **İstanbul gibi bir megakent için çalışma bulamadım.**
2. **Taraftar etkisi ile stadyum etkisi ayrılmıyor:** Trafik çalışmaları maç günü ile normal günü karşılaştırıyor. Ama etkinin taraftardan mı, yol kapatmalarından mı, güvenlik önlemlerinden mi geldiğini ayıramıyorlar. **Seyircisiz maçları trafik için doğal deney olarak kullanan bir çalışma bulamadım.** (Seyircisiz maçlar maç sonucu ve hakem kararları için kullanılmış, bkz. Bryson ve ark. 2021.)
3. **Nedensel analiz ile tahmin ayrı ayrı yapılıyor:** Ekonometri çalışmaları (A grubu) etkiyi ölçüyor ama tahmin modeli kurmuyor. ML çalışmaları (B grubu) tahmin ediyor ama etkinin anlamlı olup olmadığını test etmiyor. **İkisini aynı çalışmada birleştiren az.**
4. **İstanbul trafik ML çalışmaları etkinlik bilgisi kullanmıyor:** Olug ve ark. (2024) aynı İBB verisini kullanıyor ama maç, hava veya takvim bilgisi yok. Korkmaz ve ark. (2026) sadece plansız olaylara (kaza, yol çalışması) bakıyor.
5. **Etki heterojenliği az inceleniyor:** Derbi/rekabet, başlama saati ve stadyumun konumu (şehir içi/otoyol) gibi faktörlere göre etkinin nasıl değiştiği sistematik olarak test edilmemiş.
6. **Veri türü:** Çoğu çalışma loop detector veya taksi verisi kullanıyor. **Kaba çözünürlüklü, açık ve ücretsiz geohash verisinin** bu soru için yeterli olup olmadığı test edilmemiş. Bu bizim için hem bir katkı hem de bir sınırlılık.

> ⚠️ Raporda "hiç yapılmamış" yerine **"taradığımız kadarıyla bulamadık"** deyin. Hakemler kesin iddiaları sever ama kanıtlayamayacağınız iddiayı sevmez.

---

## 2.3 Comparison Between Existing and Proposed Method (Tablo 2.1 taslağı)

Şablondaki tablo "Method A, B, C, D, Our Method" sütunlarından oluşuyor. Önerim:

| Özellik | Humphreys & Tsiukes (2026) | Hwang ve ark. (2025) | Feng ve ark. (2026) | Olug ve ark. (2024) | **Bizim çalışma** |
|---|---|---|---|---|---|
| Şehir | Londra | New York | Manchester | İstanbul | **İstanbul** |
| Trafik verisi | Loop detector hızı | Taksi yolculukları | Trafik sayaçları | İBB saatlik, sensör | **İBB saatlik, geohash hücreleri** |
| Etkinlik | Premier League | MLB (1 stadyum) | Premier League (1 stadyum) | Yok | **Süper Lig, 5 stadyum, 5 sezon** |
| Kontrol günü / karşılaştırma | Placebo (±24 saat) | Maç günü / normal gün | ±7 ve ±14 gün | Yok | **Aynı hafta günü ±4 hafta, tatil hariç, hava eşleştirmeli + placebo** |
| Hava durumu kontrolü | Belirtilmemiş | Belirtilmemiş | Yok | Yok | **Var (Open-Meteo)** |
| Seyirci etkisi | Yok | Yok | Yok | Yok | **Seyircisiz/seyircili doğal deney** |
| Mesafe etkisi | Var (1 mil) | Stadyum bölgesi | Tek koridor | Yok | **Halka 0/1/2** |
| İstatistiksel test | Regresyon | Regresyon | Betimsel karşılaştırma | Yok | **Wilcoxon + sabit etkili regresyon + FDR düzeltmesi** |
| ML tahmini | Yok | Yok | Simülasyon | Var (sınıflandırma) | **Var (Faz 2)** |

---

## Projemize aldığımız yöntemler (özet)
| Yöntem | Kaynak | Nerede kullanacağız |
|---|---|---|
| Event-time analizi (maça göre saat saat etki) | Humphreys & Tsiukes (2026) | `rel_hour` değişkeni ve saatlik etki grafiği |
| Placebo testi (sahte maç saati) | Humphreys & Tsiukes (2026) | Sağlamlık kontrolü: maçtan 24 saat önce/sonra |
| **Deplasman maçı falsifikasyonu** | Watanabe ve ark. (2023) | Takım deplasmandayken kendi stadyumunda etki çıkmamalı (**yeni, eklenmeli**) |
| Kontrol günü kuralı (aynı gün, ±7/±14 gün) | Feng ve ark. (2026) | Kontrol günü seçimimizin gerekçesi |
| Mesafe bantları | Humphreys & Tsiukes (2026) | H4: halka 0/1/2 |
| Sabit etkili panel regresyon | Watanabe ve ark. (2023) | Regresyon modelimiz (stadyum, saat, hafta günü, ay sabit etkileri) |
| Seyircisiz maç doğal deneyi | Bryson ve ark. (2021), Kurland ve ark. (2014) | H5 |
| Lag özellikleri (1 saat, 1 hafta önce) | Olug ve ark. (2024) | Faz 2 feature engineering |
| Rolling-origin validation, LightGBM, SHAP, Wilcoxon + Bonferroni | Korkmaz ve ark. (2026) | Faz 2 değerlendirme protokolü |
| "Normal trafiğe göre % sapma" hedefi | Korkmaz ve ark. (2026) | Faz 2 hedef değişken adayı |

---

## References (APA)

Bryson, A., Dolton, P., Reade, J. J., Schreyer, D., & Singleton, C. (2021). Causal effects of an absent crowd on performances and refereeing decisions during Covid-19. *Economics Letters, 198*, 109664.

Feng, Y., Qiu, J., Camarcat, L., Zhou, W., Barnett, L., Michalaki, P., Ubhi, S., Sajid, M. H., Tune, H., Watts, D., & Quddus, M. (2026). Operational impacts of dynamic lane management on event-induced traffic congestion: Evidence from Greater Manchester, UK. *European Transport Research Review, 18*, 62. https://doi.org/10.1186/s12544-026-00811-7

Giuliano, G., & Lu, Y. (2021). Analyzing traffic impacts of planned major events. *Transportation Research Record, 2675*(8), 432–442. https://doi.org/10.1177/0361198121998710

Humphreys, B. R., & Pyun, H. (2018). Professional sporting events and traffic: Evidence from U.S. cities. *Journal of Regional Science, 58*(5), 869–886. https://doi.org/10.1111/jors.12389

Humphreys, B. R., & Tsiukes, A. (2026). London traffic congestion and premier league football matches. *Transportation Research Part A: Policy and Practice, 206*, 104926. https://doi.org/10.1016/j.tra.2026.104926

Hwang, H., Humphreys, B. R., & Pyun, H. (2025). Game day traffic and sports: Evidence from Yankee Stadium in the Bronx. *Journal of Sports Economics, 26*(3), 219–239. https://doi.org/10.1177/15270025241289400

Koetse, M. J., & Rietveld, P. (2009). The impact of climate change and weather on transport: An overview of empirical findings. *Transportation Research Part D: Transport and Environment, 14*(3), 205–221. *(Hafızadan, doğrulayın.)*

Korkmaz, A., Çelik, U., & Tümen, V. (2026). Traffic incident impact prediction using machine learning and explainable AI: Evidence from Istanbul. *Electronics, 15*(6), 1162. https://doi.org/10.3390/electronics15061162

Kurland, J., Johnson, S. D., & Tilley, N. (2014). Offenses around stadiums: A natural experiment on crime attraction and generation. *Journal of Research in Crime and Delinquency, 51*(1), 5–28. https://doi.org/10.1177/0022427812471349

Kwoczek, S., Di Martino, S., & Nejdl, W. (2014). Predicting and visualizing traffic congestion in the presence of planned special events. *Journal of Visual Languages and Computing, 25*(6), 973–980. https://doi.org/10.1016/j.jvlc.2014.10.028

Kwoczek, S., Di Martino, S., & Nejdl, W. (2015). Stuck around the stadium? An approach to identify road segments affected by planned special events. In *2015 IEEE 18th International Conference on Intelligent Transportation Systems* (pp. 1255–1260). IEEE. https://doi.org/10.1109/ITSC.2015.206

Olug, E., Kaya, K., Tugay, R., & Oguducu, S. G. (2024). *IBB traffic graph data: Benchmarking and road traffic prediction model* (arXiv:2408.01016). arXiv. https://arxiv.org/abs/2408.01016

Propheter, G. (2020). Do urban sports facilities have unique social costs? An analysis of event-related congestion on police response time. *International Journal of Urban Sciences, 24*(2), 271–281.

Rodrigues, F., Borysov, S. S., Ribeiro, B., & Pereira, F. C. (2018). *A Bayesian additive model for understanding public transport usage in special events* (arXiv:1812.08755). arXiv. https://arxiv.org/abs/1812.08755

Santanam, T., Trasatti, A., Van Hentenryck, P., & Zhang, H. (2021). *Public transit for special events: Ridership prediction and train optimization* (arXiv:2106.05359). arXiv. https://arxiv.org/abs/2106.05359

Sardoğan, E., Sevinç, H. K., Karaş, İ. R., & Nurunnabi, A. (2026). From data to map: Geospatial visualization of Istanbul's daily traffic. *International Archives of the Photogrammetry, Remote Sensing and Spatial Information Sciences, XLVIII-4/W19-2025*, 111–118. https://doi.org/10.5194/isprs-archives-XLVIII-4-W19-2025-111-2026

Tempelmeier, N., Dietze, S., & Demidova, E. (2020). Crosstown traffic: Supervised prediction of impact of planned special events on urban traffic. *GeoInformatica, 24*, 339–370. https://doi.org/10.1007/s10707-019-00366-x *(Sayfa numaralarını doğrulayın.)*

Tsapakis, I., Cheng, T., & Bolbol, A. (2013). Impact of weather conditions on macroscopic urban travel times. *Journal of Transport Geography, 28*, 204–211.

Watanabe, N., Yan, G., & McLeod, C. (2023). The impact of sporting events on air pollution: An empirical examination of National Football League games. *Sustainability, 15*(6), 5568. https://doi.org/10.3390/su15065568

Yaman, T. T., Başeğmez Sezer, H., & Sezer, E. (2021). Modeling urban traffic by means of traffic density data: Istanbul case. In C. Kahraman et al. (Eds.), *Intelligent and Fuzzy Techniques: Smart and Innovative Solutions (INFUS 2020)* (Advances in Intelligent Systems and Computing, Vol. 1197, pp. 867–874). Springer. https://doi.org/10.1007/978-3-030-51156-2_100

*Veri kaynakları da kaynakçaya eklenmeli:* İBB Açık Veri Portalı (Saatlik Trafik Yoğunluk Veri Seti), TFF fikstür sayfaları, Open-Meteo (Zippenfenig, 2023).
