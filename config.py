"""Project-wide settings for the AGR-04 research application.

Everything that describes the research (titles, dataset, units, filter) lives
here so the Flask app, the pipeline and the paper all use the same wording.
Items marked  >>> CONFIRM <<<  must be checked against your approved dataset
verification before submission.
"""
from pathlib import Path

# ----------------------------------------------------------------------------
# Paths
# ----------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "outputs"
STATIC_OUT = OUTPUT_DIR / "static"          # exported PNG graphs
ANIM_OUT = OUTPUT_DIR / "animations"        # exported playable HTML animations
TABLE_OUT = OUTPUT_DIR / "tables"           # CSV / JSON numerical results

RAW_FILE = DATA_DIR / "Full Data Set.csv"   # original data: never modified
CLEAN_FILE = DATA_DIR / "Cleaned Data Set.csv"
RESULTS_FILE = TABLE_OUT / "results.json"   # cache read by the dashboard

# ----------------------------------------------------------------------------
# Project identity
# ----------------------------------------------------------------------------
STUDENT_NAME = "Segundo, Jermae B."
STUDENT_NUMBER = "TUPM-26-1952"
SECTION = "BSECE-1D"
TOPIC_ID = "AGR-04"
PILLAR = "Pillar 2 - Smart Agriculture"
TOPIC_NAME = "Micro Climate Volatility"

# >>> CONFIRM <<<  Final title should describe the analysis actually performed.
PROJECT_TITLE = (
    "Micro-Climate Volatility in a Tunnel Greenhouse: Temperature and Humidity "
    "Variability Across Sensor Locations and Fan/Wet-Wall States"
)
ENGINEERING_PROBLEM = (
    "Crops in a greenhouse respond to temperature and humidity, but those "
    "conditions are not uniform inside the structure and they change with the "
    "cooling system. This application quantifies how much temperature and "
    "relative humidity vary across the front, middle and back sensor locations, "
    "and compares that variability between fan / wet-wall operating states."
)

# >>> CONFIRM <<<  Fill these in from your approved dataset verification.
DATASET_NAME = "Temperature and Humidity Dataset of an East-Facing South African Greenhouse Tunnel"
DATASET_URL = "https://data.mendeley.com/datasets/54htxm94bv/2"
DATASET_PROVIDER = "Hull, Keegan; Mabitsela, Mosima; Phiri, Ethel; Booysen, MJ (2024), “Temperature and Humidity Dataset of an East-Facing South African Greenhouse Tunnel”, Mendeley Data, V2, doi: 10.17632/54htxm94bv.2"
DATASET_LICENSE = "CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)"

# ----------------------------------------------------------------------------
# Columns and units
# ----------------------------------------------------------------------------
DATE_COLUMN = "Date"
TIME_COLUMN = "Time"
GROUP_COLUMN = "Fan/Wet Wall State"
LOCATIONS = ["Front", "Middle", "Back"]
TEMPERATURE_COLUMNS = [f"Temperature {loc}" for loc in LOCATIONS]
HUMIDITY_COLUMNS = [f"Humidity {loc}" for loc in LOCATIONS]
NUMERIC_COLUMNS = TEMPERATURE_COLUMNS + HUMIDITY_COLUMNS

TEMP_UNIT = "°C"        # >>> CONFIRM <<<  unit documented by the data provider
HUMIDITY_UNIT = "%"     # relative humidity

# Physical plausibility limits used in the Clean stage (values outside are
# measurement errors, so they are excluded and counted).
TEMP_LIMITS = (-50.0, 70.0)
HUMIDITY_LIMITS = (0.0, 100.0)

# ----------------------------------------------------------------------------
# Unique filter  (Stage 3, applied after Standardize and before Clean)
# ----------------------------------------------------------------------------
# >>> CONFIRM <<<  The instructor must approve YOUR unique filter. Edit this
# block once it is approved; the label is shown on every page and in the paper.
# Supported conditions (all optional, combined with AND):
#   group_states : keep only these Fan/Wet Wall State labels, e.g. ["OFF"]
#   first_row / last_row : keep a contiguous block of rows (1-based, inclusive)
SUBSET_FILTER = {
    "label": "All records from the east-facing greenhouse tunnel "
             "(no additional restriction yet - awaiting approved filter)",
    "group_states": None,
    "first_row": None,
    "last_row": None,
}

# Zero readings are always flagged. Set True to also exclude them if your
# inspection (verify_dataset.py) shows they are sensor dropouts.
EXCLUDE_ZERO_READINGS = False

# ----------------------------------------------------------------------------
# Analysis settings
# ----------------------------------------------------------------------------
DDOF = 1                 # sample statistics (the data are a sample of conditions)
ROLLING_WINDOW = 30      # observations per rolling-volatility window
ANIMATION_FRAMES = 60    # frames per animation (keeps the HTML files small)
# ===== Added: zero-reading and date fixes (these later lines override earlier ones) =====
# Remove rows with a 0 in any sensor column (sensor dropouts; they distort SD, correlation, volatility).
EXCLUDE_ZERO_READINGS = True
# The raw Date column stores the DAY where the year should be (1931/12/22 = 31 Dec 2022).
# True = decode and verify the dates; falls back to row order if the check fails.
DECODE_DAY_FIRST_DATES = True
# Display names for the fan / wet-wall states (the file stores F and T).
GROUP_LABELS = {"F": "F (off)", "T": "T (on)"}


# ===== Unique filter (chosen by the student; the instructor no longer verifies datasets) =====
SUBSET_FILTER = {
    "label": "Period filter: 1 February to 30 April 2023 (all hours, both fan / wet-wall states)",
    "group_states": None,
    "first_row": None,
    "last_row": None,
    "date_from": "2023-02-01",   # included
    "date_to": "2023-05-01",     # excluded, so the last day kept is 30 April
}
