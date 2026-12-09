"""Henter alle datakilder til How Lucky Are You? ind i raw/.

Koer: python fetch_sources.py            (alt)
      python fetch_sources.py --skip wid wiki   (spring tunge kilder over og brug cachen)
Hver kilde logges med OK / FEJL / CACHE i raw/fetch_log.json.
"""
import os, sys, json, time, csv, io, re, urllib.request, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.environ.get("HLAY_RAW", os.path.join(HERE, "raw")) + "/"
UA = {"User-Agent": "HowLuckyAreYou-data-pipeline/1.0 (non-commercial; contact via project site)"}
LOG = {}

def get(url, dest=None, tries=3, timeout=180):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = r.read()
            if dest:
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                open(dest, "wb").write(data)
            return data
        except Exception as e:
            err = e; time.sleep(4 * (i + 1))
    raise RuntimeError(f"{url}: {err}")

def step(name, fn, cached_path=None):
    t = time.time()
    try:
        fn(); LOG[name] = {"status": "OK", "sec": round(time.time() - t, 1)}
    except Exception as e:
        ok = cached_path and os.path.exists(cached_path)
        LOG[name] = {"status": "CACHE" if ok else "FEJL", "error": str(e)[:300]}
    print(f"{LOG[name]['status']:6} {name}", LOG[name].get("error", ""), flush=True)

# ---------- Our World in Data (udtraek af FN, WHO, Verdensbanken m.fl.) ----------
OWID = ["population", "gdp-per-capita-worldbank", "life-expectancy", "life-expectancy-of-women-vs-life-expectancy-of-men",
        "life-expectancy-at-different-ages", "universal-health-coverage-index", "homicide-rate-unodc", "death-rate-in-armed-conflicts",
        "expected-years-of-schooling", "learning-adjusted-years-of-school-lays", "share-covered-by-one-social-protection-benefit",
        "women-business-and-the-law-index", "child-mortality", "proportion-using-safely-managed-drinking-water",
        "share-of-the-population-with-access-to-electricity", "prevalence-of-undernourishment", "share-of-individuals-using-the-internet",
        "pm25-air-pollution", "happiness-cantril-ladder", "human-development-index"]
def fetch_owid():
    for s in OWID:
        get(f"https://ourworldindata.org/grapher/{s}.csv?v=1&csvType=full&useColumnShortNames=true", R + f"owid/{s}.csv")
        time.sleep(0.3)

# ---------- Verdensbanken API ----------
WB = ["SH.MMR.LEVE", "SL.UEM.TOTL.ZS", "SL.EMP.VULN.ZS", "EG.ELC.ACCS.UR.ZS", "EG.ELC.ACCS.RU.ZS", "SH.H2O.SMDW.UR.ZS",
      "SH.H2O.SMDW.RU.ZS", "SP.URB.TOTL.IN.ZS", "PA.NUS.PRVT.PP"] + [f"PRJ.ATT.25UP.{k}.MF" for k in ["NED", "S1", "1", "2", "3", "4"]]
def fetch_wb():
    for ind in WB:
        get(f"https://api.worldbank.org/v2/country/all/indicator/{ind}?format=json&per_page=20000&date=2015:2030", R + f"wb/{ind}.json")
    # politisk stabilitet ligger i WGI-kilden (source 3)
    get("https://api.worldbank.org/v2/country/all/indicator/GOV_WGI_PV.EST?source=3&format=json&per_page=20000&date=2018:2030", R + "wb/PV.EST.json")

def fetch_pip():
    get("https://api.worldbank.org/pip/v1/pip?country=all&year=all&fill_gaps=false&format=csv", R + "pip_all.csv")

def fetch_gdim():
    get("https://datacatalogfiles.worldbank.org/ddh-published/0066878/DR0095414/IGE_Munoz_VanderWeide_June2025.dta", R + "gdim_income.dta")

def fetch_spid():
    import pandas as pd
    base = "https://datacatalogfiles.worldbank.org/ddh-published/0064796/"
    get(base + "DR0092191/AM26%20-%20SPID%20data.xlsx", R + "spid/spid.xlsx")
    get(base + "DR0092190/AM26%20-%20Subnational%20MPM.xlsx", R + "spid/mpm.xlsx")
    pd.read_excel(R + "spid/spid.xlsx", sheet_name="Data").to_pickle(R + "spid/spid.pkl")
    pd.read_excel(R + "spid/mpm.xlsx", sheet_name="Data").to_pickle(R + "spid/mpm.pkl")

def fetch_vdem():
    get("https://raw.githubusercontent.com/vdeminstitute/vdemdata/master/data/vdem.RData", R + "vdem.RData")

def fetch_wid():
    from remotezip import RemoteZip
    z = RemoteZip("https://wid.world/bulk_download/wid_all_data.zip")
    names = [n for n in z.namelist() if re.fullmatch(r"WID_data_[A-Z]{2}\.csv", n)]
    keep = {"sptinc992j", "sdiinc992j", "shweal992j", "anninc992i", "anweal992i", "xlcusp999i", "npopul992i"}
    tmp = R + "wid_filtered.tmp"
    with open(tmp, "w", newline="") as out:
        w = csv.writer(out); w.writerow(["country", "variable", "percentile", "year", "value"])
        for n in names:
            with z.open(n) as f:
                rd = csv.reader(io.TextIOWrapper(f, encoding="utf-8"), delimiter=";"); next(rd)
                for row in rd:
                    if row[1] in keep and int(row[3]) >= 2015:
                        w.writerow(row[:5])
    os.replace(tmp, R + "wid_filtered.csv")

def fetch_mledoze():
    get("https://raw.githubusercontent.com/mledoze/countries/master/countries.json", R + "wiki/countries_mledoze.json")

def fetch_wiki():
    import subprocess
    subprocess.run([sys.executable, os.path.join(HERE, "wiki_visa.py")], check=True)

INFORM_URLS = []   # tilfoej et direkte link, hvis INFORM faar et stabilt download-link
def fetch_inform():
    """INFORM-siden afviser ofte automatiske hentninger. Laeg den nyeste Excel-fil i raw/inform/ i saa fald."""
    import glob, openpyxl
    for u in INFORM_URLS:
        try: get(u, R + "inform/INFORM_latest.xlsx"); break
        except Exception: pass
    files = sorted(glob.glob(R + "inform/*.xlsx"), key=os.path.getmtime)
    if not files:
        raise RuntimeError("Ingen INFORM-fil. Hent 'INFORM Risk Index' (xlsx) fra drmkc.jrc.ec.europa.eu/inform-index og laeg den i raw/inform/")
    wb = openpyxl.load_workbook(files[-1], read_only=True, data_only=True)
    ws = wb[[s for s in wb.sheetnames if s.startswith("INFORM Risk")][0]]
    rows = list(ws.iter_rows(values_only=True)); hdr = rows[1]; i3 = hdr.index("ISO3"); iN = hdr.index("Natural")
    with open(R + "inform.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["iso3", "hazard"])
        for r in rows[3:]:
            if isinstance(r[i3], str) and len(r[i3]) == 3 and r[iN] not in (None, ""):
                try: w.writerow([r[i3], float(r[iN])])
                except ValueError: pass
    LOG["inform_file"] = os.path.basename(files[-1])

STEPS = [("owid", fetch_owid, R + "owid/population.csv"), ("worldbank", fetch_wb, R + "wb/PV.EST.json"),
         ("pip", fetch_pip, R + "pip_all.csv"), ("gdim", fetch_gdim, R + "gdim_income.dta"), ("spid", fetch_spid, R + "spid/spid.pkl"),
         ("vdem", fetch_vdem, R + "vdem.RData"), ("wid", fetch_wid, R + "wid_filtered.csv"), ("mledoze", fetch_mledoze, R + "wiki/countries_mledoze.json"),
         ("wiki", fetch_wiki, R + "wiki/wiki_visa.json"), ("inform", fetch_inform, R + "inform.csv")]

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--skip", nargs="*", default=[]); ap.add_argument("--only", nargs="*", default=[])
    a = ap.parse_args()
    os.makedirs(R, exist_ok=True)
    for name, fn, cache in STEPS:
        if a.only and name not in a.only: continue
        if name in a.skip:
            LOG[name] = {"status": "CACHE" if os.path.exists(cache) else "FEJL", "error": "sprunget over"}; print("SKIP  ", name); continue
        step(name, fn, cache)
    LOG["_time"] = time.strftime("%Y-%m-%d %H:%M")
    json.dump(LOG, open(R + "fetch_log.json", "w"), indent=1, ensure_ascii=False)
    bad = [k for k, v in LOG.items() if isinstance(v, dict) and v.get("status") == "FEJL"]
    sys.exit(1 if bad else 0)
