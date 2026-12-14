# 🏹 Archery Performance Analytics

![Python](https://img.shields.io/badge/Python-3.12%2B-blue)
![pandas](https://img.shields.io/badge/pandas-data%20processing-150458)
![SQLite](https://img.shields.io/badge/SQLite-SQL%20window%20functions-003B57)
![scikit-learn](https://img.shields.io/badge/scikit--learn-machine%20learning-F7931E)
![Streamlit](https://img.shields.io/badge/Streamlit-web%20app-FF4B4B)
![MLOps](https://img.shields.io/badge/MLOps-versioned%20models%20%2B%20CI-2E7D32)

Archer-centred data product built from federation competition results. Final project (TFM) of the Master's in Data Science and AI at Evolve Academy.

---

## 🚀 Project Overview

Archery results are published as PDFs, scattered across competitions and formats. This project turns them into a pipeline and an application that answers, for each archer: *where did I finish, on which targets do I do better or worse than my group, and how am I evolving?*

It also gives judges tools for running a competition (ranking, elimination brackets, event log and official report) and lets archers record training sessions, even without mobile coverage.

A live demo of the offline-capable web prototype, with fictitious data only: https://incomparable-melba-cb1824.netlify.app (log in as `arquera`, `entrenador`, `juez` or `admin`; password `1234`).

---

## 🎯 Objectives

- Read heterogeneous competition PDFs and check them against the totals printed in the documents.
- Keep real identities out of the analysis layers (pseudonymisation with a private registry).
- Forecast the expected score per round, with a range, and flag results that deviate from it.
- Provide role-based screens for archers, coaches, judges and administrators.
- Cover the full model lifecycle: training, versioning, promotion, serving and drift monitoring.

---

## 🏗️ System Architecture

```
PDF files (federation results, score sheets)
        │
        ▼
   Raw  ──►  Silver (cleaned, quality-checked)  ──►  Gold (SQLite + SQL window functions)
                                                         │
              ┌──────────────────────────────────────────┼─────────────────────────┐
              ▼                                          ▼                         ▼
     Archer sheet and ranking                Score forecaster (ML)        Streamlit app + HTML/PWA prototype
```

More detail in [`docs/arquitectura.md`](docs/arquitectura.md).

---

## 🧠 Features

- Readers for several PDF formats (field/3D score sheets, results by class and division, regional federation formats); unknown or inconsistent files are excluded with a warning.
- Quality checks (maximum score per format, totals against the PDF) and a Raw → Silver → Gold flow.
- Archer sheet: position, points per round, expected score with range and evolution chart with period selector and own training sessions.
- Recording of training sessions with a keypad or by tapping the target (indoor, outdoor, NFAA, free practice), compared with the last five of the same format and distance.
- Judge tools: classification, elimination brackets (individual, team, mixed; sets or cumulative scoring), competition log and official report as PDF.
- Calendar with a month grid, venues and change or cancellation notices.
- Offline recording as a PWA, with JSON export and import into the main app.
- Optional rulebook assistant (retrieval over World Archery books, answers cite book, chapter and article).
- Privacy by design: consent, roles and a private name registry kept outside the repository.

---

## 🛠️ Main Technologies

- Python, pandas, NumPy, SciPy
- pdfplumber, pypdf, ReportLab
- SQLite and SQL
- scikit-learn
- Streamlit
- HTML, CSS and vanilla JavaScript (prototype and PWA with a service worker)
- Google Gemini and ChromaDB (optional assistant)
- pytest, ruff, GitHub Actions, MkDocs

---

## 📂 Project Structure

```
main.py            runs the whole pipeline
src/data/          PDF readers, source registry, database
src/processing/    quality checks and the Silver layer
src/security/      pseudonymisation, accounts, roles and consent
src/analysis/      Gold layer (SQL) and archer sheet
src/services/      screen logic without Streamlit: scoring, sessions, brackets, judge log, uploads, report PDF
src/ml/            score forecaster
src/mlops/         training, registry, drift monitoring
src/assistant/     optional rulebook assistant
src/ui/            HTML components used by the app (target, timer)
app/               Streamlit application
tools/             model commands, demo PDF generator, exports
data_demo/raw/     fictitious PDFs for the demo
docs/              documentation, course deliverables and the HTML/PWA prototype (docs/mockup/prototipo)
notebooks/         exploration and documentation notebooks (outputs cleared)
tests/             automated tests
```

---

## ⚙️ Installation

```bash
git clone https://github.com/Marta-Paras-Gutierrez/archery-performance-analytics-tfm.git
cd archery-performance-analytics-tfm
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install streamlit            # only for the web app
```

---

## ▶️ How to run

The repository contains **no real data**. Everything below runs on fictitious PDFs in `data_demo/raw/`.

```bash
python main.py --demo                              # builds the demo database
python main.py --demo --archer-id ADA-0001         # sheet of a fictitious archer
ARCHERY_DEMO=1 streamlit run app/streamlit_app.py  # web app (Windows PowerShell: $env:ARCHERY_DEMO=1)
python tools/train_model.py --synthetic            # trains the forecaster with invented data
python tools/promote_model.py                      # promotes the challenger if it improves on the champion
python tools/predict.py --archer-id ADA-0001 --division R --rounds 2   # batch inference
python tools/monitor_model.py                      # drift and range coverage after a new competition
pytest                                             # tests
```

The HTML prototype opens directly from `docs/mockup/prototipo/index.html` (fictitious data, password `1234`). Detailed instructions in Spanish: [`docs/guia_de_uso.md`](docs/guia_de_uso.md).

---

## 🧭 System Modules

| Module | Purpose |
|---|---|
| `src/data` | Reads PDFs and registers their sources |
| `src/processing` | Quality checks and Silver tables |
| `src/analysis` | Gold tables, ranking and archer sheet |
| `src/security` | Pseudonymised identities, accounts, roles, consent |
| `src/ml` and `src/mlops` | Forecaster, registry with champion/challenger, drift monitoring |
| `src/services` | Logic of each screen, testable without a UI |
| `app/streamlit_app.py` | Role-based web application |
| `docs/mockup/prototipo` | HTML prototype and offline PWA |

---

## 🧠 How It Works

1. PDFs are detected by content, read and checked against the totals printed in the document.
2. Names are replaced by an `archer_id`; the name–id mapping lives in a private folder that is never published.
3. Silver and Gold tables are built in SQLite; ranking and position use SQL window functions.
4. The forecaster estimates the expected score per round; the app shows it with a range and compares it with the real result.
5. Models are versioned with their data fingerprint and promoted only if they improve; drift is monitored after each new competition.

---

## 📊 Output Files

- `data/silver`, `data/gold` and `data/archery.db`: generated tables and database (not published).
- `models/score_forecaster/vNNN/`: `model.pkl`, `metrics.json`, `signature.json`, `data_snapshot.json` (data fingerprint), `run.json` (seed, parameters, versions) and model card; `registry.json` holds the `baseline`, `champion` and `challenger` aliases (generated locally). Inference is batch, with typed input and output.
- Official report in PDF generated from the judge's screen.
- `logs/tfm.log`: application log.

---

## 📌 Notes

- No real names, licence numbers, federation PDFs or API keys are included. Personal data stays in `data/private/`, ignored by Git.
- Federation results may not be republished; this is why the demo uses invented PDFs.
- The rulebook assistant needs the user's own copy of the World Archery books and a Gemini API key in a local `.env` file.
- The organisation emblem is not included: it is inserted by the judge when generating the report.

---

## 🔧 Configuration

- `ARCHERY_DEMO=1` runs the app on `data_demo/`.
- `GEMINI_API_KEY` in `.env` enables the rulebook assistant (optional).
- `.streamlit/config.toml` holds the theme.
- Deployment instructions: [`docs/desplegar_streamlit.md`](docs/desplegar_streamlit.md).

---

## 📌 Future Improvements

- Automatic synchronisation of offline sessions.
- Field and 3D formats in the Streamlit app and the PWA.
- Public holidays in the calendar and archers' own events.
- Evaluation of the rulebook assistant with real questions.

Full list in [`docs/trabajo_futuro.md`](docs/trabajo_futuro.md).

---

## 🎓 Academic Context

Final project (TFM) of the Master's in Data Science and AI, Evolve Academy (2026). The course deliverables are in [`docs/entregas/`](docs/entregas/).

---

## 📄 License

MIT. See [`LICENSE`](LICENSE).

---

## 👤 Author

Marta Paras Gutierrez
