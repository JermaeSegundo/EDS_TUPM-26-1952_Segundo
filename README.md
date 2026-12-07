# AGR-04 Micro Climate Volatility Analytics

**Topic ID:** AGR-04 (Pillar 2, Smart Agriculture)
**Author:** Jermae Segundo, TUPM-26-1952, BSECE-1D
**Course:** Computer Programming 1 Final Project, Technological University of the Philippines Manila

A Flask web application and research pipeline that measures how much temperature and relative humidity vary at the **front, middle and back** sensors of a tunnel greenhouse, and how readings differ between the two fan / wet-wall states. Users must sign up and sign in before they can see the dashboard, tables, graphs and animations.

## 1. Dataset

| Item | Detail |
|---|---|
| Name | Temperature and Humidity Dataset of an East-Facing South African Greenhouse Tunnel (Mendeley Data, V2) |
| Authors | Hull, K.; Mabitsela, M.; Phiri, E.; Booysen, M. J. |
| URL | https://data.mendeley.com/datasets/54htxm94bv/2 |
| DOI | 10.17632/54htxm94bv.2 |
| Companion article | Data in Brief 51:109633 (2023), doi 10.1016/j.dib.2023.109633 |
| License | **CC BY 4.0** (redistribution allowed with attribution; credit given above) |
| File used | `data/Full Data Set.csv` (45,832 rows; DHT22 sensors logged every 5 minutes) |

**Variables:** Temperature Front / Middle / Back (°C); Humidity Front / Middle / Back (% relative humidity); Fan/Wet Wall State (`F` or `T`, labelled "F (off)" and "T (on)" in the app; this encoding is inferred, not documented by the authors); date and time.

**Unique filter:** 1 February to 30 April 2023, all hours, both states. 24,979 rows are kept, and 194 rows with a zero (sensor dropout) reading are removed, leaving **24,785 analysed rows**. The filter is set in `config.py` (`SUBSET_FILTER`).

**Known data quirk:** the raw date column stores the day where the year should be (`1931/12/22` means 31 Dec 2022). The pipeline decodes and validates it automatically.

## 2. What is kept from Activity 10 and what is new

**Retained from Laboratory Activity 10:** Flask app structure, `base.html` and Jinja2 template inheritance, SQLAlchemy `User` model (`models.py`), WTForms registration and login forms (`forms.py`), password hashing, Flask-Login sessions, login-required protected pages, flash messages.

**New in this project:**
- Animated Sign In, Sign Up and Sign Out pages and a redesigned site layout.
- Protected Dashboard, Dataset and Methodology pages.
- An 8-stage pipeline in `analysis.py`: Load, Standardize, Filter, Clean, Analyze, Visualize, Present, Export.
- NumPy statistics: mean, median, sample SD and variance (ddof=1), adjusted skewness, IQR outlier flags, Pearson and Spearman correlation, gap-aware rolling-window volatility, spatial differences, group comparison.
- 3 static graphs and 2 playable animations, served only to signed-in users.
- Security: CSRF protection, POST-only logout, `no-store` cache headers, secret key kept out of the source.

## 3. Setup (Windows PowerShell)

Requires Python 3.12 or newer (tested with 3.14).

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process Bypass` first.
macOS / Linux: `source venv/bin/activate` instead of the activation line.

## 4. Secret key and database

Nothing needs to be configured for a normal run.
- **Secret key:** the app uses, in order, the `SECRET_KEY` environment variable, a `SECRET_KEY=...` line in a local `.env` file, or an automatically generated `instance/secret_key.txt`. To use your own key, create a `.env` file containing `SECRET_KEY=any-long-random-text`. Never commit `.env` or `instance/`.
- **Database:** the SQLite file `instance/app.db` and its tables are created automatically the first time the app starts. It begins empty (no accounts are shipped).

## 5. Launch

```powershell
flask --app app run
```

Open http://127.0.0.1:5000 in a browser. Stop the server with Ctrl+C.

## 6. Create an account and sign in

1. Click **Sign Up**, enter an email, a password of at least 8 characters, and the same password again to confirm, then press Create account.
2. You are sent to **Sign In**. Enter the same email and password.
3. After signing in you reach the Home page. Use the navigation bar for Dashboard, Dataset and Methodology.
4. **Sign out** (top right) ends the session and shows a confirmation page with a link back to Sign In. Protected pages then require signing in again.

Visiting `/dashboard` or any `/outputs/...` address while signed out redirects to Sign In.

## 7. Regenerate the analysis

1. Sign in and open **Dashboard**.
2. Press **Run analysis** (or **Refresh results**). A full run takes roughly 40 seconds because most of the time is spent rendering the animations.
3. The page reloads with updated tables, graphs and animations. The run time and row counts are shown at the top.

You can also run the pipeline without the web app: `python analysis.py`

If the CSV is missing or a column is wrong, the dashboard shows a readable error message instead of crashing.

## 8. Viewing the graphs and animations

- **Static graphs** (Dashboard, "Static graphs"): temperature distribution, variability box plots, correlation heatmap.
- **Animations** (Dashboard, "Playable animations"): *Rolling volatility* and *Cumulative scatter*. Use the **Play / Pause**, **Prev / Next**, **First / Last**, speed buttons and the slider, and choose Once, Loop or Reflect. The players work offline; no internet is needed.

## 9. Outputs (created by the pipeline)

```
data/Cleaned Data Set.csv        final cleaned dataset
outputs/static/                  3 PNG graphs
outputs/animations/              2 playable HTML animations
outputs/tables/                  results.json, cleaning summary, CSV tables
```

All of these are served only to signed-in users.

## 10. Project files

```
app.py            Flask setup, routes, authentication, protected output serving
models.py         User model (from Activity 10)
forms.py          Sign In / Sign Up forms (from Activity 10)
analysis.py       8-stage research pipeline
config.py         columns, units, limits, unique filter, group labels
templates/        base layout and one template per page
static/           CSS, JavaScript and images
data/             original and cleaned dataset
outputs/          generated graphs, animations and tables
requirements.txt  tested dependency versions
```

## 11. Known limitations

- One greenhouse, one season; findings do not generalise.
- The fan / wet-wall equipment is switched by a temperature setpoint, so the F / T comparison is descriptive and confounded by design. It does not show what the equipment achieves.
- The F = off, T = on labelling is inferred from the data and the dataset description.
- Zero readings (194 rows) are treated as sensor dropouts and removed.
- The Middle humidity sensor behaves differently from the other two (larger step changes, reads about 8 points lower); there is no calibration data to explain why.
- Readings are autocorrelated, so correlations describe the sample and no significance tests are reported.
- Rolling windows that contain a gap longer than 15 minutes are skipped (24,264 of 24,756 windows used).
- The app is for local use; it is not hardened for public deployment (Flask development server).

## 12. Credits

Dataset by Hull et al. (CC BY 4.0). Built on the Computer Programming 1 Laboratory Activity 10 manual. Libraries: Flask, Flask-Login, Flask-WTF, Flask-SQLAlchemy, NumPy, pandas, Matplotlib.
