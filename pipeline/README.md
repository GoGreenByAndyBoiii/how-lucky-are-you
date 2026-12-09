# How Lucky Are You? – dataopdatering

Ét script henter alle åbne kilder, bygger modellen og kontrollerer resultatet.

## Kør det
    pip install -r requirements.txt
    python run_all.py                  # alt fra bunden (ca. 15 min)
    python run_all.py --skip wid wiki  # genbrug de to tunge kilder
    python run_all.py --no-fetch       # byg kun ud fra det, der er hentet

Resultat i `out/`:
- `data.json` – filen, siden bruger
- `report.md` – status for hver kilde, fejl, advarsler, top/bund-lande og de største ændringer siden sidst

Hvis kontrollen finder alvorlige fejl (fx lande der mangler, ugyldige tal, eller at en typisk person ikke ligger midt i sit eget land), bliver den gamle `data.json` stående, og den nye gemmes som `data_failed.json`.

## Automatisk
`.github/workflows/update-data.yml` kører det hele den 1. i hver måned på GitHub (gratis) og gemmer `out/` som download. Læg mappen i et GitHub-repo, så kører det af sig selv. Kan også startes med knappen "Run workflow".

## Én kilde kræver hånd
INFORM (klimarisiko) afviser automatiske hentninger. Læg den nyeste Excel-fil fra drmkc.jrc.ec.europa.eu/inform-index i `raw/inform/` når der kommer en ny (ca. to gange om året). Indtil da bruges den seneste fil, og rapporten siger hvilken.

## Filer
| Fil | Hvad |
|---|---|
| fetch_sources.py | henter alle kilder til raw/ |
| wiki_visa.py | visumfrihed fra Wikipedia (CC BY-SA) |
| model.py | selve modellen |
| export_web.py | laver data.json |
| check.py | kontroller og rapport |
| run_all.py | kører det hele i rækkefølge |

Stier kan ændres med `HLAY_RAW` og `HLAY_OUT`.

## Licenser
Verdensbanken, ILO, UCDP, INFORM, WHR: CC BY 4.0 · FN/UNDP/UNODC: CC BY 3.0 IGO · V-Dem og Wikipedia: CC BY-SA · WID: afventer svar. Krediteringen står på metodesiden.
