"""How Lucky Are You? - scoringsmodel v0.2, test med nyeste aabne data.

Kilder (hentet dec. 2026): Verdensbanken PIP (API), World Inequality Database (bulk),
Our World in Data-udtraek af FN/UNODC/UCDP/ILO/WHO/UNICEF/Verdensbanken/FAO/ITU,
V-Dem v16, Verdensbanken GDIM (social arv), Verdensbanken EdStats (Wittgenstein-uddannelse).
Pengebeloeb gives som percentil i eget land.
"""
import json, sys, numpy as np, pandas as pd, pycountry, pyreadr, warnings
warnings.filterwarnings("ignore")
import os
HERE = os.path.dirname(os.path.abspath(__file__))
R = os.environ.get("HLAY_RAW", os.path.join(HERE, "raw")) + "/"
OUT = os.environ.get("HLAY_OUT", os.path.join(HERE, "out")) + "/"

# ---------------- hjaelpefunktioner ----------------
def owid(slug, col=None, years=(2015, 2026), avg_years=None):
    d = pd.read_csv(R + f"owid/{slug}.csv")
    d = d[d.code.notna() & (d.code.str.len() == 3)]
    col = col or [c for c in d.columns if c not in ("entity", "code", "year", "owid_region")][0]
    d = d[["code", "year", col]].dropna()
    d = d[(d.year >= years[0]) & (d.year <= years[1])]
    if avg_years:
        d = d[d.year >= d.year.max() - avg_years + 1]
        return d.groupby("code")[col].mean()
    return d.sort_values("year").groupby("code").tail(1).set_index("code")[col]

def wb(ind):
    d = json.load(open(R + f"wb/{ind}.json", encoding="utf-8-sig"))[1]
    d = pd.DataFrame([{"code": x["countryiso3code"], "year": int(x["date"]), "v": x["value"]} for x in d])
    d = d.dropna()
    d = d[d.code.str.len() == 3]
    return d.sort_values("year").groupby("code").tail(1).set_index("code")["v"]

def a2to3(a2):
    try:
        return pycountry.countries.get(alpha_2=a2).alpha_3
    except Exception:
        return {"XK": "XKX"}.get(a2)

def wpct(values, weights, x):
    order = np.argsort(values); v = values[order]; w = weights[order]
    cw = np.cumsum(w); tot = cw[-1]
    x = np.atleast_1d(x)
    lo = np.searchsorted(v, x, "left"); hi = np.searchsorted(v, x, "right")
    below = np.where(lo > 0, cw[np.maximum(lo - 1, 0)], 0.0)
    upto = np.where(hi > 0, cw[np.maximum(hi - 1, 0)], 0.0)
    return 100 * (below + 0.5 * (upto - below)) / tot

# ---------------- befolkning og BNP ----------------
pop = owid("population", years=(2020, 2026))
gdp = owid("gdp-per-capita-worldbank")
# Lande uden BNP pr. indbygger fra Verdensbanken. IMF WEO 2025 (PPP, loebende $) omregnet til 2021-$ med faktor 0,89
# (= Verdensbanken/IMF for Danmark og Indien). Cuba og Nordkorea findes ikke hos IMF: grove skoen ud fra
# CIA World Factbook og Bank of Korea, markeret som usikre i metoden.
GDP_FALLBACK = {"TWN": 80510 * .89, "VEN": 8190 * .89, "YEM": 1600 * .89, "ERI": 1820 * .89, "CUB": 8000, "PRK": 1700}
for _c, _v in GDP_FALLBACK.items():
    if _c not in gdp.index:
        gdp[_c] = _v

# ---------------- 1. indkomstfordeling ----------------
P = np.arange(1, 101) - 0.5
def from_deciles(shares, mean):
    avg = np.array(shares) * 10 * mean
    y = np.log(np.maximum(avg, 0.05)); x = np.arange(5, 100, 10)
    out = np.interp(P, x, y)
    out[P < 5] = y[0] + (P[P < 5] - 5) * (y[1] - y[0]) / 10
    out[P > 95] = y[-1] + (P[P > 95] - 95) * (y[-1] - y[-2]) / 10 * 1.5
    return np.exp(out)

pip = pd.read_csv(R + "pip_all.csv")
dcols = [f"decile{i}" for i in range(1, 11)]
pip = pip.dropna(subset=dcols + ["mean"])
pip["lvl"] = pip.reporting_level.map({"national": 0, "urban": 1, "rural": 2})
pip = pip.sort_values(["country_code", "lvl", "reporting_year"], ascending=[True, True, False])
pip = pip.groupby("country_code").head(1).set_index("country_code")
INC, SRC = {}, {}
for c, r in pip.iterrows():
    INC[c] = from_deciles(r[dcols].values.astype(float), float(r["mean"])); SRC[c] = "PIP" + (" (by)" if r.lvl == 1 else "")

# Fremskriv maalte fordelinger fra undersoegelsesaaret til seneste aar med vaekst i BNP pr. indbygger
# (70 % gennemslag, saa husholdningernes indkomst vokser lidt langsommere end BNP)
_g = pd.read_csv(R + "owid/gdp-per-capita-worldbank.csv"); _gc = [c for c in _g.columns if c.startswith("ny_gdp")][0]
_g = _g[_g.code.notna()].pivot_table(index="code", columns="year", values=_gc)
GROWTH = {}
for c, r in pip.iterrows():
    if c in _g.index:
        s_ = _g.loc[c].dropna()
        if len(s_) and int(r.reporting_year) in s_.index:
            f = (s_.iloc[-1] / s_[int(r.reporting_year)]) ** 0.7
            INC[c] = INC[c] * f; GROWTH[c] = (int(r.reporting_year), round(float(f), 3))
pip["mean"] = pd.Series({c: INC[c].mean() for c in pip.index})
# Niveau for lande uden PIP: log-log regression af PIP-gennemsnit paa BNP pr. indbygger
reg = pd.DataFrame({"m": pip["mean"], "g": gdp}).dropna()
b1, b0 = np.polyfit(np.log(reg.g), np.log(reg.m), 1)
def mean_from_gdp(c):
    return float(np.exp(b0 + b1 * np.log(gdp[c])))

wid = pd.read_csv(R + "wid_filtered.csv", dtype={"country": str}, keep_default_na=False)
wid = wid[wid.country.str.fullmatch(r"[A-Z]{2}")]
wid["iso3"] = wid.country.map(a2to3)
wid = wid[wid.iso3.notna()]
wid["value"] = pd.to_numeric(wid["value"], errors="coerce")

def wid_cum(var, c3):
    d = wid[(wid.iso3 == c3) & (wid.variable == var)]
    if d.empty:
        return None
    yr = d.year.max(); d = d[d.year == yr].set_index("percentile")["value"]
    try:
        cum = np.array([0.0] + [d[f"p0p{k}"] for k in range(1, 100)] + [1.0])
    except KeyError:
        return None
    return np.clip(np.diff(cum), 1e-6, None) * 100   # gennemsnit / landsgennemsnit pr. percentil

for c in pop.index:
    if c in INC or c not in gdp.index:
        continue
    sh = wid_cum("sptinc992j", c)
    if sh is not None:
        INC[c] = np.sort(sh) * mean_from_gdp(c); SRC[c] = "WID-form + BNP"

# Gini til mobilitet og log-normal udfyldning
gini = pip["gini"].copy()
for c in INC:
    if c not in gini.index or pd.isna(gini.get(c)):
        v = np.sort(INC[c]); n = len(v); gini[c] = (2 * np.sum(np.arange(1, n + 1) * v) / (n * v.sum())) - (n + 1) / n

from scipy.stats import norm
for c in pop.index:   # sidste udvej: log-normal fra median-Gini i regionen ikke tilgaengelig -> global median
    if c in INC or c not in gdp.index or pop[c] < 2e5:
        continue
    G = float(np.nanmedian(gini.values)); s = np.sqrt(2) * norm.ppf((G + 1) / 2)
    m = mean_from_gdp(c); mu = np.log(m) - s ** 2 / 2
    INC[c] = np.exp(mu + s * norm.ppf(P / 100)); SRC[c] = "log-normal (BNP)"

countries = sorted(c for c in INC if c in pop.index)

# ---------------- 2. formuefordeling (WID for alle) ----------------
FORM = {}
for c in countries:
    sh = wid_cum("shweal992j", c)
    d = wid[(wid.iso3 == c) & (wid.variable.isin(["anweal992i", "xlcusp999i"])) & (wid.percentile == "p0p100")]
    if sh is None or d.empty:
        continue
    yr = d.groupby("variable").year.max().min()
    v = d[d.year == yr].set_index("variable")["value"]
    if "anweal992i" in v and "xlcusp999i" in v and v["xlcusp999i"] > 0:
        FORM[c] = np.sort(sh) * v["anweal992i"] / v["xlcusp999i"]   # (kan vaere negativ i bunden)
# manglende: formue/indkomst-forhold fra median
ratio = np.nanmedian([FORM[c].mean() / INC[c].mean() for c in FORM])
for c in countries:
    if c not in FORM:
        FORM[c] = INC[c] * ratio

# ---------------- 3. landeindikatorer ----------------
ind = pd.DataFrame(index=countries)
ind["pop"] = pop.reindex(countries)
lev = pd.read_csv(R + "owid/life-expectancy-of-women-vs-life-expectancy-of-men.csv")
FCOL = [c for c in lev.columns if "sex_female" in c][0]; MCOL = [c for c in lev.columns if "sex_male" in c][0]
lev = lev[lev.code.str.len() == 3].dropna(subset=[FCOL, MCOL]).sort_values("year").groupby("code").tail(1).set_index("code")
ind["le"] = owid("life-expectancy").reindex(countries)
ind["le_f"] = lev[FCOL].reindex(countries); ind["le_m"] = lev[MCOL].reindex(countries)
ind["uhc"] = owid("universal-health-coverage-index").reindex(countries)
ind["homicide"] = owid("homicide-rate-unodc").reindex(countries)
# Krigsdoede per 100.000: det hoejeste af de seneste 2 aar og 5-aars gennemsnittet, saa nye krige slaar hurtigt igennem
ind["conflict"] = pd.concat([owid("death-rate-in-armed-conflicts", avg_years=5), owid("death-rate-in-armed-conflicts", avg_years=2)], axis=1).max(axis=1).reindex(countries).fillna(0)
ind["eys"] = owid("expected-years-of-schooling").reindex(countries)
ind["lays"] = owid("learning-adjusted-years-of-school-lays").reindex(countries)
ind["socprot"] = owid("share-covered-by-one-social-protection-benefit").reindex(countries)
vd = pyreadr.read_r(R + "vdem.RData"); vd = list(vd.values())[0]
vd = vd[vd.year == vd.year.max()].set_index("country_text_id")
ind["libdem"] = vd["v2x_libdem"].reindex(countries)
ind["rule"] = vd["v2x_rule"].reindex(countries)
ind["corr"] = vd["v2x_corr"].reindex(countries)
ind["wbl"] = owid("women-business-and-the-law-index").reindex(countries)
ind["childmort"] = owid("child-mortality").reindex(countries)
ind["matleave"] = wb("SH.MMR.LEVE").reindex(countries)
ind["water"] = owid("proportion-using-safely-managed-drinking-water").reindex(countries)
ind["elec"] = owid("share-of-the-population-with-access-to-electricity").reindex(countries)
ind["hunger"] = owid("prevalence-of-undernourishment").reindex(countries)
ind["internet"] = owid("share-of-individuals-using-the-internet").reindex(countries)
ind["pm25"] = owid("pm25-air-pollution").reindex(countries)
# nye indikatorer (v0.3)
ind["stability"] = wb("PV.EST").reindex(countries)                    # Verdensbankens WGI: politisk stabilitet og fravaer af vold
ind["unemp"] = wb("SL.UEM.TOTL.ZS").reindex(countries)               # ILO-model: arbejdsloeshed
ind["vuln"] = wb("SL.EMP.VULN.ZS").reindex(countries)                # ILO-model: saarbar beskaeftigelse (uden kontrakt/rettigheder)
ind["elec_u"] = wb("EG.ELC.ACCS.UR.ZS").reindex(countries); ind["elec_r"] = wb("EG.ELC.ACCS.RU.ZS").reindex(countries)
ind["water_u"] = wb("SH.H2O.SMDW.UR.ZS").reindex(countries); ind["water_r"] = wb("SH.H2O.SMDW.RU.ZS").reindex(countries)
ind["urban"] = wb("SP.URB.TOTL.IN.ZS").reindex(countries)
# rejsefrihed: antal FN-lande uden visum paa forhaand, optalt fra Wikipedias "Visa requirements for X citizens" (CC BY-SA 4.0)
_wv = json.load(open(R + "wiki/wiki_visa.json"))["visa"]
ind["visa"] = pd.Series({k: v["open"] for k, v in _wv.items()}).reindex(countries)
hap = owid("happiness-cantril-ladder"); ind["happy"] = hap.reindex(countries)   # kun til visning, taeller ikke med
import os
HAS_KLIMA = os.path.exists(R + "inform.csv")
if HAS_KLIMA:
    inf = pd.read_csv(R + "inform.csv").set_index("iso3"); ind["hazard"] = inf["hazard"].reindex(countries)
gd = pd.read_stata(R + "gdim_income.dta").set_index("code")["IGE"]
ind["ige"] = gd.reindex(countries)
ind["gini"] = gini.reindex(countries)
ind["mean_inc"] = [INC[c].mean() for c in countries]

# Udfyldning: social arv via Great Gatsby-kurven (regression IGE ~ Gini), resten via median i samme indkomstkvintil
m = ind[["ige", "gini"]].dropna(); a1, a0 = np.polyfit(m.gini, m.ige, 1)
ige_src = ind.ige.notna()
ind.loc[ind.ige.isna(), "ige"] = a0 + a1 * ind.loc[ind.ige.isna(), "gini"]
ind["ige"] = ind.ige.clip(0.05, 0.9)
ind["q"] = pd.qcut(np.log(ind.mean_inc), 5, labels=False)
IMP = {}; IMPSET = {}
for col in ["le", "le_f", "le_m", "uhc", "homicide", "eys", "lays", "socprot", "libdem", "rule", "corr", "wbl",
            "childmort", "matleave", "water", "elec", "hunger", "internet", "pm25", "stability", "unemp", "vuln", "visa"] + (["hazard"] if HAS_KLIMA else []):
    miss = ind[col].isna(); IMP[col] = int(miss.sum()); IMPSET[col] = set(ind.index[miss])
    ind.loc[miss, col] = ind.loc[miss, "q"].map(ind.groupby("q")[col].median())
ind["hunger"] = ind.hunger.fillna(2.5)
for k in ["elec", "water"]:   # by/land: mangler opdeling, bruges landstallet
    for z in ["_u", "_r"]:
        ind[k + z] = ind[k + z].fillna(ind[k])

cw = ind["pop"].values
def sc(col, hb=True):
    v = ind[col].values * (1 if hb else -1)
    return pd.Series(wpct(v, cw, v), index=countries)
def combine(parts):
    s = sum(w * sc(col, hb) for col, hb, w in parts)
    return pd.Series(wpct(s.values, cw, s.values), index=countries)

A = {
    "sundhed": combine([("le", True, .5), ("uhc", True, .5)]),
    "sikkerhed": combine([("homicide", False, .45), ("conflict", False, .30), ("stability", True, .25)]),
    "sikkerhedsnet": combine([("socprot", True, 1)]),
    "basale": combine([("water", True, .25), ("elec", True, .25), ("hunger", False, .25), ("internet", True, .25)]),
    "frihed": combine([("libdem", True, .5), ("rule", True, .25), ("corr", False, .25)]),
    "uddannelse": combine([("eys", True, .5), ("lays", True, .5)]),
    "mobilitet": combine([("ige", False, 1)]),
    "boern": combine([("childmort", False, .6), ("matleave", True, .4)]),
    "miljoe": combine([("pm25", False, 1)]),
    "arbejde": combine([("unemp", False, .3), ("vuln", False, .7)]),
    "rejse": combine([("visa", True, 1)]),
}
# Aktiv krig saetter et loft over sikkerhed, uanset mordrate og stabilitet (ellers vejer krig for lidt i et gennemsnit)
WAR_CAPS = [(10, 5), (1, 20)]   # (krigsdoede per 100.000 om aaret, hoejeste sikkerhedsscore)
_cap = pd.Series(100.0, index=countries)
for lim, mx in WAR_CAPS:
    _cap[ind["conflict"] > lim] = np.minimum(_cap[ind["conflict"] > lim], mx)
A["sikkerhed"] = np.minimum(A["sikkerhed"], _cap)
if HAS_KLIMA:
    A["klima"] = combine([("hazard", False, 1)])
def basale_variant(z):
    tmp = ind[["water", "elec"]].copy()
    ind["water"], ind["elec"] = ind["water" + z], ind["elec" + z]
    out = combine([("water", True, .25), ("elec", True, .25), ("hunger", False, .25), ("internet", True, .25)])
    ind["water"], ind["elec"] = tmp["water"], tmp["elec"]
    return out
A_BY = {"by": basale_variant("_u"), "land": basale_variant("_r")}
# sundhed efter alder: forventet samlet levealder for en person paa alderen x (FN), 50 % + sundhedsdaekning 50 %
lea = pd.read_csv(R + "owid/life-expectancy-at-different-ages.csv")
lea = lea[lea.code.str.len() == 3].sort_values("year").groupby("code").tail(1).set_index("code")
AGES = [0, 10, 25, 45, 65, 80]
A_AGE = {}
for a_ in AGES:
    col = "life_expectancy_0" if a_ == 0 else f"life_expectancy__sex_total__age_{a_}"
    ind[f"le{a_}"] = lea[col].reindex(countries)
    ind[f"le{a_}"] = ind[f"le{a_}"].fillna(ind.groupby("q")[f"le{a_}"].transform("median")) if "q" in ind else ind[f"le{a_}"]
    A_AGE[a_] = combine([(f"le{a_}", True, .5), ("uhc", True, .5)])
# kvindespecifikke varianter
ind["le_f_only"] = ind["le_f"]; ind["le_m_only"] = ind["le_m"]
A_F = dict(A); A_M = dict(A)
A_F["sundhed"] = combine([("le_f", True, .5), ("uhc", True, .5)])
A_M["sundhed"] = combine([("le_m", True, .5), ("uhc", True, .5)])
wbl_s = sc("wbl")
A_F["frihed"] = A["frihed"] * (0.5 + 0.5 * ind["wbl"] / 100)

W = {"oek": .17, "form": .06, "uddannelse": .09,
     "sundhed": .15, "sikkerhed": .10, "sikkerhedsnet": .09, "basale": .09, "frihed": .08, "arbejde": .05,
     "mobilitet": .03, "boern": .03, "miljoe": .02, "rejse": .02, "klima": .02}
LAND_AREAS = ["sundhed", "sikkerhed", "sikkerhedsnet", "basale", "frihed", "uddannelse", "arbejde", "mobilitet", "boern", "miljoe", "rejse"] + (["klima"] if HAS_KLIMA else [])
if not HAS_KLIMA:
    W.pop("klima")

# ---------------- 4. uddannelse personligt (Wittgenstein via EdStats) ----------------
cats = ["NED", "S1", "1", "2", "3", "4"]   # ingen, ufuldst. grundskole, grundskole, udskoling, gymnasie/erhverv, videregaaende
att = pd.DataFrame({k: wb(f"PRJ.ATT.25UP.{k}.MF") for k in cats}).reindex(countries)
att = att.fillna(att.median())
att = att.div(att.sum(axis=1), axis=0)
world_att = (att.mul(cw, axis=0)).sum() / cw.sum()
cumw = world_att.cumsum()
LEVEL_CAT = {"ingen": 0, "grundskole": 2, "udskoling": 3, "gymnasie": 4, "kort_mellem": 5, "lang": 5, "phd": 5}
def edu_world_pct(level):
    k = LEVEL_CAT[level]
    below = cumw.iloc[k - 1] if k > 0 else 0
    within = world_att.iloc[k] / 2
    bonus = {"lang": .3, "phd": .45, "kort_mellem": 0}.get(level, 0) * world_att.iloc[5]   # inden for videregaaende
    return 100 * (below + within + bonus)
def edu_typical(c):   # median-voksen i landet -> verdensplacering
    cum = att.loc[c].cumsum(); k = int(np.searchsorted(cum.values, .5))
    below = cumw.iloc[k - 1] if k > 0 else 0
    return 100 * (below + world_att.iloc[k] / 2)
EDU_TYP = pd.Series({c: edu_typical(c) for c in countries})
CAT_MID = [100 * ((cumw.iloc[k - 1] if k > 0 else 0) + world_att.iloc[k] / 2) for k in range(6)]
def edu_at(c, p):
    """Verdensplacering for uddannelsen hos en person paa indkomstpercentil p i land c (antager rang i uddannelse = rang i indkomst)."""
    cum = att.loc[c].cumsum().values; k = int(np.searchsorted(cum, min(p, 99.9) / 100))
    return CAT_MID[min(k, 5)]

# ---------------- 5. grupper ----------------
rows = [(c, p, ind.at[c, "pop"] / 100, INC[c][p - 1], FORM[c][p - 1]) for c in countries for p in range(1, 101)]
Gp = pd.DataFrame(rows, columns=["c", "p", "pop", "inc", "form"])
PW = Gp["pop"].values
Gp["s_oek"] = wpct(Gp.inc.values, PW, Gp.inc.values)
Gp["s_form"] = wpct(Gp.form.values, PW, Gp.form.values)

def land_score(c, areas=A):
    tot = sum(W[a] for a in LAND_AREAS)
    return sum(W[a] * areas[a][c] for a in LAND_AREAS) / tot
def pers_score(s_oek, s_form, s_edu):
    tot = W["oek"] + W["form"] + W["uddannelse"]
    return (W["oek"] * s_oek + W["form"] * s_form + W["uddannelse"] * s_edu) / tot

LS = pd.Series({c: land_score(c) for c in countries})
Gp["L"] = Gp.c.map(LS).values
Gp["Pp"] = pers_score(Gp.s_oek.values, Gp.s_form.values, np.array([edu_at(c, p) for c, p in zip(Gp.c, Gp.p)]))
Gp["T"] = 0.5 * Gp.L + 0.5 * Gp.Pp
WORLD = PW.sum()

def wscore(arr, c, p):
    v = np.interp(np.clip(p, 1, 100), np.arange(1, 101), arr[c])
    return float(wpct(Gp[("inc" if arr is INC else "form")].values, PW, v)[0])

def rank(col, x, country=None):
    m = slice(None) if country is None else (Gp.c == country).values
    return float(wpct(Gp[col].values[m], PW[m], x)[0])

NEPO = {"nej": 0, "lidt": .2, "meget": .5}
def run(pe):
    c = pe["land"]; r = float(ind.at[c, "ige"])
    areas = {"kvinde": A_F, "mand": A_M}.get(pe.get("koen"), A)
    pfam_parts = [x for x in (pe.get("foraeldre_indkomst"), pe.get("foraeldre_formue")) if x is not None]
    pfam = float(np.mean(pfam_parts)) if pfam_parts else None
    def spread(known):
        if known is not None: return [known] * 3
        if pfam is not None:
            mid = 50 + r * (pfam - 50); h = 40 * np.sqrt(1 - min(r, .95) ** 2)
            return [max(1, mid - h), mid, min(100, mid + h)]
        return [10, 50, 90]
    b = NEPO.get(pe.get("familiehjaelp", "nej"), 0)
    pi_, pf_ = spread(pe.get("indkomst")), spread(pe.get("formue"))
    out = {"land": None, "pers": [], "tot": [], "tot_land": None}
    L = land_score(c, areas)
    out["land"] = rank("L", L)
    for i in range(3):
        pi, pf = pi_[i], pf_[i]
        s_edu = edu_world_pct(pe["uddannelse"]) if pe.get("uddannelse") else edu_at(c, pi)
        if pfam is not None and b:
            pi = max(pi, (1 - b) * pi + b * pfam)
            pf = max(pf, (1 - b) * pf + b * (pe.get("foraeldre_formue") or pfam))
        Ps = pers_score(wscore(INC, c, pi), wscore(FORM, c, pf), s_edu)
        out["pers"].append(rank("Pp", Ps)); out["tot"].append(rank("T", .5 * L + .5 * Ps))
        if i == 1: out["tot_land"] = rank("T", .5 * L + .5 * Ps, c)
    # Foedselsheld: land + familie
    if pfam is None:
        fi = ff = [10, 50, 90]
    else:
        fi = [pfam] * 3; ff = [pe.get("foraeldre_formue") or pfam] * 3
    out["foedsel"] = [rank("T", .5 * L + .5 * pers_score(wscore(INC, c, fi[i]), wscore(FORM, c, ff[i]), edu_at(c, fi[i]))) for i in range(3)]
    return out

def top(x): return max(0.1, 100 - x)
if __name__ == "__main__":
    personas = json.load(open(sys.argv[1]))
    res = []
    for pe in personas:
        o = run(pe)
        res.append({"navn": pe["navn"], "land_held": top(o["land"]),
                    "personligt": [top(x) for x in o["pers"]], "samlet": [top(x) for x in o["tot"]],
                    "foedsel": [top(x) for x in o["foedsel"]], "eget_land": top(o["tot_land"]),
                    "mia": round(o["tot"][1] / 100 * WORLD / 1e9, 1)})
    for r_ in res:
        f = lambda v: f"{v[1]:.1f}" if abs(v[0] - v[2]) < .05 else f"{v[1]:.1f} ({v[2]:.1f}-{v[0]:.1f})"
        print(f"{r_['navn']}\n   Landets held top {r_['land_held']:.1f} | Personligt top {f(r_['personligt'])} | SAMLET top {f(r_['samlet'])} (~{r_['mia']} mia.) | Foedsel top {f(r_['foedsel'])} | I eget land top {r_['eget_land']:.1f}")
    json.dump(res, open(OUT + "personas_result.json", "w"), ensure_ascii=False, indent=1)
    src = pd.Series(SRC).reindex(countries).str.split(" ").str[0].value_counts()
    print("\nLande:", len(countries), "| befolkning:", round(WORLD / 1e9, 2), "mia. | indkomstkilde:", src.to_dict())
    print("Formue fra WID:", sum(1 for c in countries if c in FORM), "| social arv maalt:", int(ige_src.sum()))
    print("Imputeret pr. indikator:", IMP)
    print("Mangler (>1 mio.):", [(c, round(pop[c] / 1e6, 1)) for c in pop.index if c not in countries and pop[c] > 1e6 and len(c) == 3])
    for c in ["DNK", "USA", "NGA", "IND", "BRA", "CHN", "SAU"]:
        print(c, {k: round(v[c]) for k, v in A.items()}, "IGE", round(ind.at[c, "ige"], 2), SRC.get(c))
