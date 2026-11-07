# The Impact of Football Matches on Local Traffic Patterns in Istanbul

Ders projesi (2 kişi). Ortak kurallar, şemalar ve iş bölümü için: [PROJE_REHBERI.md](PROJE_REHBERI.md).

## Kurulum
```bash
git clone <repo-url>
cd football-traffic-istanbul
python -m venv .venv
# Windows: .venv\Scripts\activate    |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```
VS Code'da notebook açarken sağ üstten kernel olarak `.venv` seçin.

## Veri
Veri dosyaları GitHub'da değil, ortak Google Drive klasöründe. İndirip `data/` altına aynı klasör yapısıyla koyun:
- `data/raw/ibb/` : İBB aylık saatlik trafik CSV'leri
- `data/interim/` : filtrelenmiş/ara tablolar
- `data/processed/` : analiz veri seti

## Notebook sırası
`notebooks/` içindeki dosyalar numara sırasıyla çalıştırılır (01 → 08). Her notebook girdisini ve çıktısını en üstte yazar.

## Veri kaynakları
- İBB Saatlik Trafik Yoğunluk Veri Seti (data.ibb.gov.tr)
- Maç fikstürleri: TFF, FBref (çapraz kontrol)
- Open-Meteo Historical Weather API
- Türkiye resmi tatilleri: `holidays` Python paketi, MEB takvimi

## AI kullanımı
Bu projede Claude ve ChatGPT kullanılmıştır. Ayrıntılar: [docs/AI_USAGE.md](docs/AI_USAGE.md).
