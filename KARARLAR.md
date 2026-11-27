# Proje Kararları · Son hâli (v2)

*07.11.2026 akşamı · Merve'nin taslağı + Emre'nin geri bildirimi birleştirildi*

Bu dosya kararların **gerekçe kaydıdır**. Uygulama ayrıntıları (tanımlar, şemalar, iş bölümü, zaman çizelgesi)
**`PROJE_REHBERI.md` v2**'de. İki dosya çelişirse rehber geçerlidir.

---

## Emre'nin geri bildirimi: ne kabul edildi, ne netleştirildi

### ✅ Kabul edilenler (planı değiştirdi)
| Geri bildirim | Karar |
|---|---|
| Çok hipotez, tesadüfi anlamlılık riski | **H1 tek birincil hipotez** (3 pencere, Holm düzeltmesi). H2–H6 **keşifsel**, FDR düzeltmeli. |
| H1 maç sırasını kapsamıyordu | H1 artık `pre`, `during` ve `post` pencerelerinin üçünü de test ediyor. |
| H5'teki nedensel iddia fazla güçlü (pandemi karıştırıcısı) | **Haklı.** 2020-21'de sokağa çıkma kısıtlamaları ve değişen ulaşım alışkanlıkları vardı. Bunu ilk planda yeterince vurgulamamıştım. H5 keşifsel, yüzde fark üzerinden, kısıtlama dışı saatlerde, etkileşim terimiyle test ediliyor. "Etki taraftar kaynaklıdır" diye kesin bir iddia kurulmayacak. |
| "Birinde anlamlı, ötekinde değil" grup farkı demek değil | Grup karşılaştırmaları (H2, H3, H5, H6) etki farkını **doğrudan** test ediyor. |
| Hücre-saat satırları bağımsız değil | Analiz birimi **maç**. Regresyonda SE maç bazında kümelenmiş. |
| Kontrol günü kuralı belirsizdi | **Aynı hafta günü, ±1–4 hafta**. Maç/tatil/eksik veri günleri çıkarılıyor, kalanların medyanı alınıyor, en az 3 gün gerekiyor. ±7/±14 gün kuralı sağlamlık kontrolü olarak deneniyor. |
| 20:45 gibi dakikalı başlama saatleri | `rel_hour = floor(saat) − floor(kickoff)`. Yuvarlama sağlamlık kontrolü olarak deneniyor. |
| Beşiktaş hücresi yok, halka tanımı | Halka stadyumun kendi hücresinden hesaplanıyor. Beşiktaş halka 1–2 ile temsil ediliyor ve raporda yazılıyor. |
| Kasımpaşa koordinatı eksikti | Eklendi. Tüm koordinatlar Wikipedia'dan yeniden alındı (Başakşehir ve Kasımpaşa eski değerlerden ~1–2 km farklı çıktı). |
| H6 için ölçülebilir tanım | "Otoyol ağırlıklı hücre" = gece (02–05) medyan hızı > 60 km/s. H6 keşifsel. |
| DiD diyorsak varsayımları açık olmalı | Regresyon formülü açıkça yazıldı. Paralel eğilim varsayımı maç öncesi saatlerin grafiğiyle gösterilecek. |
| Faz 1 çok kalabalık | **Faz 2'ye ertelendi:** okul tatili, Ramazan, milli maç/maraton, kupa/Avrupa, seyirci sayısı, OSM. Faz 1'de sadece resmi tatil + arife + pandemi kısıtlamaları. |
| İş bölümü sadeleşmeli | Emre: fikstür + hava + takvim + kontrol günleri + H1 testleri + placebo. Merve: İBB paneli + birleştirme + regresyon + deplasman testi. Kalite kontrolü, data dictionary ve rapor **ortak**. |
| Python sürümü çelişkisi | **3.13**. `requirements-lock.txt` ile iki bilgisayarda aynı paket sürümleri kurulacak. |
| Ham veri yedeği | Sıkıştırılmış yedek Drive'da. Arşiv açılıp kontrol edilecek, yedek doğrulanmadan ham veri silinmeyecek. |
| Literatür sayıları | Rapora giren her sayı makalenin kendisinden doğrulanacak. Manchester'daki %47 bir **simülasyon** sonucu, gözlenmiş etki olarak sunulmayacak. Olug ve ark. (2024) ile metrik karşılaştırması ancak aynı hedef değişken seçilirse yapılacak. |
| "İlk çalışma" iddiası | Kullanılmayacak. "Taradığımız kaynaklarda bulamadık" denecek. |

### ℹ️ Netleştirilenler (Emre'nin AI'ı bu bilgileri görmemişti)
| Konu | Durum |
|---|---|
| `legacy/data_pipeline.py` repoda yok | Merve'nin bilgisayarındaydı, henüz commit edilmemişti. **Bu akşam push ediliyor.** İBB indirme/filtreleme, kapsam raporu, hava ve TFF scraper'ı içeriyor. 2 aylık gerçek veriyle kısmen test edildi. |
| Hocanın proje metni ve rapor şablonu | Mevcut. Faz 1 raporu **hocanın Word şablonu** (kaynakça **APA**). Final raporu proje metnine göre **IEEE**. APA/IEEE çelişkisi yok, iki farklı teslim. Şablon Emre'ye de gönderilecek. |
| İBB verisi kapsamı ve saat dilimi | Merve'nin önceki çalışmasında Ekim 2023 ve Ocak 2025 dosyaları incelendi (şema aynı, Ekim 2023'te 3 gün eksik, akşam zirvesi ~2 saat kayık). Saat dilimi tam indirmeden **önce** doğrulanacak. Bu konuda Emre'nin AI'ı haklı. |
| Takvim gerçekçi mi? | Sıkı ama script'lerin bir kısmı hazır (legacy). Kapsam daraltıldı. Pazar 13:00'te durum değerlendirilecek. Yetişmeyen keşifsel analizler rapora "Faz 2'de yapılacak" diye girer. |

### ⚠️ Emre için acil not
Emre'nin repo kopyası **OneDrive içindeki "FoDS Project" klasöründe**. Senkronizasyon `.git` ve `.venv` klasörlerini bozabilir. Repo'yu `C:\Users\<ad>\Documents\GitHub\` gibi senkronize olmayan bir klasöre yeniden clone etmesi gerekiyor.

---

## Değişmeyen kararlar (v1'den)
- **Kapsam:** 5 stadyum, 2020-21 → Ocak 2025, sadece Süper Lig.
- **Toplama:** Hiçbir veri elle indirilmiyor. Her kaynak için bir script, tek komutla yeniden üretilebilir. TFF scraper'ı robots.txt'e uyuyor ve istekler arasında bekliyor.
- **Depolama:** Kod GitHub'da (private). Ham veri indirenin bilgisayarında + Drive'da sıkıştırılmış yedek. İşlenmiş küçük dosyalar Drive'da. Final veri seti proje sonunda Kaggle/Zenodo.
- **Sağlamlık kontrolleri:** placebo (±24 saat) ve deplasman testi.
- **Pazartesi'ye iş yok:** Tüm iş Cumartesi akşamı ve Pazar 13:00'e kadar.

---

## 07.11 gece: veri indikten sonra alınan kararlar (v3)
| Konu | Karar | Neden |
|---|---|---|
| Saat dilimi | İBB `DATE_TIME` = yerel saat (61 ayın hepsinde kontrol edildi) | Hiçbir ayda 3 saatlik kayma yok. Maç akşamı düşüşleri başlama saatine hizalı. |
| BJK–KAS ortak hücreleri | İki stadyumda da kullanılır. Aynı gün iç saha oynanan 8 tarih (16 maç) `overlap_same_day=1`, H1 ana analizinden çıkarılır, sağlamlıkta dahil edilir. | BJK'nın kendi hücresi yok, ortak hücreler BJK panelinin %30'u. Emre: aynı gün iki maçın etkisi karışabilir. **27.11 notu:** "kendi hücresi yok" yanlış BJK koordinatından geliyordu; düzeltilmiş koordinatla merkez hücre `sxk97y` ve halka 0-2'de 12 ortak hücre var. Karar aynı kaldı. |
| Sabit hücre paneli | Saatlerin ≥%80'inde verisi olan hücreler. Payda tüm İBB dönemi (44.592 saat). | Gelip giden hücreler halka ortalamasını yapay olarak oynatıyor. Panel %72–88 eşik aralığında aynı. Etki sonuçlarının eşiğe duyarsızlığı ayrıca test edilmeden iddia edilmez (Emre). |
| Raporlama | H1 için halka bazında hücre sayıları raporlanır. Maç-kontrol karşılaştırmasında aynı hücrelerin kullanıldığı belirtilir. | Emre'nin önerisi |

*Hâlâ öneri durumunda olanlar (rehber bölüm 4–5):* pencere kapsamı formülü, `curfews.csv` şeması, kontrol gününde kısıtlama durumunun maç günüyle aynı olması.

---

## 27.11: final ekleri
| Konu | Karar | Neden |
|---|---|---|
| Stadyum koordinatları | BJK (41.03917, 28.99417), Wikidata Q14914703 ve OpenStreetMap stadyum alanı. Diğer 4 stadyum da Wikidata ve OSM stadyum alanının merkeziyle karşılaştırıldı: 8-77 m fark, merkez hücre aynı (Kadıköy iki hücrenin sınırında; merkez hücre OSM alanının merkezini içeren hücre, BJK ile aynı kural). Bütün zincir yeniden çalıştırıldı. | Eski BJK boylamı ~1,1 km doğudaydı (`sxk9kn`, içinde yol yok). |
| Konserler ve yol kapamaları | Ana model (M1) değişmez. İkisi sağlamlık katmanı olarak raporlanır (konser akşamına veya maç dışı bir kapamaya denk gelen kontrol günleri ve maçlar çıkarılır). Konserin kendi etkisi ve maç günü yol kapamaları keşifsel. | Kaynaklar eksik (setlist.fm hayran arşivi, UYM her kapamayı kaydetmiyor). Ana tanımı sonradan değiştirmek analiz esnekliği olur. |
| Raylı sistem yolcu verisi | İBB istasyon bazlı GÜNLÜK giriş sayıları (2021-2025). Her stadyum için önceden seçilmiş bir ana istasyon grubu (en yakın istasyonlar: GS Seyrantepe, FB Söğütlüçeşme, BJK Kabataş, KAS Şişhane + Tünel, IBFK Metrokent + Onurkent); maç günü değeri Faz 1 kontrol günlerinin medyanıyla karşılaştırılır, ±3 gün olay çalışması plasebo olarak. Asıl karar "komşu günlere göre" testle: maç günü log oranı eksi bir gün önce/sonranın ortalaması (komşu günlerde de görülen %1-3 kaymayı temizler), Wilcoxon + 5 ana grup için Holm. Mekanizma analizi, keşifsel; H1 değişmez. | Taraftarın ne kadarının yoldan raya kaydığını gösterir. Saatlik istasyon verisi yok (saatlik set hat düzeyinde, aylık 1-1,8 GB); istasyon kapatma ve ek sefer kararları için geçmişe dönük kaynak yok. |
| Yöntem karşılaştırması | Aynı maç etkisi üç karşı-olguyla: (A) Faz 1 kontrol günleri, (B) panel model M1 aynı maç alt kümesinde yeniden tahmin, (C) maç bilgisi olmayan LightGBM'in "maç olmasaydı" tahmini. Ortak örneklem: M1 ana örneklemi ile ML test yıllarının kesişimi (2023 - Ocak 2025). Uyum maç başına Pearson / Spearman ve ortalama fark (C - A) ile ölçülür. Doğrulayıcı analiz, H1 değişmez. | Sonucun karşı-olgu yöntemine bağlı olmadığını gösterir. C kontrol günü kullanmaz, tamamen ayrı bir yol. |
| Maç profili kümeleme | k-ortalamalar, maç başına 13 saatlik eğri (halka 0-1, -6..+6, kontrol günlerine göre %). Ana çözüm k = 3, önceden sabit (k = 2 sadece etkili / etkisiz ayrımı). Siluet, Ward ile uyum ve bootstrap kararlılığı k = 2..6 için raporlanır. Kümeler maç sonrası ortalamasına göre numaralanır. Keşifsel. | Hocanın istediği farklı ML yöntemlerine denetimsiz öğrenme ekler; trafik yönetimi için "hangi maç ağır geçer" sorusuna cevap. |
| Conformal tahmin aralıkları | Bölünmüş conformal: kalibrasyon 2023 (Kat 1), test 2024 - Ocak 2025 (Kat 2). Ana yöntem Mondrian: her stadyum x {maç penceresi -3..+3, normal saat} için ayrı eşik. Ana güven düzeyi %90. Saatlik hatalar birbirine bağlı olduğu için garanti ortalama kapsama olarak yorumlanır. | Tek bir tahmin yerine güvenilir bir aralık verir. Standart aralık maç saatlerinde eksik kapsar; grup koşullu kalibrasyon bunu düzeltir. |
| Güç analizi | Tek yönlü alfa 0,05, güç %80. MDE iki yoldan: M1 standart hatası (ana) ve Faz 1 maç başına değerlerde Wilcoxon simülasyonu (Hodges-Lehmann'a göre sıfırlanmış yeniden örnekleme). Referanslar: en küçük büyük stadyum etkisi ve seyirci eğiminden beklenen etki. | KAS ve IBFK'da etki çıkmamasının veri azlığından olup olmadığını ayırır. |
| Hava kalitesi (denendi, eklenmedi) | İBB hava kalitesi servisi (saatlik NO2, PM10) Kadıköy istasyonunda (FB stadına 450 m) bütün FB maçlarıyla denendi: maç kaynaklı sistematik bir artış yok (NO2 maç saatlerinde medyan fark -1,3 µg/m³; PM10 sıçramaları maçsız günlerde de var). Raporda tek cümle, sınırlılık olarak. | Ayrı bir bölüm için yeterli sinyal yok. |
