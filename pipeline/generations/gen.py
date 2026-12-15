"""Generations in the birth lottery (simplified, country level).
For a baby born in country X in year Y we look at the world it was born into:
  life expectancy at birth (year Y), child mortality (year Y), income per person (Maddison, avg of ages 0-17),
  electoral democracy (V-Dem, avg of ages 0-17), adult years of schooling (around age 15).
Each indicator is turned into a births-weighted world percentile for that year, the five are averaged,
and the country is ranked against all babies born worldwide that year. So the result is relative:
"how far ahead of the world's other newborns were you?". Absolute values are kept for comparisons.
"""
import pandas as pd, numpy as np, json
R = 'raw/h_'
def load(name, col):
    d = pd.read_csv(R + name + '.csv'); d = d[d.code.notna() & ~d.code.astype(str).str.contains('_')]
    return d.pivot_table(index='code', columns='year', values=col)
le = load('life-expectancy', 'life_expectancy_0')
cm = load('child-mortality', 'child_mortality_rate')
gdp = load('gdp-per-capita-maddison-project-database', 'gdp_per_capita')
dem = load('electoral-democracy-index', 'electdem_vdem__estimate_best')
sch = load('mean-years-of-schooling-long-run', 'mf_youth_and_adults__15_64_years__average_years_of_education')
bd = pd.read_csv(R + 'births-and-deaths-projected-to-2100.csv'); bd = bd[bd.code.notna() & ~bd.code.astype(str).str.contains('_')]
births = bd.pivot_table(index='code', columns='year', values='births__sex_all__age_all__variant_estimates')
LAST = 2023
def at(tab, y):  # value in year y, interpolating over missing years
    if tab is None: return None
    cols = [c for c in tab.columns if c <= LAST]
    t = tab[cols].T.interpolate(limit_area='inside').bfill(limit=10).ffill(limit=10).T
    if y in t.columns: return t[y]
    return t[min(t.columns, key=lambda c: abs(c - y))]
def avg(tab, y0, y1):
    cols = [c for c in tab.columns if y0 - 10 <= c <= min(y1, LAST)]
    t = tab[cols].T.interpolate(limit_area='inside').bfill(limit=10).T
    return t[[c for c in t.columns if y0 <= c]].mean(axis=1)
GEN = {'boomers': 1955, 'genx': 1972, 'millennials': 1988, 'genz': 2005, 'alpha': 2016}
def year_table(y):
    df = pd.DataFrame({'le': at(le, y), 'cm': at(cm, y), 'gdp': avg(gdp, y, y + 17), 'dem': avg(dem, y, y + 17),
                       'sch': at(sch, min(y + 15, LAST)), 'b': at(births, y)}).dropna(subset=['le', 'cm', 'gdp', 'b'])
    w = df['b'] / df['b'].sum()
    def wpct(s, higher_better=True):  # births-weighted percentile of each country, missing -> neutral 50
        s2 = s if higher_better else -s; out = pd.Series(50.0, index=s.index)
        ok = s2.dropna(); o = ok.sort_values(); cw = w[o.index].cumsum() - w[o.index] / 2; cw = cw / w[ok.index].sum()
        out[o.index] = cw * 100; return out
    P = pd.DataFrame({'le': wpct(df['le']), 'cm': wpct(df['cm'], False), 'gdp': wpct(np.log(df['gdp'])), 'dem': wpct(df['dem']), 'sch': wpct(df['sch'])})
    df['score'] = P.mean(axis=1)
    o = df.score.sort_values(); cw = (w[o.index].cumsum() - w[o.index] / 2) * 100
    df['luckier_than'] = cw.reindex(df.index)
    return df
if __name__ == '__main__':
    T = {g: year_table(y) for g, y in GEN.items()}
    for c in ['USA', 'GBR', 'DNK', 'DEU', 'IND', 'CHN', 'NGA', 'BRA', 'KOR', 'JPN']:
        row = []
        for g in GEN:
            d = T[g]
            if c in d.index: row.append(f"{g}:{d.loc[c, 'luckier_than']:.0f}% le{d.loc[c, 'le']:.0f} cm{d.loc[c, 'cm']:.1f} gdp{d.loc[c, 'gdp']/1000:.0f}k")
        print(c, ' | '.join(row))
    print('coverage', {g: len(d) for g, d in T.items()})
    print('births covered %', {g: round(100 * d['b'].sum() / at(births, y).sum(), 1) for (g, d), y in zip(T.items(), GEN.values())})
    for g, d in T.items():
        w = d['b'] / d['b'].sum(); print('WORLD', g, 'le', round((d['le'] * w).sum(), 1), 'cm', round((d['cm'] * w).sum(), 1), 'gdp', round((d['gdp'] * w).sum()), 'dem', round((d['dem'] * w).sum(), 2), 'sch', round((d['sch'] * w).sum(), 1))
    out = {g: {c: {k: (None if pd.isna(v) else round(float(v), 2)) for k, v in d.loc[c, ['le', 'cm', 'gdp', 'dem', 'sch', 'luckier_than']].items()} for c in d.index} for g, d in T.items()}
    json.dump(out, open('gen_out.json', 'w'))
