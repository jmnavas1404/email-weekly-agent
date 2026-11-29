"""Copia el último informe de cada agente a site/reports/ y escribe meta.json.
NO ejecuta los agentes: solo toma lo ya publicado (published/latest.html).

Uso:  python scripts/build_site.py [--email DIR] [--investment DIR] [--jobs DIR]
Por defecto busca los repos hermanos junto a este.
"""
import argparse, json, shutil, datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "site" / "reports"
CANDIDATES = ("published/latest.html", "reports/report.html", "report.html")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--email", default=str(ROOT))
    ap.add_argument("--investment", default=str(ROOT.parent / "investment-research-agent"))
    ap.add_argument("--jobs", default=str(ROOT.parent / "searching-work-agent"))
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    meta_path = OUT / "meta.json"
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
    for key, folder in (("email", a.email), ("investment", a.investment), ("jobs", a.jobs)):
        src = next((Path(folder) / c for c in CANDIDATES if (Path(folder) / c).is_file()), None)
        if not src:
            print(f"⚠️  {key}: sin informe publicado en {folder}; se conserva el anterior")
            continue
        shutil.copyfile(src, OUT / f"{key}.html")
        meta[key] = {"updated_at": dt.datetime.fromtimestamp(src.stat().st_mtime, dt.timezone.utc).isoformat(),
                     "source": str(src.relative_to(folder))}
        print(f"✅ {key}: {src}")
    meta["built_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
    meta_path.write_text(json.dumps(meta, indent=2))

if __name__ == "__main__":
    main()
