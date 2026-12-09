"""Bygger visumfri adgang pr. pas ud fra Wikipedias 'Visa requirements for X citizens'-sider (CC BY-SA 4.0).

Taeller destinationer, hvor man kan rejse ind uden at soege visum paa forhaand:
visumfrit, fri bevaegelighed, visum ved ankomst eller elektronisk indrejsetilladelse (ETA/ESTA/eVisitor).
eVisa og 'visa required' taeller ikke med (samme definition som Passport Index).
"""
import re, time, json, sys, urllib.request, urllib.parse, html
import pycountry

UA = {"User-Agent": "HowLuckyAreYou-prototype/0.1 (https://claude.ai; non-commercial research script)"}
import os
OUT = os.environ.get("HLAY_RAW", os.path.join(os.path.dirname(os.path.abspath(__file__)), "raw")) + "/wiki/"
os.makedirs(OUT, exist_ok=True)

def get(url, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read().decode("utf-8")
        except Exception as e:
            time.sleep(5 * (i + 1))
    return None

def category_titles():
    url = "https://en.wikipedia.org/wiki/Category:Visa_requirements_by_nationality"
    titles = set()
    while url:
        page = get(url)
        titles |= set(html.unescape(t) for t in re.findall(r'title="(Visa requirements for [^"]+)"', page))
        nxt = re.search(r'<a href="([^"]+)"[^>]*>next page</a>', page)
        url = "https://en.wikipedia.org" + html.unescape(nxt.group(1)) if nxt else None
        time.sleep(1)
    return sorted(titles)

OVERRIDE = {"Visa requirements for Chinese citizens of Hong Kong": "HKG", "Visa requirements for Chinese citizens of Macau": "MAC", "Visa requirements for Chinese citizens": "CHN", "Visa requirements for Congolese citizens": None,
            "Visa requirements for Republic of the Congo citizens": "COG",
            "Visa requirements for Democratic Republic of the Congo citizens": "COD",
            "Visa requirements for South Korean citizens": "KOR", "Visa requirements for North Korean citizens": "PRK",
            "Visa requirements for Russian citizens": "RUS", "Visa requirements for Iranian citizens": "IRN",
            "Visa requirements for Syrian citizens": "SYR", "Visa requirements for Vietnamese citizens": "VNM",
            "Visa requirements for Laotian citizens": "LAO", "Visa requirements for Bolivian citizens": "BOL",
            "Visa requirements for Venezuelan citizens": "VEN", "Visa requirements for Tanzanian citizens": "TZA",
            "Visa requirements for Moldovan citizens": "MDA", "Visa requirements for Turkish citizens": "TUR",
            "Visa requirements for Czech citizens": "CZE", "Visa requirements for Ivorian citizens": "CIV",
            "Visa requirements for Cape Verdean citizens": "CPV", "Visa requirements for Micronesian citizens": "FSM",
            "Visa requirements for Bruneian citizens": "BRN", "Visa requirements for Palestinian citizens": "PSE",
            "Visa requirements for Kosovar citizens": "XKX", "Visa requirements for Eswatini citizens": "SWZ",
            "Visa requirements for Emirati citizens": "ARE", "Visa requirements for Macedonian citizens": "MKD",
            "Visa requirements for North Macedonian citizens": "MKD", "Visa requirements for East Timorese citizens": "TLS",
            "Visa requirements for Timorese citizens": "TLS", "Visa requirements for Vatican citizens": "VAT",
            "Visa requirements for British citizens": "GBR", "Visa requirements for American citizens": "USA",
            "Visa requirements for United States citizens": "USA", "Visa requirements for Dutch citizens": "NLD"}

_ml = json.load(open(OUT + "countries_mledoze.json"))
_ml.sort(key=lambda c: not c.get("unMember"))   # suverane stater foerst ved tvetydige navne (fx French)
DEM = {}
for c in _ml:
    for v in (c.get("demonyms", {}).get("eng", {}) or {}).values():
        DEM.setdefault(v.lower(), c["cca3"])
    DEM.setdefault(c["name"]["common"].lower(), c["cca3"])
DEM.update({"turkmenistani": "TKM", "uzbekistani": "UZB", "uzbekistan": "UZB", "vanuatuan": "VUT", "el salvador": "SLV",
            "central african republic": "CAF", "marshall islands": "MHL", "new zealand": "NZL", "papua new guinean": "PNG"})
UN = {c["cca3"] for c in _ml if c.get("unMember")} | {"VAT", "PSE"}
for c in _ml:   # officielle navne og alternative stavemaader som destinationer
    DEM.setdefault(c["name"]["official"].lower(), c["cca3"])
    for alt in c.get("altSpellings", []): DEM.setdefault(alt.lower(), c["cca3"])
DEM.update({"czech republic": "CZE", "east timor": "TLS", "ivory coast": "CIV", "the gambia": "GMB", "gambia": "GMB", "cape verde": "CPV",
            "democratic republic of the congo": "COD", "republic of the congo": "COG", "eswatini": "SWZ", "swaziland": "SWZ",
            "north macedonia": "MKD", "federated states of micronesia": "FSM", "micronesia": "FSM", "vatican city": "VAT",
            "the bahamas": "BHS", "bahamas": "BHS", "state of palestine": "PSE", "palestine": "PSE", "south korea": "KOR", "north korea": "PRK",
            "turkey": "TUR", "türkiye": "TUR", "myanmar": "MMR", "burma": "MMR", "laos": "LAO", "russia": "RUS", "syria": "SYR",
            "united states": "USA", "united kingdom": "GBR", "são tomé and príncipe": "STP", "sao tome and principe": "STP"})
SKIP = re.compile(r"Overseas|non-citizens|EFTA|European Union|crew|Order of Malta|Abkhaz|Ossetia|Transnistria|Somaliland|Northern Cypriot|Faroese|Greenlandic|Sahrawi|Kosovar citizens of", re.I)

def to_iso3(title, text):
    if SKIP.search(title):
        return None
    if title in OVERRIDE:
        return OVERRIDE[title]
    dem = re.search(r"Visa requirements for (.+?) citizens", title)
    if dem and dem.group(1).lower() in DEM:
        return DEM[dem.group(1).lower()]
    m = re.search(r"citizens of (?:the )?\[\[([^\]|#]+)", text[:4000])
    cands = [m.group(1)] if m else []
    dem = re.search(r"Visa requirements for (.+?) citizens", title)
    if dem: cands.append(dem.group(1))
    for nm in cands:
        try:
            return pycountry.countries.lookup(nm).alpha_3
        except LookupError:
            try:
                return pycountry.countries.search_fuzzy(nm)[0].alpha_3
            except LookupError:
                pass
    return None

TPL = re.compile(r"\{\{\s*(?:yes|yes2|no|partial|yes-no|dunno|n/a|na|maybe|okay|good|bad|free|nonfree|depends|unknown)\s*\|([^{}]*?)\}\}", re.I)
FLAG = re.compile(r"\{\{\s*(?:flag|flagcountry|flagu|flag country|flagdeco)\s*\|([^|}]+)", re.I)

def classify(req):
    r = req.lower()
    if "refused" in r or "not allowed" in r or "banned" in r:
        return False
    if re.search(r"not required|visa[- ]free|freedom of movement|free movement|on arrival|\beta\b|\besta\b|evisitor|electronic travel|k-eta|nzeta|id card|identity card|no visa", r):
        return True
    return False

def parse(text):
    h = re.search(r"\n==\s*Visa requirements\s*==", text)
    if h:
        body = text[h.end():]
        nxt = re.search(r"\n==[^=]", body)        # whole level-2 section, all tables inside it
        table = body[:nxt.start()] if nxt else body
    else:
        cut = re.search(r"\n==\s*(Territories|Dependent|Partially recognized)", text)
        table = text[:cut.start()] if cut else text
    res = {}
    table = re.sub(r"<ref[^>]*/>", "", table)
    table = re.sub(r"<ref[^>]*>.*?</ref>", "", table, flags=re.S)
    for row in re.split(r"\n\|-", table):
        f = FLAG.search(row)
        if not f:
            continue
        lines = row.split("\n"); req = None
        for i, ln in enumerate(lines):
            if FLAG.search(ln):
                if "||" in ln:
                    req = ln.split("||", 1)[1]
                else:
                    for nx in lines[i + 1:]:
                        if nx.strip().startswith("|"):
                            req = nx.strip()[1:]; break
                break
        if req is None:
            continue
        dest = f.group(1).strip()
        res[dest] = classify(req.split("||")[0])
    return res

if __name__ == "__main__":
    titles = category_titles()
    print(len(titles), "pages", flush=True)
    out, fails = {}, []
    for k, t in enumerate(titles):
        url = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(t.replace(" ", "_")) + "?action=raw"
        txt = get(url)
        time.sleep(0.8)
        if not txt:
            fails.append((t, "fetch")); continue
        iso = to_iso3(t, txt)
        rows = parse(txt)
        if not iso or len(rows) < 100:
            fails.append((t, iso, len(rows))); continue
        n = sum(1 for dname, ok in rows.items() if ok and DEM.get(dname.lower()) in UN and DEM.get(dname.lower()) != iso)
        if iso not in out or len(rows) > out[iso]["rows"]:
            out[iso] = {"title": t, "open": n, "rows": len(rows)}
        if k % 25 == 0: print(k, t, iso, n, len(rows), flush=True)
    json.dump({"visa": out, "fails": fails, "retrieved": time.strftime("%Y-%m-%d")}, open(OUT + "wiki_visa.json", "w"), indent=1)
    print("done", len(out), "countries; fails:", len(fails))
    for f in fails[:40]: print("  ", f)
