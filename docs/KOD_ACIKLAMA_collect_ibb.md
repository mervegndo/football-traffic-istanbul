# `src/collect_ibb.py` nasıl çalışıyor, neden böyle yazıldı

*07.11.2026 · Merve'nin sorumluluğundaki script. Emre de okusun: kontrol günleri ve testler bu çıktılara dayanıyor.*

## Tek cümlede
İBB'nin aylık trafik dosyalarını (her biri ~141 MB, ~1,7 milyon satır) **portaldan kendisi indirir**, sadece 5 stadyumun
çevresindeki hücreleri ayıklayıp küçük bir tabloya yazar, her ay için bir **kapsam raporu** çıkarır ve ham dosyanın
**doğrulanmış sıkıştırılmış yedeğini** alır.

## Akış
```
list      → portalda hangi aylar var? (indirme yok)
run       → her ay için: indir → ayıkla + kapsam raporu → .gz yedek al ve doğrula → açık CSV'yi sil
combine   → aylık parçaları tek tabloda birleştir
tzcheck   → bilinen bir maç akşamında saat dilimini kontrol et
```

---

## Bölüm bölüm

### 1. Yapılandırma (`STADIUMS`, `MAX_RING`, `RAW_COLS`)
- **`STADIUMS`**: 5 stadyumun enlem ve boylamı. Rehberdeki (PROJE_REHBERI bölüm 3) tabloyla **aynı** olmalı. Değişirse iki yerde de değişir.
- **`MAX_RING = 2`**: Stadyum hücresinin etrafında kaç halka alınacağı. 0 = stadyumun kendi hücresi, 1 = 8 komşusu, 2 = onların dışındaki 16 hücre.
  Toplam 25 hücre, yaklaşık 4,5 km × 3 km'lik bir alan.
- **`RAW_COLS`**: Ham dosyadan sadece işimize yarayan 6 sütun okunuyor. `LATITUDE` ve `LONGITUDE` okunmuyor, çünkü geohash zaten konumu veriyor. Okunan sütun azaldıkça okuma da hızlanıyor.

### 2. `build_cell_map()`: hangi hücre hangi stadyumun kaçıncı halkası?
- Her stadyumun koordinatı 6 karakterlik geohash'e çevriliyor (`encode`). Sonra `ring_cells` ile çevresindeki hücreler ve halka numaraları bulunuyor.
- **Neden "1,5 km yarıçap" değil de halka?** Veri zaten hücre hücre geliyor. Yarıçap kullansaydık bir hücrenin yarısı dairenin içinde kalınca
  onu alıp almayacağımıza keyfî karar vermemiz gerekirdi. Halka tanımı nettir ve tekrarlanabilir. H4'ü (etki uzaklıkla azalır mı) test etmek için de
  hazır bir "uzaklık" basamağı sağlıyor.
- **Ortak hücreler**: Beşiktaş ile Kasımpaşa birbirine yakın, halkaları 6 hücrede çakışıyor. Bu hücreler tabloda **iki satır** olarak duruyor:
  biri BJK'ya, biri KAS'a ait. Kural için PROJE_REHBERI bölüm 4'e bakın. Kural öneri durumunda, ikinizin de onaylaması gerekiyor.

### 3. `http_get()`: internetten nazikçe veri isteme
- İstek başarısız olursa 2, 4, 8, 16 saniye bekleyip tekrar deniyor. Buna *exponential backoff* deniyor.
- **Neden?** Gece boyu 61 dosya indirilecek. Tek bir internet kopması bütün işi durdurmasın. Sunucu "çok istek geldi" (HTTP 429) ya da
  "şu an meşgulüm" (5xx) derse de üstüne gitmemiş oluyoruz.
- `User-Agent` alanı isteği kimin yaptığını dürüstçe söylüyor (üniversite projesi).

### 4. `list_months()`: ay listesini elle yazmıyoruz
- İBB portalı **CKAN** adlı açık veri yazılımını kullanıyor. CKAN'ın bir API'si var: `package_show` veri setindeki bütün dosyaların listesini JSON olarak veriyor.
  Script dosya adlarındaki `YYYYMM` kalıbını okuyup `{ay: indirme linki}` sözlüğü kuruyor.
- **Neden?** Eski script'te 18 ayın kimliği elle yazılmıştı ve 2020–2023 yoktu. API ile 61 ayın hepsi otomatik geliyor, yeni ay eklenirse o da görünüyor.
- **Yedek plan**: API çalışmazsa eski elle yazılmış listeye (2023-08 → 2025-01) düşüyor ve bunu ekrana yazıyor.

### 5. `download()`: yarım dosya tam dosya sanılmasın
- Dosya önce `.part` uzantısıyla iniyor. İndirme tamamen bitince asıl adına çevriliyor.
- **Neden?** İndirme yarıda kesilirse diskte yarım bir `traffic_density_202104.csv` kalmaz. Script de onu tam dosya sanıp işlemez.

### 6. `backup_and_verify()`: yedeğin gerçekten sağlam olduğunu kanıtlamak
- Ham CSV `gzip` ile sıkıştırılıyor. Testte 141 MB → 23 MB oldu, 61 ayın toplamı ~1,4 GB tutar.
- **SHA-256** bir dosyanın "parmak izi"dir. Tek bir bayt değişse parmak izi tamamen değişir.
  Script iki parmak izi alıyor: biri sıkıştırırken orijinal dosyadan, diğeri yedeği **geri açarak**. İkisi aynıysa yedek birebir sağlamdır.
- Sonuç `data/raw/ibb_backup/manifest.jsonl` dosyasına yazılıyor. Böylece hangi dosyanın ne zaman ve hangi parmak iziyle yedeklendiği kayıt altında kalıyor.
  Bu, raporda "veri bütünlüğünü nasıl sağladınız" sorusunun cevabı.
- Açık CSV ancak bundan sonra siliniyor. Bilgisayarında ham veri yine duruyor, sadece `.gz` hâlinde. Bu, kararlardaki "ham veri indirenin bilgisayarında + Drive'da yedek" kuralına uyuyor.
  `--keep-raw` verilirse açık CSV de silinmez.

### 7. `process_month()`: asıl iş
1. **Başlık kontrolü**: Önce ilk satır okunuyor. Ayraç `,` mi `;` mi, sütun adları büyük harf mi küçük harf mi bakılıyor.
   Eski yıllarda format farklıysa eşleniyor. Beklenen sütun yoksa açık bir hata mesajı veriliyor.
2. **Parça parça okuma (`chunksize=500_000`)**: 1,7 milyon satırı tek seferde belleğe almak yerine 500 binlik parçalarla okunuyor. Böylece
   bilgisayarın belleği (RAM) dolmuyor. Her parçada:
   - tarih metni gerçek zamana çevriliyor (`to_datetime`);
   - **şehir geneli saatlik özet** çıkarılıyor (o saatte kaç hücre veri vermiş, ortalama hız, toplam araç). Bu özet iki işe yarıyor:
     (a) eksik saatleri bulmak için, (b) saat dilimi kontrolü için, çünkü akşam trafiğinin yerel saatle 17–19 civarında olması beklenir.
     İleride regresyonda "o gün şehir genelinde trafik nasıldı" kontrolü olarak da kullanılabilir;
   - sadece stadyum halkalarındaki hücreler ayıklanıyor (`isin(wanted)`). 1,7 milyon satırdan ayda yaklaşık 70 bin satır kalıyor.
3. **Tekrar eden satırlar**: Aynı hücre, aynı saat için iki satır varsa biri atılıyor. Kaç tane atıldığı rapora yazılıyor. Kalite kontrol bunu istiyor.
4. **Çıktılar** `parquet` formatında yazılıyor. Parquet CSV'den çok daha küçük ve hızlı, sütun tiplerini de koruyor (tarih tarih olarak kalıyor).
5. **Kapsam raporu (`coverage_YYYYMM.json`)** şunları içeriyor:
   - ayda olması gereken saat sayısı ve kaç saatin gerçekten olduğu;
   - eksik **tam günler** ve **kısmi günler** (kaç saati eksik);
   - hızı 0 ya da 200 km/s ve üstü olan şüpheli satırlar;
   - her stadyum için kendi hücresi veride var mı, her halkada beklenen hücrelerin kaçı gelmiş, hücre başına kaç saat veri var;
   - hafta içi en yoğun ve en yavaş saatler (saat dilimi kontrolü).

   **Neden önemli?** Kontrol günü kuralında "veri kapsamı %80'in altındaysa o günü çıkar" diyoruz. Hangi maçı neden çıkardığımızı raporda
   sayılarla göstermemiz gerekiyor.

### 8. `run_one()` ve `finish_raw()`: kaldığı yerden devam
- Bir ayın `coverage_YYYYMM.json` dosyası varsa o ay "zaten işlenmiş" sayılıp atlanıyor. Gece elektrik ya da internet giderse **aynı komutu tekrar
  çalıştırmak yeterli**, script kaldığı yerden devam ediyor.
- Bir ay bozuk çıkarsa (ör. format farklı) script durmuyor. Hatayı `data/interim/ibb/errors.log` dosyasına yazıp sonraki aya geçiyor, en sonda
  hangi ayların hata verdiğini söylüyor.
- `--force` ile yeniden işlemede ham CSV yoksa **doğrulanmış .gz yedekten** okuyor. Yani ileride halka sayısını değiştirmek istersek 8 GB'ı
  tekrar indirmemiz gerekmiyor.

### 9. `combine`
Aylık parçaları üç dosyada birleştiriyor: `data/interim/traffic_cells.parquet` (asıl tablo), `citywide_hourly.parquet` ve
`ibb_coverage.csv` (her ay için bir satır, rapordaki kapsam tablosunun kaynağı).

### 10. `tzcheck`: saat dilimini nasıl kanıtladık
- Mantık: Maç akşamı stadyum çevresinde trafik yavaşlamalı. Script maç günündeki saatlik hızı, **aynı ayın aynı hafta günlerinin**
  (ör. diğer pazarların) medyanıyla karşılaştırıyor ve farkı `rel_hour` ile gösteriyor.
- İstanbul UTC+3'te. Eğer İBB saatleri UTC olsaydı, 19:00'daki bir maçın etkisi tabloda **16:00** civarında görünürdü.
  Yani düşüş 3 saat erken kayardı.
- Sonuç: Düşüşler maç saatine hizalı çıktı. Yani **İBB saatleri yerel saat**.

---

## Test sonuçları (Ekim 2023 + Ocak 2025, senin bilgisayarındaki 2 dosya)

| | Ekim 2023 | Ocak 2025 |
|---|---|---|
| Satır | 1.558.411 | 1.763.963 |
| Saat (var/olması gereken) | 663/744 | 744/744 |
| Eksik tam gün | 2, 5, 14 Ekim | yok |
| Hafta içi en yavaş saatler (şehir) | 17–19 | 17–19 |

**Halka kapsamı** (kendi hücresi / halka 1 / halka 2, gelen/beklenen):

| Stadyum | Halka 0 | Halka 1 | Halka 2 | Not |
|---|---|---|---|---|
| FB | 1/1 | 8/8 | 14/16 | |
| BJK | **0/1** | 6/8 | 15/16 | kendi hücresi veride yok, halka 1–2 kullanılacak |
| GS | 1/1 | 7/8 | 14/16 | otoyol ağırlıklı (~44 km/s) |
| IBFK | 1/1 | 5/8 | 10/16 | otoyol ağırlıklı (~72 km/s), en az hücre |
| KAS | 1/1 | 8/8 | 12/16 | BJK ile 6 ortak hücre |

**Saat dilimi kontrolü** (halka 0–1 hızı, aynı ayın aynı hafta günü medyanına göre fark):

| Maç | Başlama | En büyük düşüş |
|---|---|---|
| Fenerbahçe, 22.10.2023 | 19:00 | **−36,6%** (rel +2), maç öncesi −20/−23% |
| Galatasaray–Beşiktaş, 21.10.2023 | 19:00 | **−42,7%** (rel +2), −31,8% (rel +3) |
| Fenerbahçe, 26.01.2025 | 19:00 | **−23,8%** (rel +2) |
| Galatasaray, 25.01.2025 | 19:00 | **−29,4%** (rel +2), −31,0% (rel +3) |
| Beşiktaş, 18.01.2025 | 19:00 | −21,9% (rel −1), −25% (rel +3) |
| Beşiktaş, 30.10.2023 | 20:00 | −10/−15% |
| Kasımpaşa, 27.10.2023 ve 27.01.2025 | 20:00 | belirgin etki yok |

**Dikkat:**
1. Bu maçların saatlerini bir web özetinden aldım. Emre'nin fikstür script'i gerçek saatleri üretince bu tablo **tekrar** kontrol edilmeli.
2. Bu tablo sadece saat dilimini doğrulamak için. **Sonuç değil.** Kontrol günü kuralı ve istatistik testi yapılmadan "maçlar hızı %36 düşürüyor" denemez.
3. Kasımpaşa'da etkinin zayıf olması ilginç bir bulgu adayı (küçük stadyum, ~14 bin kişi). Faz 2'deki seyirci sayısı analizinde ve H6 yorumunda (KAS şehir içinde ama etkisi zayıf) kullanılabilir.
4. 2020–2022 dosyaları inince her yıldan bir ayda aynı kontrolü tekrar yapacağız. Eski yıllarda saat formatı farklı olabilir.

## Kendini test et (sunumda sorulabilir)
- Ham CSV'yi neden hemen silmiyoruz da önce yedeği açıp parmak izini tekrar alıyoruz?
- Beşiktaş'ın kendi hücresi veride yok. Bu, BJK sonuçlarını nasıl etkiler? (İpucu: etki en güçlü stadyumun dibinde.)
- İBB saatleri UTC olsaydı tzcheck tablosu nasıl görünürdü?
- Neden 1,7 milyon satırı tek seferde okumuyoruz?
