# AGR-04 Micro Climate Volatility - Greenhouse Analytics Web App
Jermae Segundo - TUPM-26-1952 - Computer Programming 1 Final Project

Flask application (continues Laboratory Activity 10) that analyses temperature and humidity
volatility in a tunnel greenhouse across Front / Middle / Back sensors and fan / wet-wall states.

## Setup (Windows PowerShell)
    python -m venv venv
    venv\Scripts\Activate.ps1
    pip install -r requirements.txt

## Dataset
Put the approved CSV files in `data/` (the original is never modified):
    data/Full Data Set.csv
Fill in the dataset name, URL, provider and license, and the approved unique filter, in `config.py`
(search for `CONFIRM`).

## Run
    flask --app app run
Open http://127.0.0.1:5000 -> Sign up -> Sign in -> Dashboard -> **Run analysis**.
The first run creates an empty account database (`instance/app.db`) and a secret key
(`instance/secret_key.txt`). To use your own key, copy `.env.example` to `.env`.

You can also run the pipeline alone: `python analysis.py`

## Outputs (created by the pipeline, served only to signed-in users)
    data/Cleaned Data Set.csv
    outputs/static/       3 PNG graphs
    outputs/animations/   2 playable HTML animations (Play / Pause)
    outputs/tables/       CSV tables, cleaning_summary.json, results.json

## Files
    app.py        routes, authentication, protected output serving
    analysis.py   8-stage pipeline (Load, Standardize, Filter, Clean, Analyze, Visualize, Export)
    config.py     project text, columns, units, limits, unique filter
    models.py / forms.py / templates/ / static/
