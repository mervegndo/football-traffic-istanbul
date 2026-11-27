"""
run_all.py - Bütün analiz zincirini doğru sırayla, tek komutla yeniden çalıştırır.

Çalıştırma (proje kökünden, .venv aktifken):
    python src/run_all.py             # 1. adımdan sona kadar
    python src/run_all.py --list      # adımları listeler, hiçbir şey çalıştırmaz
    python src/run_all.py --from 9    # bir adım hata verirse, düzelttikten sonra oradan devam
    python src/run_all.py --only 12   # tek bir adım

Neden?
  27.11.2026'da Beşiktaş stadyumunun koordinatı düzeltildi (bkz. collect_ibb.py). Stadyum çevresindeki
  hücreler değiştiği için hücre panelinden başlayarak her şeyin yeniden hesaplanması gerekiyor. Adımları
  elle tek tek çalıştırmak yerine bu dosya README'deki sırayı izler, her adımın süresini yazar ve bir adım
  hata verirse durur (sonraki adımlar eski girdilerle çalışıp yanıltıcı sonuç üretmesin diye).

Hangi adımlar YOK ve neden?
  - collect_fixtures, collect_calendar, collect_calendar_faz2, collect_events, collect_attendance:
    maç listesi, takvim, etkinlikler ve seyirci sayıları hücrelere bağlı değil; değişmiyorlar.
  - collect_uym, collect_rail: İBB'den yeniden indirir; analiz data/external altındaki sabit dosyaları
    (anlık görüntü) okur. İstenirse elle çalıştırılır, sadece farkı gösterir.
  - collect_weather: Open-Meteo verisi 9-25 km çözünürlükte; Beşiktaş noktası 1,1 km kaydı, aynı ızgara
    hücresinde kalıyor. Yeniden indirmek ise diğer stadyumların hava verisini de (sağlayıcı tarafındaki
    güncellemeler yüzünden) değiştirebilir ve önce/sonra karşılaştırmasını bulandırır. İstenirse
    --with-weather ile eklenir.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable

# (kısa ad, komut argümanları, tahmini süre, ne üretir)
STEPS = [
    ("İBB hücrelerini yeniden süz", ["src/collect_ibb.py", "run", "--force"], "15-40 dk",
     "data/interim/ibb/*: doğrulanmış .gz yedeklerinden okur, internetten ham veri indirmez"),
    ("Aylık dosyaları birleştir", ["src/collect_ibb.py", "combine"], "1-2 dk",
     "traffic_cells.parquet, citywide_hourly.parquet, ibb_coverage.csv"),
    ("Sabit hücre paneli", ["src/build_dataset.py", "panel"], "1-2 dk", "cell_panel.csv, stadium_hourly.parquet"),
    ("Kontrol günleri (±4 hafta)", ["src/control_days.py"], "<1 dk", "control_days.csv, control_days_audit.csv"),
    ("Kontrol günleri (±2 hafta)", ["src/control_days.py", "--weeks", "2"], "<1 dk", "control_days_2weeks.csv"),
    ("Analiz veri seti", ["src/build_dataset.py", "merge"], "1-3 dk", "analysis_dataset.parquet"),
    ("Maç pencereleri ve etkiler", ["src/build_dataset.py", "events"], "1-3 dk", "match_effects*.csv"),
    ("Faz 1 H1 testleri", ["src/analyze_h1.py"], "2-5 dk", "h1_*.csv, placebo_*.csv, H1_ANALIZ_RAPORU.md"),
    ("Faz 1 keşifsel testler", ["src/analyze_exploratory.py"], "<1 dk", "exploratory_*.csv"),
    ("Faz 1 şekilleri", ["src/make_figures.py"], "<1 dk", "fig1..fig6, descriptive_*.csv"),
    ("H1 regresyonu (M1)", ["src/model_h1.py"], "5-15 dk", "model_h1_*.csv, MODEL_H1_RAPORU.md"),
    ("Ekler: mesafe, seyirci, sonuç, permütasyon", ["src/model_extensions.py"], "5-15 dk",
     "ext_*.csv, EXTENSIONS_RAPORU.md"),
    ("LightGBM tahmini + SHAP", ["src/ml_predict.py"], "3-8 dk", "ml_*.csv, ML_RAPORU.md"),
    ("Ridge / Random Forest / LightGBM", ["src/ml_compare.py"], "3-5 dk", "ml_compare_*.csv, ML_KARSILASTIRMA.md"),
    ("Anormal yavaşlama sınıflandırması", ["src/ml_classify.py"], "5-20 dk",
     "ml_class_*.csv, ML_SINIFLANDIRMA.md"),
    ("Ayar araması", ["src/ml_tune.py"], "10-20 dk", "ml_tune_*.csv, ML_AYAR_ARAMASI.md"),
    ("Araç sayısı modeli", ["src/model_vehicles.py"], "1-3 dk", "model_vehicles_*.csv, ARAC_SAYISI_RAPORU.md"),
    ("Konser eki", ["src/model_concerts.py"], "10-30 dk", "konser_*.csv, KONSER_RAPORU.md"),
    ("Yol kapama eki (İBB UYM)", ["src/model_closures.py"], "1-3 dk", "kapama_*.csv, KAPAMA_RAPORU.md"),
    ("Raylı sistem eki (İBB istasyon yolcu)", ["src/model_rail.py"], "<1 dk", "rail_*.csv, RAYLI_RAPORU.md"),
    ("Yöntem karşılaştırması (kontrol günü / M1 / ML)", ["src/model_triangulation.py"], "1-3 dk",
     "triang_*.csv, YONTEM_KARSILASTIRMA.md"),
    ("Maç profili kümeleme", ["src/ml_cluster.py"], "1-3 dk", "kume_*.csv, ML_KUMELEME.md"),
    ("Conformal tahmin aralıkları", ["src/ml_conformal.py"], "<1 dk", "conformal_*.csv, CONFORMAL_ARALIKLAR.md"),
    ("Güç analizi (KAS, IBFK)", ["src/model_power.py"], "<1 dk", "guc_*.csv, GUC_ANALIZI.md"),
    ("Etkileşimli pano", ["src/make_dashboard.py"], "<1 dk", "reports/dashboard/index.html"),
    ("Otomatik testler", ["-m", "unittest", "discover", "-s", "tests"], "<1 dk", "hepsi OK olmalı"),
]
WEATHER = ("Hava durumu (isteğe bağlı)", ["src/collect_weather.py"], "1-3 dk", "weather_hourly.csv")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--from", dest="start", type=int, default=1, help="bu adımdan başla (1'den sayılır)")
    ap.add_argument("--only", type=int, help="sadece bu adımı çalıştır")
    ap.add_argument("--list", action="store_true", help="adımları listele ve çık")
    ap.add_argument("--with-weather", action="store_true", help="hava verisini de yeniden indir (3. adımdan sonra)")
    args = ap.parse_args()

    steps = list(STEPS)
    if args.with_weather:
        steps.insert(3, WEATHER)
    if args.list:
        for i, (name, cmd, dur, out) in enumerate(steps, 1):
            print(f"{i:>2}. {name:<45} ({dur})  python {' '.join(cmd)}\n    -> {out}")
        return
    chosen = [args.only] if args.only else list(range(args.start, len(steps) + 1))
    if any(i < 1 or i > len(steps) for i in chosen):
        sys.exit(f"Adım numarası 1 ile {len(steps)} arasında olmalı (--list ile bakın).")

    t_all = time.time()
    done = []
    for i in chosen:
        name, cmd, dur, _ = steps[i - 1]
        print(f"\n{'=' * 78}\n[{i}/{len(steps)}] {name}  (tahmini {dur})\n    python {' '.join(cmd)}\n{'=' * 78}",
              flush=True)
        t0 = time.time()
        rc = subprocess.call([PY, *cmd], cwd=ROOT)
        mins = (time.time() - t0) / 60
        if rc != 0:
            print(f"\n!! {i}. adım hata verdi (çıkış kodu {rc}, {mins:.1f} dk). Durdum.\n"
                  f"   Hatayı düzeltip şununla devam edin:  python src/run_all.py --from {i}")
            sys.exit(rc)
        done.append((i, name, mins))
        print(f"--> {i}. adım bitti ({mins:.1f} dk)", flush=True)

    print(f"\n{'=' * 78}\nHepsi bitti ({(time.time() - t_all) / 60:.0f} dk).")
    for i, name, mins in done:
        print(f"  {i:>2}. {name:<45} {mins:6.1f} dk")


if __name__ == "__main__":
    main()
