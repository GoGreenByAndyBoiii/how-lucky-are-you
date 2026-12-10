"""Eksporterer v0.2-modellen til data.json til web-prototypen."""
import json, numpy as np, pandas as pd
from babel import Locale
from babel.numbers import get_territory_currencies
import pycountry, sys
sys.argv = ["x"]
import os
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "model.py")).read().split("if __name__")[0])

da = Locale("da"); en = Locale("en")
ppp = wb("PA.NUS.PRVT.PP")
# Lande uden PPP-faktor hos Verdensbanken: (faktor, valuta). Faktor = prisniveau (nominelt BNP / PPP-BNP, IMF 2025)
# gange kurs. Venezuela, Yemen, Cuba og Nordkorea spoerges i USD (hoej inflation / dollariseret).
PPP_FALLBACK = {"TWN": (14.6, "TWD"), "VEN": (0.4, "USD"), "YEM": (0.26, "USD"), "CUB": (0.4, "USD"), "PRK": (0.4, "USD")}
for _c, (_f, _cur) in PPP_FALLBACK.items():
    if _c not in ppp.index:
        ppp[_c] = _f
US_INFL = 1.21   # amerikansk prisudvikling 2021 -> 2026 (CPI 2024/2021 = 1,16, plus ca. 2,5 %/aar)

def r3(x):
    return float(f"{x:.3g}")

# by/land: placering af by- og landgennemsnit i landets samlede fordeling (Verdensbanken PIP)
pa = pd.read_csv(R + "pip_all.csv")
pa = pa.dropna(subset=["mean"])
UR = {}
for c, g in pa.groupby("country_code"):
    g = g.pivot_table(index="reporting_year", columns="reporting_level", values="mean")
    if not {"urban", "rural"} <= set(g.columns) or c not in INC:
        continue
    g = g.dropna(subset=["urban", "rural"])
    if g.empty: continue
    row = g.iloc[-1]
    nat = row.get("national") if "national" in g.columns and pd.notna(row.get("national")) else None
    if nat is None:
        u = ind.at[c, "urban"] / 100 if pd.notna(ind.at[c, "urban"]) else .5
        nat = u * row["urban"] + (1 - u) * row["rural"]
    arr = INC[c]; m = arr.mean()
    def pct_of(v):
        return float(np.interp(np.log(v), np.log(arr), np.arange(1, 101)))
    base = pct_of(m)   # gennemsnittet ligger over medianen; flyt kun forskellen
    UR[c] = (round(float(np.clip(50 + pct_of(m * row["urban"] / nat) - base, 5, 95)), 1),
             round(float(np.clip(50 + pct_of(m * row["rural"] / nat) - base, 5, 95)), 1))
RAWCOLS = {"le": 1, "uhc": 0, "homicide": 1, "conflict": 1, "stability": 2, "socprot": 0, "water": 0, "elec": 0, "hunger": 1,
           "internet": 0, "libdem": 2, "rule": 2, "corr": 2, "wbl": 0, "eys": 1, "lays": 1, "unemp": 1, "vuln": 0, "ige": 2,
           "childmort": 1, "matleave": 0, "pm25": 1, "visa": 0, "happy": 1, "water_u": 0, "water_r": 0, "elec_u": 0, "elec_r": 0, "urban": 0}
if HAS_KLIMA: RAWCOLS["hazard"] = 1
# ---------- regioner (Verdensbanken SPID + subnational MPM, CC BY 4.0) ----------
import re as _re
spid = pd.read_pickle(R + "spid/spid.pkl"); mpm = pd.read_pickle(R + "spid/mpm.pkl")
BYV = ["subnatid1", "subnatid", "subnatidsurvey", "region_c", "subnatid2"]
sp = spid[(spid.data == "ALL") & (spid.byvar.isin(BYV)) & spid.mean2021.notna()]
pipn = pd.read_csv(R + "pip_all.csv"); pipn = pipn[pipn.reporting_level == "national"]
BAS_PARTS = [("water", True, .25), ("elec", True, .25), ("hunger", False, .25), ("internet", True, .25)]
UDD_PARTS = [("eys", True, .5), ("lays", True, .5)]
def area_with(parts, c, over):
    base = sum(w * sc(col, hb) for col, hb, w in parts)
    raw = 0
    for col, hb, w in parts:
        v = ind[col].values * (1 if hb else -1)
        x = over.get(col, ind.at[c, col]) * (1 if hb else -1)
        raw += w * float(wpct(v, cw, np.array([x]))[0])
    return float(wpct(base.values, cw, np.array([raw]))[0])
def clean(nm):
    nm = _re.sub(r"^\s*\d+\s*[-–.:]?\s*", "", str(nm)).strip()
    if nm.isupper() and len(nm) > 3: nm = nm.title()
    return nm[:1].upper() + nm[1:] if nm else nm
REG = {}
for c, g in sp.groupby("code"):
    if c not in INC or c not in ind.index: continue
    best = None
    for byv in BYV:
        h = g[g.byvar == byv]
        if h.empty: continue
        yr = h.year.max(); h = h[h.year == yr]
        if not 3 <= len(h) <= 60: continue
        if best is None or yr > best[0]: best = (yr, byv, h)
    if best is None: continue
    yr, byv, h = best
    if yr < 2012: continue                     # for gamle undersoegelser
    nat = float(h.mean2021.mean())             # normaliser, saa regionernes gennemsnit = 1 (PIP og SPID maaler ikke helt ens)
    arr = INC[c]; m = arr.mean()
    pct_of = lambda v: float(np.interp(np.log(v), np.log(arr), np.arange(1, 101)))
    base = pct_of(m)
    mm = mpm[(mpm.code == c)]
    if len(mm): mm = mm[mm.year == mm.year.max()]
    regs = []
    for _, r in h.iterrows():
        ratio = float(r.mean2021) / nat
        rec = {"n": clean(r["sample"]), "inc": round(float(np.clip(50 + pct_of(m * ratio) - base, 3, 97)), 1), "ratio": round(ratio, 2)}
        mr = mm[mm.geo_code == r.geo_code] if len(mm) else mm
        if len(mr):
            mr = mr.iloc[0]
            f = lambda col: (1 - mr[col]) / max(1e-6, (1 - mm[col]).mean()) if pd.notna(mr[col]) else 1.0
            over_b = {"water": float(np.clip(ind.at[c, "water"] * f("dep_infra_impw"), 0, 100)), "elec": float(np.clip(ind.at[c, "elec"] * f("dep_infra_elec"), 0, 100))}
            over_u = {"eys": float(ind.at[c, "eys"] * f("dep_educ_com")), "lays": float(ind.at[c, "lays"] * f("dep_educ_com"))}
            rec["bas"] = round(area_with(BAS_PARTS, c, over_b), 1); rec["udd"] = round(area_with(UDD_PARTS, c, over_u), 1)
        regs.append(rec)
    names = [x["n"] for x in regs]
    if len(set(names)) == len(names) and all(names):
        REG[c] = {"yr": int(yr), "list": sorted(regs, key=lambda x: x["n"])}
print("regioner:", len(REG), "lande,", sum(len(v["list"]) for v in REG.values()), "regioner")
NICE_EN = {"COD": "DR Congo", "COG": "Republic of the Congo", "MMR": "Myanmar", "HKG": "Hong Kong", "MAC": "Macao",
           "TCA": "Turks and Caicos Islands", "CIV": "Côte d'Ivoire", "PSE": "Palestine", "VAT": "Vatican City"}
NICE_DA = {"COD": "DR Congo", "COG": "Republikken Congo", "HKG": "Hongkong", "MAC": "Macao"}
out = []
for c in countries:
    if c not in ppp.index:
        continue
    try:
        a2 = pycountry.countries.get(alpha_3=c).alpha_2
    except Exception:
        continue
    name = NICE_DA.get(c) or da.territories.get(a2) or pycountry.countries.get(alpha_3=c).name
    try:
        cur = get_territory_currencies(a2)[0]
    except Exception:
        cur = "USD"
    if c in PPP_FALLBACK: cur = PPP_FALLBACK[c][1]
    sOek = wpct(Gp.inc.values, PW, INC[c]); sForm = wpct(Gp.form.values, PW, FORM[c])
    out.append({
        "c": c, "a2": a2, "n": name, "ne": NICE_EN.get(c) or en.territories.get(a2) or pycountry.countries.get(alpha_3=c).name, "cur": cur, "ppp": r3(ppp[c]), "pop": int(ind.at[c, "pop"]),
        "est": SRC[c] != "PIP" or len([k for k in RAWCOLS if c in IMPSET.get(k, set())]) >= 6, "ige": round(float(ind.at[c, "ige"]), 2),
        "inc": [r3(v) for v in INC[c]], "form": [r3(v) for v in FORM[c]],
        "so": [round(float(v), 1) for v in sOek], "sf": [round(float(v), 1) for v in sForm],
        "edu": [round(edu_at(c, p), 1) for p in range(1, 101)],
        "a": {k: round(float(A[k][c]), 1) for k in LAND_AREAS},
        "af": {"sundhed": round(float(A_F["sundhed"][c]), 1), "frihed": round(float(A_F["frihed"][c]), 1)},
        "am": {"sundhed": round(float(A_M["sundhed"][c]), 1)},
        "sa": [round(float(A_AGE[a_][c]), 1) for a_ in AGES],
        "by": {"by": round(float(A_BY["by"][c]), 1), "land": round(float(A_BY["land"][c]), 1)},
        "ur": UR.get(c, [50, 50]),
        "raw": {k: (None if pd.isna(ind.at[c, k]) else round(float(ind.at[c, k]), d)) for k, d in RAWCOLS.items()},
        "reg": REG.get(c),
        "imp": sorted(k for k in RAWCOLS if c in IMPSET.get(k, set())),
    })

def cdf(col):
    v = Gp[col].values; order = np.argsort(v); v = v[order]; w = PW[order]
    cw = np.cumsum(w) / w.sum()
    grid = np.arange(0, 100.01, 0.1)
    return [round(float(x), 5) for x in np.interp(grid, v, cw, left=0, right=1)]

data = {
    "updated": __import__("time").strftime("%Y-%m-%d"), "world": int(WORLD), "usInfl": US_INFL,
    "W": W, "landAreas": LAND_AREAS, "ages": AGES,
    "eduPct": {k: round(edu_world_pct(k), 1) for k in ["ingen", "grundskole", "udskoling", "gymnasie", "kort_mellem", "lang", "phd"]},
    "cdf": {"L": cdf("L"), "P": cdf("Pp"), "T": cdf("T")},
    "countries": sorted(out, key=lambda d: d["n"]),
}
os.makedirs(OUT, exist_ok=True)
json.dump(data, open(OUT + "data.json", "w"), ensure_ascii=False, separators=(",", ":"))
print(len(out), "lande")

# kontrol: Danmark kun land skal give samme som python-modellen
dk = next(d for d in out if d["c"] == "DNK")
print("DK L", round(land_score("DNK"), 2), "edu50", dk["edu"][49], "so50", dk["so"][49])
