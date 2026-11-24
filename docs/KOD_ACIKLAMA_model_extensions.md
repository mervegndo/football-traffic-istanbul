# `model_extensions.py` ve `collect_attendance.py`: sade anlatım

Bu not, final aşamasında ana modele (M1) eklenen dört analizi anlatıyor. Amaç: sunumda ve raporda her adımı kendi cümlelerinle anlatabilmen. Sonuçlar: [reports/EXTENSIONS_RAPORU.md](../reports/EXTENSIONS_RAPORU.md).

## Önce bir hatırlatma: M1 neyi yapıyordu?

Her maç için maç gününü, o maçın kontrol günleriyle (aynı hafta günü, ±1-4 hafta) **aynı hücre ve aynı saatte** karşılaştırıyoruz. Regresyondaki "sabit etki" (maç × hücre × göreli saat) bunu sağlıyor. Katsayı `b`, maç gününün log hız farkı; yüzde = `100·(e^b − 1)`.

Buradaki dört analiz bu modeli **bozmadan** genişletiyor. Hepsinde aynı fonksiyonları (`model_h1.prepare`, `fit_fe`, `match_weights`) kullanıyoruz. Hepsi keşifsel: birincil hipotez hâlâ sadece H1.

---

## E1. Maç sonucu ve derbi

**Soru:** Ev sahibi kazanınca maç sonrası trafik daha mı yavaş (kutlama)? Derbilerde etki daha mı büyük?

**Nasıl:** "Etkileşim" terimi ekliyoruz: `MAÇ_post × kazandı`, `MAÇ_post × kaybetti`, `MAÇ_post × derbi` (her pencere için). Referans beraberlik. Aynı modele stadyum, hafta sonu ve seyircisiz sezon da etkileşim olarak giriyor, çünkü bunları sabit tutmazsak sonuç etkisi ile stadyum etkisi karışır.

**Neden "ham" ve "düzeltilmiş" iki tablo var?** Ham tabloda kazanılan maçlarda düşüş daha büyük görünüyor. Ama kazanılan maçların çoğu FB ve GS'nin evinde ve bu stadyumlarda etki zaten büyük. Stadyumu sabit tutunca sonuç etkisi kayboluyor. Bu klasik bir **karıştırıcı (confounder)** örneği; sunumda güzel bir "korelasyon ≠ nedensellik" anı.

**Doğal yanlışlama testi:** Sonuç maçtan sonra belli olur. Dolayısıyla maç ÖNCESİ penceresinde "kazandı" teriminin sıfır çıkması gerekir. Çıkmasaydı, modelde bir sızıntı ya da maç türü farkı olduğunu düşünürdük. Sıfır çıktı.

**Çoklu test:** 9 terim (3 pencere × kazandı/kaybetti/derbi) test ediliyor, o yüzden BH-FDR q değeri veriyoruz.

---

## E2. Mesafeye göre etki

**Soru:** Etki stadyumdan uzaklaştıkça nasıl azalıyor?

**Nasıl:**
1. Her hücrenin merkezini geohash'ten çözüyoruz (`geo_utils.decode`) ve stadyuma uzaklığı **haversine** formülüyle km olarak hesaplıyoruz. (Haversine: dünya küre kabul edilerek iki nokta arası en kısa mesafe.)
2. Halka 0, 1 ve 2'nin hepsini aynı modele koyuyoruz.
3. Üç farklı soru soruyoruz:
   - **(a) Eğim:** `MAÇ_w × uzaklık_km`. Katsayı "1 km uzaklaşınca etki kaç puan değişiyor". Her stadyumun kendi etkisi ayrı terimle tutuluyor, yani eğim stadyumların İÇİNDEKİ farktan geliyor.
   - **(b) Eğim + otoyol:** Uzak hücreler daha çok otoyol olabilir (otoyolda maç etkisi küçük). Bunu ayırmak için `MAÇ_w × otoyol` terimi ekliyoruz. Otoyol tanımı rehberdeki H6 ile aynı: gece 02-05 medyan hızı > 60 km/s.
   - **(c) Bantlar:** <1 km, 1-2 km, 2+ km. Eğimin düz bir çizgi olduğunu varsaymadan bakmak için. Otoyol hücreleri burada çıkarıldı.
   - **(d) Her hücre ayrı:** Harita için her hücrenin kendi etkisi.

**Okuma:** Eğim pozitifse "uzaklaştıkça düşüş küçülüyor" demek (çünkü etki negatif, sıfıra yaklaşıyor).

---

## E4. Seyirci sayısı (doz-etki)

**Veri (`collect_attendance.py`):**
- TFF maç sayfalarında seyirci sayısı yok. FBref bot koruması kullanıyor, Transfermarkt her sayfa için ayrı izin istiyor.
- İngilizce Wikipedia'daki kulüp sezon sayfalarında her maç kutusunda `attendance` alanı var. 5 sezon × Süper Lig'deki tüm kulüplerin sayfaları tarayıcıdan okundu (24.11.2026) ve ham tablo `data/external/attendance_wikipedia_2021_2025.csv` olarak kaydedildi. (Etkinlikler için de aynı yöntemi kullanmıştık.)
- Eşleştirme (stadyum, sezon, rakip) ile yapılıyor. Bir lig sezonunda her rakip bir kez gelir, anahtar tekildir. Takım isimleri TFF'de sponsorlu ("BITEXEN ANTALYASPOR"), Wikipedia'da sade ("Antalyaspor"); `club_key` fonksiyonu ikisini de "ANTALYA" gibi bir anahtara çeviriyor.
- **Kontrol:** Her eşleşmede Wikipedia skoru TFF skoruyla karşılaştırılıyor. Uyuşmayan yok; eşleşme doğru.
- 2020-21 sezonu seyircisiz: seyirci = 0.

**Analiz:**
- **(a) Stadyum içi eğim (asıl test):** `MAÇ_w × (seyirci / 10.000)` + `MAÇ_w × stadyum`. Stadyum terimi olduğu için eğim yalnızca **aynı stadyumun** kalabalık ve tenha maçlarının farkından geliyor. "Büyük stadyumda etki büyük" bilgisini dışarıda bırakıyor.
- **(b) Havuzlanmış eğim:** Stadyum terimi yok; stadyumlar arası farkı da kullanıyor. Betimleyici.
- **(c) Bantlar:** <10 bin, 10-30 bin, 30 bin+.

**Neden önemli?** "Doz arttıkça etki artıyor" ilişkisi (doz-etki, dose-response) nedenselliği destekleyen klasik ölçütlerden biri. Eğer yavaşlama maçtan değil de başka bir şeyden gelseydi, seyirci sayısıyla bu kadar düzenli artması beklenmezdi.

**Dikkat:** Seyirci sayısı rastgele değil. Önemli maçlar (derbi, şampiyonluk yarışı) hem kalabalık hem başka açılardan farklı olabilir. Bu yüzden "seyirci 10 bin artarsa trafik şu kadar yavaşlar" nedensel cümlesi yerine "seyirci sayısıyla güçlü ve düzenli bir ilişki var" demek doğru.

---

## E3. Permütasyon testi

**Soru:** Bulduğumuz etki şans eseri çıkabilir mi?

**Fikir:** Eğer maç gününün gerçekten bir etkisi yoksa, "hangi gün maç günü" etiketi önemsiz olmalı. O zaman etiketi rastgele değiştirirsek bulduğumuz büyüklükte etkiler de sık sık çıkmalı.

**Nasıl:**
1. Her maçın günleri: maç günü + kontrol günleri (medyan 5 gün).
2. Her permütasyonda her maç için bu günlerden birini rastgele "sahte maç günü" seçiyoruz.
3. M1'i (aynı sabit etkiler, aynı ağırlıklar, aynı kontrol değişkenleri) yeniden tahmin ediyoruz.
4. 2000 kez tekrarlıyoruz. Elimizde 2000 tane "şans etkisi" oluyor.
5. p = (1 + gerçek etki kadar uç çıkan permütasyon sayısı) / (1 + 2000).

**Hız için:** Sabit etkileri her seferinde baştan hesaplamamak için grup ortalamalarını `np.bincount` ile alıyoruz (`_group_demean`). Kontrol değişkenleri etikete bağlı olmadığı için bir kez hazırlanıyor. Kod gerçek etiketle çalıştırıldığında M1 ile birebir aynı katsayıyı veriyor (-4,7545 %): bu, uygulamanın doğru olduğunun kontrolü.

**Neden değerli?** Standart hatalar bazı varsayımlara dayanıyor (yeterince çok küme, kontrol günleri bağımsız vb.). Permütasyon testi bu varsayımlara ihtiyaç duymaz. Hakemler ve hocalar bu tür "varsayımsız" kontrolleri sever.

---

## Çalıştırma

```powershell
.\.venv\Scripts\python.exe src/collect_attendance.py   # seyirci tablosu (saniyeler)
.\.venv\Scripts\python.exe src/model_extensions.py     # dört analiz + rapor (birkaç dakika; çoğu permütasyon)
.\.venv\Scripts\python.exe src/report_extensions.py    # sadece rapor ve şekilleri yeniden yazmak için
```

Hızlı deneme: `python src/model_extensions.py --perms 200`.

## Sunumda sorulabilecek sorular

- *"Mesafe etkisi otoyollardan kaynaklanmıyor mu?"* Hayır: otoyol terimi eklenince eğim neredeyse aynı kalıyor (E2b).
- *"Seyirci etkisi sadece büyük stadyum etkisi değil mi?"* Hayır: stadyum içi modelde de eğim anlamlı (E4a).
- *"Kazanınca kutlama trafiği var mı?"* Stadyum sabit tutulunca yok. Ham farkın sebebi karıştırıcı (E1).
- *"Etki şans olabilir mi?"* 2000 rastgele etiketlemenin hiçbiri gerçek etkiye yaklaşmadı (E3).
