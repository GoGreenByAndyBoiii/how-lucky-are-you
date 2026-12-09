"""Opdaterer alle data til How Lucky Are You? i én koersel.

    python run_all.py                  # hent alt, byg, kontroller
    python run_all.py --skip wid wiki  # brug cache for tunge kilder
    python run_all.py --no-fetch       # byg kun ud fra det, der allerede er hentet

Resultat: out/data.json (til siden) og out/report.md (hvad der skete).
data.json skiftes kun ud, hvis kontrollen ikke finder alvorlige fejl.
"""
import os, sys, subprocess, shutil, argparse, time, json
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("HLAY_OUT", os.path.join(HERE, "out")) + "/"
PY = sys.executable

def run(args, label):
    print(f"\n=== {label} ===", flush=True)
    return subprocess.run([PY, *args], cwd=HERE).returncode

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--skip", nargs="*", default=[]); ap.add_argument("--no-fetch", action="store_true")
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    if not a.no_fetch:
        rc = run(["fetch_sources.py", "--skip", *a.skip], "1/3 Henter kilder")
        if rc: print("Nogle kilder fejlede. Fortsaetter med cache, hvor det findes (se raw/fetch_log.json).")
    live = OUT + "data.json"
    if os.path.exists(live): shutil.copy(live, OUT + "data_previous.json")
    os.environ["HLAY_BUILD"] = "1"
    rc = run(["export_web.py"], "2/3 Bygger model og data.json")
    if rc:
        print("Bygning fejlede. Den gamle data.json er bevaret.")
        if os.path.exists(OUT + "data_previous.json"): shutil.copy(OUT + "data_previous.json", live)
        sys.exit(1)
    rc = run(["check.py"], "3/3 Kontrollerer")
    if rc:
        print("\nKontrollen fandt alvorlige fejl. Den nye fil ligger som out/data_failed.json, og den gamle er sat tilbage.")
        shutil.copy(live, OUT + "data_failed.json")
        if os.path.exists(OUT + "data_previous.json"): shutil.copy(OUT + "data_previous.json", live)
        sys.exit(1)
    print(f"\nFaerdig {time.strftime('%Y-%m-%d %H:%M')}. Upload out/data.json til siden. Se out/report.md.")
