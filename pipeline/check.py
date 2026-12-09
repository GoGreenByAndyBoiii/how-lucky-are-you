"""Kontrollerer out/data.json, foer den bruges paa siden. Skriver out/report.md og afslutter med fejlkode ved alvorlige fejl."""
import os, json, math, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("HLAY_OUT", os.path.join(HERE, "out")) + "/"
R = os.environ.get("HLAY_RAW", os.path.join(HERE, "raw")) + "/"
d = json.load(open(OUT + "data.json"))
C = {c["c"]: c for c in d["countries"]}
errors, warns, lines = [], [], []

def interp(arr, p):
    p = min(100, max(1, p)); i = int(math.floor(p)) - 1; f = p - math.floor(p)
    return arr[99] if i >= 99 else arr[i] + (arr[i + 1] - arr[i]) * f
def rank(cdf, x):
    x = min(100, max(0, x)) * 10; i = int(x); f = x - i
    return 100 * (cdf[1000] if i >= 1000 else cdf[i] + (cdf[i + 1] - cdf[i]) * f)
W = d["W"]; LA = d["landAreas"]
def land(c): return sum(W[a] * c["a"][a] for a in LA) / sum(W[a] for a in LA)
def pers(so, sf, edu): return (W["oek"] * so + W["form"] * sf + W["uddannelse"] * edu) / (W["oek"] + W["form"] + W["uddannelse"])

# 1. struktur
n = len(C); pop = sum(c["pop"] for c in C.values())
if n < 190: errors.append(f"Kun {n} lande (forventet mindst 190)")
if pop < 7.8e9: errors.append(f"Befolkning kun {pop/1e9:.2f} mia.")
if abs(sum(W.values()) - 1) > 0.011: errors.append(f"Vaegte summer til {sum(W.values()):.3f}")
for k, c in C.items():
    vals = [*c["so"], *c["sf"], *c["edu"], *c["a"].values()]
    if any(v is None or not math.isfinite(v) for v in vals): errors.append(f"{k}: ugyldige tal")
    if any(c["inc"][i] > c["inc"][i + 1] + 1e-9 for i in range(99)): errors.append(f"{k}: indkomstfordeling ikke stigende")
    if len(c["imp"]) >= 10: warns.append(f"{k} ({c['ne']}): {len(c['imp'])} indikatorer estimeret")
# 2. den typiske person ligger i midten af sit land
for k, c in C.items():
    T = .5 * land(c) + .5 * pers(interp(c["so"], 50), interp(c["sf"], 50), interp(c["edu"], 50))
    below = sum((1 if Tg < T else .5 if Tg == T else 0) for Tg in (.5 * land(c) + .5 * pers(c["so"][g], c["sf"][g], c["edu"][g]) for g in range(100)))
    if abs(below - 50) > 8: errors.append(f"{k}: typisk person ligger {below:.0f} % i eget land")
# 3. landeliste og sammenligning med HDI
L = sorted(((land(c), c["ne"]) for c in C.values()), reverse=True)
lines += ["## Top 10 (landets held)", *[f"{i+1}. {nm} ({v:.1f})" for i, (v, nm) in enumerate(L[:10])],
          "", "## Bund 10", *[f"{nm} ({v:.1f})" for v, nm in L[-10:]]]
try:
    import pandas as pd
    h = pd.read_csv(R + "owid/human-development-index.csv") if os.path.exists(R + "owid/human-development-index.csv") else None
    if h is not None:
        h = h[h.code.notna()].sort_values("year").groupby("code").tail(1).set_index("code").iloc[:, -2]
        s = pd.DataFrame({"L": {k: land(c) for k, c in C.items()}, "h": h}).dropna()
        rho = s.L.corr(s.h, method="spearman"); lines.append(f"\nRangkorrelation med HDI: {rho:.3f}")
        if rho < 0.9: warns.append(f"Lav korrelation med HDI ({rho:.3f})")
except Exception as e:
    warns.append(f"HDI-sammenligning sprunget over: {e}")
# 4. sammenlign med forrige version
prev = OUT + "data_previous.json"
if os.path.exists(prev):
    p = {c["c"]: c for c in json.load(open(prev))["countries"]}
    big = sorted(((abs(land(C[k]) - land(p[k])), C[k]["ne"], land(p[k]), land(C[k])) for k in C if k in p), reverse=True)[:10]
    lines += ["", "## Stoerste aendringer siden sidst (landets held)", *[f"{nm}: {a:.1f} -> {b:.1f}" for _, nm, a, b in big]]
    if big and big[0][0] > 25: warns.append(f"Stor aendring for {big[0][1]} ({big[0][2]:.0f} -> {big[0][3]:.0f}). Tjek kilden.")
regs = sum(len(c["reg"]["list"]) for c in C.values() if c.get("reg"))
fl = json.load(open(R + "fetch_log.json")) if os.path.exists(R + "fetch_log.json") else {}
rep = [f"# Datarapport {d['updated']}", f"Lande: {n} | befolkning: {pop/1e9:.2f} mia. | regioner: {regs}", "",
       "## Kilder", *[f"- {k}: {v.get('status')} {v.get('error','')}" for k, v in fl.items() if isinstance(v, dict)], "",
       "## Fejl", *(errors or ["Ingen"]), "", "## Advarsler", *(warns or ["Ingen"]), "", *lines]
open(OUT + "report.md", "w").write("\n".join(rep))
print("\n".join(rep[:12 + len(errors) + len(warns)]))
sys.exit(1 if errors else 0)
