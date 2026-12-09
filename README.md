# How Lucky Are You?

The birth lottery: a friendly estimate of where you landed among the world's 8 billion people, built on open data.

- `site/` – the website (static: `index.html` + `data.json`). Deployed on Vercel at https://howluckyareyou.org
- `pipeline/` – fetches all open data sources, builds the model and checks the result. See `pipeline/README.md` (Danish).
- `.github/workflows/update-data.yml` – runs the pipeline on the 1st of every month and commits a new `site/data.json` only if all checks pass. Vercel then redeploys automatically.

Data sources and licences are listed on the site under "How it works".
