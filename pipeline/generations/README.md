# Generations (side branch)

`gen.py` builds `site/gen.json` for the "Compare generations" page. It is separate from the main lottery model.

- Data: Our World in Data grapher CSVs (life expectancy, child mortality, Maddison GDP per capita, V-Dem electoral democracy, mean years of schooling, UN births). Download them into `raw/` as `h_<slug>.csv` (see the slugs in `gen.py`).
- Method: for each generation one birth year (1955, 1972, 1988, 2005, 2016). Each of the 5 indicators becomes a births-weighted world percentile for that year; the average decides where a typical baby born in each country ranked among all babies born worldwide that year.
- Housing costs are not included (no global data).
