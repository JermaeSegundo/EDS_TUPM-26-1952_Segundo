"""AGR-04 Micro Climate Volatility - research data pipeline.

This module has no Flask code. It can be run on its own
(``python analysis.py``) or called from the web app (``run_pipeline()``).

Stages (see the project instructions, section VI-B):
    1 Load  ->  2 Standardize  ->  3 Filter  ->  4 Clean  ->
    5 Analyze  ->  6 Visualize  ->  7 Present (Flask)  ->  8 Export
"""
from __future__ import annotations

import hashlib
import json
import platform
import time
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # no GUI needed; safe inside a web server
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.animation import FuncAnimation  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
import re  # noqa: E402

import config as cfg  # noqa: E402

matplotlib.rcParams["animation.embed_limit"] = 80  # MB, for HTML animations

TEMPS = cfg.TEMPERATURE_COLUMNS
HUMS = cfg.HUMIDITY_COLUMNS
NUMS = cfg.NUMERIC_COLUMNS
GROUP = cfg.GROUP_COLUMN
LOC_COLORS = {"Front": "#e07a1f", "Middle": "#2a9d8f", "Back": "#5b5fc7"}


class PipelineError(Exception):
    """An expected data problem with a message that is safe to show the user."""


def _unit(column: str) -> str:
    return cfg.TEMP_UNIT if column.startswith("Temperature") else cfg.HUMIDITY_UNIT


def _location(column: str) -> str:
    return column.split()[-1]


# =============================================================================
# STAGE 1 - LOAD
# =============================================================================
def load_data(path: Path | str | None = None) -> pd.DataFrame:
    """Read the approved dataset and verify that the required columns exist."""
    path = Path(path or cfg.RAW_FILE)
    if not path.exists():
        raise PipelineError(
            f"Dataset file '{path.name}' was not found in the data/ folder. "
            "Copy the approved CSV there (see README.md)."
        )
    try:
        df = pd.read_csv(path)
    except pd.errors.EmptyDataError:
        raise PipelineError(f"The dataset file '{path.name}' is empty.") from None
    except (pd.errors.ParserError, UnicodeDecodeError) as exc:
        raise PipelineError(f"The dataset file could not be read as CSV: {exc}") from None

    df.columns = df.columns.str.strip()  # stray spaces in headers only
    required = [cfg.DATE_COLUMN, cfg.TIME_COLUMN, GROUP] + NUMS
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise PipelineError(f"The dataset is missing required column(s): {', '.join(missing)}.")
    return df


# =============================================================================
# STAGE 2 - STANDARDIZE
# =============================================================================
def standardize_data(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Convert numeric fields, normalise group labels, record failures.

    The raw dates are never overwritten. If they can be decoded and verified
    (see _decode_dates) a "Timestamp" column is added; row order stays the time axis.
    """
    df = df.copy()
    failures = {}
    for col in NUMS:
        before_missing = int(df[col].isna().sum())
        df[col] = pd.to_numeric(df[col], errors="coerce")
        failures[col] = int(df[col].isna().sum()) - before_missing

    df[GROUP] = df[GROUP].astype("string").str.strip().str.upper()

    stamps = (df[cfg.DATE_COLUMN].astype(str).str.strip() + " "
              + df[cfg.TIME_COLUMN].astype(str).str.strip())
    parsed = pd.to_datetime(stamps, errors="coerce", format="mixed")
    years = parsed.dt.year.dropna().astype(int).value_counts().sort_index()

    info = {
        "numeric_conversion_failures": failures,
        "date_parse_failures": int(parsed.isna().sum()),
        "raw_year_counts": {str(k): int(v) for k, v in years.items()},
        "date_decoded": False,
        "time_axis_note": (
            "Calendar dates in the source file could not be verified, so they are "
            "not used for ordering; observations are indexed by row order."
        ),
    }

    decoded = _decode_dates(df) if getattr(cfg, "DECODE_DAY_FIRST_DATES", True) else None
    if decoded is not None:
        stamp, details = decoded
        df["Timestamp"] = stamp.dt.strftime("%Y-%m-%d %H:%M:%S")
        info.update(details)
        info["date_decoded"] = True
        info["time_axis_note"] = (
            "The raw Date column stores the day of the month where the year should be "
            "(for example 1931/12/22 means 31 December 2022), so the raw 'years' are not real years. "
            "The dates were decoded as day / month / year and checked: "
            f"{details['period_start']} to {details['period_end']} ({details['span_days']} days), "
            f"{details['steps_5min_pct']}% of steps between consecutive rows are 4 to 6 minutes. "
            "Statistics still use row order, which this check shows is time order."
        )
    return df, info


def _decode_dates(df: pd.DataFrame):
    """Try to read 'D/M/Y' dates that were saved as 'Y/M/D' (day stored in the year slot).

    Returns (timestamps, details) only when every date decodes to a valid calendar
    date AND the decoded timestamps never go backwards (row order = time order).
    Otherwise returns None and the pipeline keeps using plain row order.
    """
    raw = df[cfg.DATE_COLUMN].astype(str).str.strip()
    parts = raw.str.extract(r"^(\d{1,4})/(\d{1,2})/(\d{1,2})$").astype("float")
    if parts.isna().any().any():
        return None
    first, month, yy = parts[0], parts[1], parts[2]
    day = first.where(first < 100, first % 100)
    cal = pd.to_datetime(pd.DataFrame({"year": 2000 + yy, "month": month, "day": day}),
                         errors="coerce")
    clock = pd.to_timedelta(df[cfg.TIME_COLUMN].astype(str).str.strip(), errors="coerce")
    stamp = cal + clock
    if stamp.isna().any():
        return None
    steps = stamp.diff().dropna().dt.total_seconds()
    if len(steps) == 0 or (steps < 0).any():
        return None
    return stamp, {
        "date_layout": "day/month/year stored in a year/month/day-looking field",
        "period_start": stamp.iloc[0].strftime("%d %b %Y"),
        "period_end": stamp.iloc[-1].strftime("%d %b %Y"),
        "span_days": int((stamp.iloc[-1] - stamp.iloc[0]).days) + 1,
        "median_step_seconds": float(steps.median()),
        "steps_5min_pct": round(float(((steps >= 240) & (steps <= 360)).mean() * 100), 1),
        "gaps_over_15min": int((steps > 900).sum()),
        "largest_gap_hours": round(float(steps.max() / 3600), 1),
    }
    return df, info


# =============================================================================
# STAGE 3 - FILTER
# =============================================================================
def filter_data(df: pd.DataFrame, rule: dict | None = None) -> tuple[pd.DataFrame, dict]:
    """Apply the approved unique filter and report what was retained."""
    rule = rule or cfg.SUBSET_FILTER
    rows_before = len(df)
    applied = []
    out = df

    first, last = rule.get("first_row"), rule.get("last_row")
    if first or last:
        lo = (first or 1) - 1
        hi = last or len(out)
        out = out.iloc[lo:hi]
        applied.append(f"rows {lo + 1}-{min(hi, rows_before)}")

    d_from, d_to = rule.get("date_from"), rule.get("date_to")
    if (d_from or d_to) and "Timestamp" not in out.columns:
        raise PipelineError("The filter uses dates, but the Date column could not be decoded.")
    if d_from:
        out = out[out["Timestamp"] >= str(d_from)]
        applied.append(f"date from {d_from}")
    if d_to:
        out = out[out["Timestamp"] < str(d_to)]
        applied.append(f"date before {d_to}")

    states = rule.get("group_states")
    if states:
        wanted = [str(s).strip().upper() for s in states]
        out = out[out[GROUP].isin(wanted)]
        applied.append(f"{GROUP} in {wanted}")

    if out.empty:
        raise PipelineError("The approved filter retained no rows (empty subset).")

    info = {
        "label": rule.get("label", "No filter"),
        "conditions_applied": applied or ["none (all rows retained)"],
        "stage": "Stage 3, after Standardize and before Clean",
        "rows_before": rows_before,
        "rows_after": len(out),
    }
    return out.reset_index(drop=True), info


# =============================================================================
# STAGE 4 - CLEAN
# =============================================================================
def clean_data(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Remove duplicates / missing / impossible values; flag zeros and outliers.

    Rules (documented in the paper and on the Dataset page):
      * exact duplicate rows are removed (genuine duplicate records);
      * rows with a missing sensor value or group label are dropped, because
        imputing values would hide exactly the variability being studied;
      * readings outside physical limits are measurement errors and removed;
      * zero readings are sensor dropouts (see config.py) and are removed by default;
      * statistical outliers (IQR rule) are flagged only, never removed here.
    """
    flow = [("Rows entering Clean", len(df))]
    out = df.copy()

    duplicates = int(out.duplicated().sum())
    out = out.drop_duplicates().copy()
    flow.append(("After removing exact duplicates", len(out)))

    missing_per_col = {c: int(out[c].isna().sum()) for c in NUMS + [GROUP]}
    out = out.dropna(subset=NUMS + [GROUP]).copy()
    flow.append(("After dropping rows with missing values", len(out)))

    invalid_per_col = {}
    bad = pd.Series(False, index=out.index)
    for col in TEMPS:
        mask = ~out[col].between(*cfg.TEMP_LIMITS)
        invalid_per_col[col] = int(mask.sum())
        bad |= mask
    for col in HUMS:
        mask = ~out[col].between(*cfg.HUMIDITY_LIMITS)
        invalid_per_col[col] = int(mask.sum())
        bad |= mask
    out = out[~bad].copy()
    flow.append(("After removing values outside physical limits", len(out)))

    zero_per_col = {c: int((out[c] == 0).sum()) for c in NUMS}
    zero_rows = int((out[NUMS] == 0).any(axis=1).sum())
    if cfg.EXCLUDE_ZERO_READINGS:
        out = out[~(out[NUMS] == 0).any(axis=1)].copy()
        flow.append(("After removing rows with zero readings", len(out)))

    out = out.reset_index(drop=True)
    labels = getattr(cfg, "GROUP_LABELS", {}) or {}
    if labels:
        out[GROUP] = out[GROUP].astype(str).map(lambda v: labels.get(v, v))
    if len(out) < max(cfg.ROLLING_WINDOW + 1, 10):
        raise PipelineError(
            f"Only {len(out)} valid observations remain after cleaning; "
            f"at least {max(cfg.ROLLING_WINDOW + 1, 10)} are needed."
        )

    summary = {
        "rows_entering_clean": flow[0][1],
        "duplicate_rows_removed": duplicates,
        "missing_values_by_column": missing_per_col,
        "rows_removed_for_missing_values": flow[1][1] - flow[2][1],
        "out_of_range_values_by_column": invalid_per_col,
        "rows_removed_out_of_range": flow[2][1] - flow[3][1],
        "zero_readings_by_column": zero_per_col,
        "rows_with_any_zero_reading": zero_rows,
        "zero_rows_excluded": bool(cfg.EXCLUDE_ZERO_READINGS),
        "rows_removed_zero_readings": zero_rows if cfg.EXCLUDE_ZERO_READINGS else 0,
        "final_rows": len(out),
        "row_flow": [{"stage": s, "rows": n} for s, n in flow],
        "rules": [
            "Exact duplicate rows removed.",
            "Rows with a missing sensor value or group label dropped (no imputation).",
            f"Temperature outside {cfg.TEMP_LIMITS[0]} to {cfg.TEMP_LIMITS[1]} {cfg.TEMP_UNIT} "
            f"or humidity outside {cfg.HUMIDITY_LIMITS[0]} to {cfg.HUMIDITY_LIMITS[1]} "
            f"{cfg.HUMIDITY_UNIT} removed as impossible.",
            ("Rows with a zero reading in any sensor column are removed as sensor dropouts "
             "(a 0 degC or 0 % reading sits next to normal values and is not physical here)."
             if cfg.EXCLUDE_ZERO_READINGS else
             "Zero readings flagged and kept (they can be valid)."),
            "Statistical outliers (IQR rule) are flagged and kept.",
        ],
    }
    return out, summary


# =============================================================================
# STAGE 5 - ANALYZE
# =============================================================================
def _skewness(x: np.ndarray) -> float:
    """Adjusted Fisher-Pearson sample skewness G1 (same as pandas .skew())."""
    n = len(x)
    if n < 3:
        return float("nan")
    d = x - x.mean()
    m2 = np.mean(d ** 2)
    if m2 == 0:
        return float("nan")
    g1 = np.mean(d ** 3) / m2 ** 1.5
    return float(g1 * np.sqrt(n * (n - 1)) / (n - 2))


def _corr(a: np.ndarray, b: np.ndarray) -> float:
    """Pearson r; NaN if either variable is constant (undefined)."""
    if len(a) < 3 or np.std(a) == 0 or np.std(b) == 0:
        return float("nan")
    return float(np.corrcoef(a, b)[0, 1])


def _stamps(df: pd.DataFrame):
    """Decoded timestamps (pandas Series) or None when the dates could not be verified."""
    if "Timestamp" not in df.columns:
        return None
    ts = pd.to_datetime(df["Timestamp"], errors="coerce")
    return None if ts.isna().any() else ts.reset_index(drop=True)


def _step_ok(df: pd.DataFrame) -> np.ndarray:
    """True for each step between consecutive rows that is no longer than MAX_GAP_SECONDS."""
    ts = _stamps(df)
    if ts is None:
        return np.ones(max(len(df) - 1, 0), dtype=bool)
    limit = getattr(cfg, "MAX_GAP_SECONDS", 900)
    return (ts.diff().dt.total_seconds().to_numpy()[1:] <= limit)


def _window_mask(df: pd.DataFrame, window: int) -> np.ndarray:
    """True for rolling windows whose consecutive readings contain no gap longer than the limit."""
    ok = _step_ok(df)
    if window < 2:
        return np.ones(len(df) - window + 1, dtype=bool)
    return np.lib.stride_tricks.sliding_window_view(ok, window - 1).all(axis=1)


def _rolling_std(x: np.ndarray, window: int, mask: np.ndarray | None = None) -> np.ndarray:
    """Sample standard deviation over a sliding window (NumPy only).

    Windows flagged False in `mask` (they span a data gap) are returned as NaN.
    """
    windows = np.lib.stride_tricks.sliding_window_view(x, window)
    out = windows.std(axis=1, ddof=cfg.DDOF)
    return out if mask is None else np.where(mask, out, np.nan)


def calculate_statistics(df: pd.DataFrame) -> pd.DataFrame:
    """Descriptive statistics and distribution measures for each sensor."""
    rows = []
    for col in NUMS:
        x = df[col].to_numpy(dtype=float)
        q1, q3 = np.percentile(x, [25, 75])
        rows.append({
            "Variable": col, "Unit": _unit(col), "Count": len(x),
            "Mean": np.mean(x), "Median": np.median(x),
            "Std Dev": np.std(x, ddof=cfg.DDOF), "Variance": np.var(x, ddof=cfg.DDOF),
            "Min": np.min(x), "Max": np.max(x), "Range": np.ptp(x),
            "IQR": q3 - q1, "Skewness": _skewness(x),
        })
    return pd.DataFrame(rows)


def detect_outliers(df: pd.DataFrame) -> pd.DataFrame:
    """Flag outliers with the 1.5 x IQR rule. Nothing is excluded."""
    rows = []
    for col in NUMS:
        x = df[col].to_numpy(dtype=float)
        q1, q3 = np.percentile(x, [25, 75])
        iqr = q3 - q1
        lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        below, above = int(np.sum(x < lo)), int(np.sum(x > hi))
        rows.append({
            "Variable": col, "Unit": _unit(col), "Q1": q1, "Q3": q3, "IQR": iqr,
            "Lower Fence": lo, "Upper Fence": hi, "Below": below, "Above": above,
            "Flagged": below + above, "Flagged %": 100 * (below + above) / len(x),
        })
    return pd.DataFrame(rows)


def calculate_correlations(df: pd.DataFrame) -> dict:
    """Pearson matrix, Spearman (rank) matrix and temperature-humidity pairs."""
    values = df[NUMS].to_numpy(dtype=float)
    ranks = df[NUMS].rank(method="average").to_numpy(dtype=float)
    k = len(NUMS)
    pearson = np.full((k, k), np.nan)
    spearman = np.full((k, k), np.nan)
    for i in range(k):
        for j in range(k):
            pearson[i, j] = _corr(values[:, i], values[:, j])
            spearman[i, j] = _corr(ranks[:, i], ranks[:, j])
    pairs = []
    for loc in cfg.LOCATIONS:
        t, h = df[f"Temperature {loc}"].to_numpy(float), df[f"Humidity {loc}"].to_numpy(float)
        tr, hr = df[f"Temperature {loc}"].rank().to_numpy(float), df[f"Humidity {loc}"].rank().to_numpy(float)
        pairs.append({"Location": loc, "n": len(t), "Pearson r": _corr(t, h),
                      "Spearman rho": _corr(tr, hr)})
    return {
        "pearson": pd.DataFrame(pearson, index=NUMS, columns=NUMS),
        "spearman": pd.DataFrame(spearman, index=NUMS, columns=NUMS),
        "pairs": pd.DataFrame(pairs),
    }


def calculate_volatility(df: pd.DataFrame) -> dict:
    """Micro-climate volatility: spread over time and between locations."""
    window = cfg.ROLLING_WINDOW
    mask, ok = _window_mask(df, window), _step_ok(df)
    rows = []
    for col in NUMS:
        x = df[col].to_numpy(dtype=float)
        roll = _rolling_std(x, window, mask)
        rows.append({
            "Variable": col, "Unit": _unit(col),
            "Std Dev": np.std(x, ddof=cfg.DDOF),
            "Mean |change| per step": np.mean(np.abs(np.diff(x))[ok]),
            "Rolling SD mean": np.nanmean(roll),
            "Rolling SD max": np.nanmax(roll),
        })
    gradients = []
    for quantity, cols in (("Temperature", TEMPS), ("Humidity", HUMS)):
        for a, b in (("Front", "Middle"), ("Middle", "Back"), ("Front", "Back")):
            d = df[f"{quantity} {a}"].to_numpy(float) - df[f"{quantity} {b}"].to_numpy(float)
            gradients.append({
                "Difference": f"{quantity} {a} - {b}", "Unit": _unit(cols[0]),
                "Mean": np.mean(d), "Median": np.median(d),
                "Std Dev": np.std(d, ddof=cfg.DDOF), "n": len(d),
            })
    return {"temporal": pd.DataFrame(rows), "gradients": pd.DataFrame(gradients)}


def compare_groups(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compare the Fan/Wet Wall states: sizes and per-variable statistics."""
    sizes = df[GROUP].value_counts().rename_axis("Group").reset_index(name="n")
    sizes["Share %"] = 100 * sizes["n"] / sizes["n"].sum()
    sizes = sizes.sort_values("Group").reset_index(drop=True)
    if len(sizes) < 2:
        raise PipelineError(
            f"Group comparison needs at least two '{GROUP}' groups in the filtered data; "
            f"found {len(sizes)}. Adjust the filter in config.py."
        )
    rows = []
    for state, part in df.groupby(GROUP):
        for col in NUMS:
            x = part[col].to_numpy(float)
            rows.append({
                "Group": state, "Variable": col, "Unit": _unit(col), "n": len(x),
                "Mean": np.mean(x), "Median": np.median(x),
                "Std Dev": np.std(x, ddof=cfg.DDOF) if len(x) > cfg.DDOF else np.nan,
            })
    return sizes, pd.DataFrame(rows)


# =============================================================================
# STAGE 6 - VISUALIZE (static graphs + animations)
# =============================================================================
def _style(ax):
    ax.grid(alpha=0.25)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)


def plot_temperature_distribution(df: pd.DataFrame, path: Path) -> None:
    """Q: How does the temperature distribution differ across sensor locations?"""
    fig, ax = plt.subplots(figsize=(9, 5.2), dpi=150)
    lo, hi = df[TEMPS].min().min(), df[TEMPS].max().max()
    for col in TEMPS:
        ax.hist(df[col], bins=30, range=(lo, hi), alpha=0.5,
                label=f"{_location(col)} (n={len(df)})", color=LOC_COLORS[_location(col)])
    ax.set_title("Distribution of Greenhouse Air Temperature by Sensor Location")
    ax.set_xlabel(f"Temperature ({cfg.TEMP_UNIT})")
    ax.set_ylabel("Number of observations")
    ax.legend(title="Sensor location")
    _style(ax)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_variability_boxplots(df: pd.DataFrame, path: Path) -> None:
    """Q: How variable are temperature and humidity at each location?"""
    fig, axes = plt.subplots(1, 2, figsize=(10, 5.2), dpi=150)
    for ax, cols, label in ((axes[0], TEMPS, f"Temperature ({cfg.TEMP_UNIT})"),
                            (axes[1], HUMS, f"Relative humidity ({cfg.HUMIDITY_UNIT})")):
        box = ax.boxplot([df[c] for c in cols], tick_labels=cfg.LOCATIONS, whis=1.5,
                         patch_artist=True, flierprops={"markersize": 2, "alpha": 0.4})
        for patch, loc in zip(box["boxes"], cfg.LOCATIONS):
            patch.set_facecolor(LOC_COLORS[loc])
            patch.set_alpha(0.6)
        ax.set_xlabel("Sensor location")
        ax.set_ylabel(label)
        _style(ax)
    fig.suptitle("Variability of Temperature and Humidity by Sensor Location "
                 "(whiskers = 1.5 x IQR)")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_correlation_heatmap(pearson: pd.DataFrame, path: Path) -> None:
    """Q: Which sensor readings move together (linear association)?"""
    fig, ax = plt.subplots(figsize=(8.5, 7), dpi=150)
    im = ax.imshow(np.ma.masked_invalid(pearson.to_numpy()), cmap="coolwarm", vmin=-1, vmax=1)
    fig.colorbar(im, ax=ax, label="Pearson correlation coefficient r (unitless)")
    ax.set_xticks(range(len(NUMS)), NUMS, rotation=45, ha="right")
    ax.set_yticks(range(len(NUMS)), NUMS)
    for i in range(len(NUMS)):
        for j in range(len(NUMS)):
            v = pearson.iloc[i, j]
            ax.text(j, i, "n/a" if np.isnan(v) else f"{v:.2f}", ha="center", va="center",
                    fontsize=8, color="black")
    ax.set_title("Correlation Between Greenhouse Sensor Readings")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)



_BUTTON_LABELS = {
    "fa fa-minus": "Slower", "fa fa-fast-backward": "|&lt; First", "fa fa-step-backward": "&lt; Prev",
    "fa fa-play fa-flip-horizontal": "&lt; Reverse", "fa fa-pause": "Pause", "fa fa-play": "Play",
    "fa fa-step-forward": "Next &gt;", "fa fa-fast-forward": "Last &gt;|", "fa fa-plus": "Faster",
}


def _offline_player(html: str) -> str:
    """Matplotlib's HTML player loads button icons from a CDN. Replace the icons
    with text labels so Play / Pause work with no internet connection."""
    html = re.sub(r'<link\s+rel="stylesheet"\s+href="https://maxcdn[^>]*>', "", html)
    for cls, label in _BUTTON_LABELS.items():
        html = html.replace(f'<i class="{cls}"></i>', label)
    css = ("<style>button{width:auto!important;height:auto!important;white-space:nowrap;"
           "padding:6px 12px;margin:2px;font-size:14px;cursor:pointer;"
           "border:1px solid #888;border-radius:6px;background:#f3f6f4}"
           "button:hover{background:#dfeee6}</style>")
    return css + html


def _html_page(title: str, body: str) -> str:
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'>"
            f"<title>{title}</title><meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<style>body{margin:0;padding:8px;background:#fff;font-family:system-ui,sans-serif;"
            "text-align:center}</style></head><body>" + body + "</body></html>")


def animate_rolling_volatility(df: pd.DataFrame, path: Path) -> dict:
    """Animation 1: rolling standard deviation revealed along the sequence.

    Frame variable: date and time of the latest reading (chronological; falls back to
    observation number when the dates could not be verified), window = ROLLING_WINDOW. Axes are fixed so scale never changes between frames.
    """
    window = cfg.ROLLING_WINDOW
    ts = _stamps(df)
    mask = _window_mask(df, window)
    x_all = (ts.iloc[window - 1:].to_numpy() if ts is not None else np.arange(window, len(df) + 1))
    series = {c: _rolling_std(df[c].to_numpy(float), window, mask) for c in NUMS}

    fig, (ax_t, ax_h) = plt.subplots(2, 1, figsize=(8, 5.4), dpi=60, sharex=True)
    lines = {}
    for ax, cols, ylab in ((ax_t, TEMPS, f"Rolling SD of temperature ({cfg.TEMP_UNIT})"),
                           (ax_h, HUMS, f"Rolling SD of humidity ({cfg.HUMIDITY_UNIT})")):
        top = max(float(np.nanmax(series[c])) for c in cols) * 1.1 or 1.0
        ax.set_ylim(0, top)
        ax.set_xlim(x_all[0], x_all[-1])
        ax.set_ylabel(ylab, fontsize=8)
        _style(ax)
        for c in cols:
            (lines[c],) = ax.plot([], [], color=LOC_COLORS[_location(c)], lw=1.2, label=_location(c))
        ax.legend(handles=[Line2D([0], [0], color=LOC_COLORS[_location(c)], lw=2, label=_location(c))
                           for c in cols], loc="upper right", fontsize=8, ncol=3)
    if ts is not None:
        ax_h.xaxis.set_major_formatter(mdates.ConciseDateFormatter(mdates.AutoDateLocator()))
        ax_h.set_xlabel(f"Date (rolling window = {window} consecutive readings; gaps over "
                        f"{getattr(cfg, 'MAX_GAP_SECONDS', 900) // 60} min are left blank)", fontsize=8)
    else:
        ax_h.set_xlabel(f"Observation number (row order; window = {window} observations)", fontsize=8)
    title = fig.suptitle("", fontsize=10)

    frame_points = np.unique(np.linspace(1, len(x_all), cfg.ANIMATION_FRAMES).astype(int))

    def update(k):
        for c, line in lines.items():
            line.set_data(x_all[:k], series[c][:k])
        if ts is not None:
            when = pd.Timestamp(x_all[k - 1])
            title.set_text(f"Rolling volatility - {pd.Timestamp(x_all[0]):%d %b %Y} to {when:%d %b %Y %H:%M} "
                           f"(reading {k + window - 1:,} of {len(df):,})")
        else:
            title.set_text(f"Rolling volatility - observations 1 to {x_all[k - 1]} of {len(df)}")
        return list(lines.values())

    fig.tight_layout(rect=(0, 0, 1, 0.95))
    anim = FuncAnimation(fig, update, frames=frame_points, interval=100, blit=False)
    html = anim.to_jshtml(fps=10, default_mode="loop")
    plt.close(fig)
    path.write_text(_html_page("Rolling volatility animation", _offline_player(html)), encoding="utf-8")
    return {"frames": int(len(frame_points)), "window": window}


def animate_cumulative_scatter(df: pd.DataFrame, path: Path) -> dict:
    """Animation 2: temperature vs humidity (Middle sensor), accumulating by row order.

    Points are coloured by Fan/Wet Wall state. Axes are fixed across frames.
    """
    x = df["Humidity Middle"].to_numpy(float)
    y = df["Temperature Middle"].to_numpy(float)
    states = sorted(df[GROUP].astype(str).unique())
    palette = plt.get_cmap("tab10")
    state_color = {s: palette(i % 10) for i, s in enumerate(states)}
    colors = np.array([state_color[s] for s in df[GROUP].astype(str)])

    fig, ax = plt.subplots(figsize=(8, 5.4), dpi=60)
    px, py = (np.ptp(x) or 1) * 0.05, (np.ptp(y) or 1) * 0.05
    ax.set_xlim(x.min() - px, x.max() + px)
    ax.set_ylim(y.min() - py, y.max() + py)
    ax.set_xlabel(f"Relative humidity - Middle sensor ({cfg.HUMIDITY_UNIT})", fontsize=9)
    ax.set_ylabel(f"Temperature - Middle sensor ({cfg.TEMP_UNIT})", fontsize=9)
    _style(ax)
    counts = df[GROUP].astype(str).value_counts()
    ax.legend(handles=[Patch(color=state_color[s], label=f"{s} (n={counts[s]})") for s in states],
              title=GROUP, fontsize=8, loc="best")
    scat = ax.scatter([], [], s=7, linewidths=0)
    ts = _stamps(df)
    title = ax.set_title("", fontsize=10)
    frame_points = np.unique(np.linspace(max(1, len(df) // cfg.ANIMATION_FRAMES),
                                         len(df), cfg.ANIMATION_FRAMES).astype(int))

    def update(k):
        scat.set_offsets(np.column_stack([x[:k], y[:k]]))
        scat.set_facecolor(colors[:k])
        if ts is not None:
            title.set_text(f"Readings from {ts.iloc[0]:%d %b %Y} to {ts.iloc[k - 1]:%d %b %Y %H:%M} "
                           f"({k:,} of {len(df):,})")
        else:
            title.set_text(f"Cumulative observations 1 to {k} of {len(df)} (row order)")
        return (scat,)

    update(len(df))  # longest title first, so tight_layout leaves room for it
    fig.tight_layout()
    anim = FuncAnimation(fig, update, frames=frame_points, interval=100, blit=False)
    html = anim.to_jshtml(fps=10, default_mode="loop")
    plt.close(fig)
    path.write_text(_html_page("Cumulative temperature-humidity animation", _offline_player(html)), encoding="utf-8")
    return {"frames": int(len(frame_points)), "groups": states}


# =============================================================================
# INTERPRETATION  (sentences are generated from the computed numbers)
# =============================================================================
def _strength(r: float) -> str:
    a = abs(r)
    word = "weak" if a < 0.3 else "moderate" if a < 0.7 else "strong"
    return f"{word} {'positive' if r > 0 else 'negative'}"


def build_interpretations(r: dict) -> dict:
    """Plain-language findings tied to the numbers; no causal claims."""
    stats = pd.DataFrame(r["tables"]["descriptive_statistics"])
    out = pd.DataFrame(r["tables"]["outlier_analysis"])
    pairs = pd.DataFrame(r["tables"]["temperature_humidity_pairs"])
    groups = pd.DataFrame(r["tables"]["group_comparison"])
    sizes = pd.DataFrame(r["tables"]["group_sizes"])
    n = r["cleaning"]["final_rows"]
    text = {}

    def extreme(quantity, key, fn):
        part = stats[stats["Variable"].str.startswith(quantity)]
        row = part.loc[getattr(part[key], fn)()]
        return row

    t_hi, t_lo = extreme("Temperature", "Std Dev", "idxmax"), extreme("Temperature", "Std Dev", "idxmin")
    h_hi, h_lo = extreme("Humidity", "Std Dev", "idxmax"), extreme("Humidity", "Std Dev", "idxmin")
    text["statistics"] = (
        f"Across {n:,} cleaned observations, temperature varies most at the "
        f"{_location(t_hi['Variable'])} sensor (SD = {t_hi['Std Dev']:.2f} {cfg.TEMP_UNIT}) and least at the "
        f"{_location(t_lo['Variable'])} sensor (SD = {t_lo['Std Dev']:.2f} {cfg.TEMP_UNIT}). Relative humidity "
        f"varies most at the {_location(h_hi['Variable'])} sensor (SD = {h_hi['Std Dev']:.2f} {cfg.HUMIDITY_UNIT}) "
        f"and least at the {_location(h_lo['Variable'])} sensor (SD = {h_lo['Std Dev']:.2f} {cfg.HUMIDITY_UNIT}). "
        "Standard deviation and variance are sample statistics (ddof = 1); variance is in squared units."
    )
    skew_min, skew_max = stats["Skewness"].min(), stats["Skewness"].max()
    gap = (stats["Mean"] - stats["Median"]).abs().max()
    text["distribution"] = (
        f"Skewness ranges from {skew_min:.2f} to {skew_max:.2f} (adjusted Fisher-Pearson). Values near 0 "
        f"indicate a roughly symmetric distribution. The largest mean-median difference is {gap:.2f} (in that "
        "variable's own units); where the difference is small, the mean and median describe the typical value alike."
    )
    total_flag = int(out["Flagged"].sum())
    worst = out.loc[out["Flagged"].idxmax()]
    text["outliers"] = (
        f"The 1.5 x IQR rule flagged {total_flag:,} readings across the six variables "
        f"(most at {worst['Variable']}: {int(worst['Flagged']):,}, {worst['Flagged %']:.1f}%). These are "
        "statistical flags only. They may reflect real operating events, sensor problems or valid variation, "
        "so they were kept in the analysis."
    )
    valid = pairs.dropna(subset=["Pearson r"])
    if valid.empty:
        text["correlation"] = ("Correlation is undefined here because at least one variable is constant "
                               "in the retained data.")
    else:
        top = valid.loc[valid["Pearson r"].abs().idxmax()]
        text["correlation"] = (
            f"Temperature and humidity at the {top['Location']} sensor show a {_strength(top['Pearson r'])} "
            f"linear association (Pearson r = {top['Pearson r']:.2f}, Spearman rho = {top['Spearman rho']:.2f}, "
            f"n = {int(top['n']):,}). This describes association, not causation. Consecutive readings are "
            "not independent, so the coefficients describe this sample rather than supporting a significance test."
        )
    labels = ", ".join(f"{g} (n={int(c):,})" for g, c in zip(sizes["Group"], sizes["n"]))
    pivot = groups[groups["Variable"] == "Temperature Middle"].set_index("Group")
    if len(pivot) >= 2:
        hi_g, lo_g = pivot["Std Dev"].idxmax(), pivot["Std Dev"].idxmin()
        text["groups"] = (
            f"Groups compared: {labels}. At the Middle sensor, temperature varies most when the state is "
            f"{hi_g} (SD = {pivot.loc[hi_g, 'Std Dev']:.2f} {cfg.TEMP_UNIT}) and least when it is {lo_g} "
            f"(SD = {pivot.loc[lo_g, 'Std Dev']:.2f} {cfg.TEMP_UNIT}). States are not assigned at random, "
            "so differences may also reflect when each state was used."
        )
    else:
        text["groups"] = f"Groups compared: {labels}."
    text["animation_rolling"] = (
        f"Each frame adds more of the sequence. The lines show the standard deviation of the previous "
        f"{cfg.ROLLING_WINDOW} observations at each sensor location (temperature in {cfg.TEMP_UNIT}, humidity in "
        f"{cfg.HUMIDITY_UNIT}); higher lines mean less stable conditions. Frame variable: date and time of "
        "the latest reading (chronological order). Axis scales are fixed; gaps in the record are left blank."
    )
    text["animation_scatter"] = (
        "Each frame adds more observations from the Middle sensor, plotted as humidity against temperature "
        "and coloured by the fan / wet-wall state. Frame variable: cumulative number of readings, in chronological order, "
        "with the date of the latest reading shown in the title. "
        "Axis scales are fixed so the cloud grows in place."
    )
    return text


# =============================================================================
# STAGE 8 - EXPORT
# =============================================================================
def _records(df: pd.DataFrame) -> list:
    return json.loads(df.to_json(orient="records"))  # NaN -> null


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def export_results(clean: pd.DataFrame, results: dict, frames: dict) -> None:
    """Write cleaned data, tables, summary and cache file."""
    cfg.TABLE_OUT.mkdir(parents=True, exist_ok=True)
    clean.to_csv(cfg.CLEAN_FILE, index=False)
    t = results["tables"]
    for name, rows in t.items():
        pd.DataFrame(rows).to_csv(cfg.TABLE_OUT / f"{name}.csv", index=False)
    (cfg.TABLE_OUT / "cleaning_summary.json").write_text(
        json.dumps({"standardize": results["standardize"], "filter": results["filter"],
                    "cleaning": results["cleaning"]}, indent=2), encoding="utf-8")
    cfg.RESULTS_FILE.write_text(json.dumps(results, indent=2), encoding="utf-8")


# =============================================================================
# MAIN PIPELINE
# =============================================================================
def run_pipeline(raw_path: Path | str | None = None) -> dict:
    """Run all stages for the approved dataset and return the results dict."""
    timings, t_start = {}, time.perf_counter()

    def timed(name, fn, *a, **k):
        t0 = time.perf_counter()
        value = fn(*a, **k)
        timings[name] = round(time.perf_counter() - t0, 3)
        return value

    raw_file = Path(raw_path or cfg.RAW_FILE)
    raw = timed("1 Load", load_data, raw_file)
    std, std_info = timed("2 Standardize", standardize_data, raw)
    sub, filter_info = timed("3 Filter", filter_data, std)
    clean, clean_info = timed("4 Clean", clean_data, sub)

    def analyze():
        corr = calculate_correlations(clean)
        sizes, groups = compare_groups(clean)
        vol = calculate_volatility(clean)
        return {
            "descriptive_statistics": calculate_statistics(clean),
            "outlier_analysis": detect_outliers(clean),
            "correlation_pearson": corr["pearson"].reset_index(names="Variable"),
            "correlation_spearman": corr["spearman"].reset_index(names="Variable"),
            "temperature_humidity_pairs": corr["pairs"],
            "volatility_temporal": vol["temporal"],
            "spatial_gradients": vol["gradients"],
            "group_sizes": sizes,
            "group_comparison": groups,
        }, corr["pearson"]

    tables, pearson = timed("5 Analyze", analyze)

    for folder in (cfg.STATIC_OUT, cfg.ANIM_OUT, cfg.TABLE_OUT, cfg.DATA_DIR):
        folder.mkdir(parents=True, exist_ok=True)

    def visualize():
        plot_temperature_distribution(clean, cfg.STATIC_OUT / "temperature_distribution.png")
        plot_variability_boxplots(clean, cfg.STATIC_OUT / "variability_boxplots.png")
        plot_correlation_heatmap(pearson, cfg.STATIC_OUT / "correlation_heatmap.png")
        a1 = animate_rolling_volatility(clean, cfg.ANIM_OUT / "rolling_volatility.html")
        a2 = animate_cumulative_scatter(clean, cfg.ANIM_OUT / "cumulative_scatter.html")
        return {"rolling_volatility": a1, "cumulative_scatter": a2}

    frames = timed("6 Visualize", visualize)

    results = {
        "meta": {
            "topic_id": cfg.TOPIC_ID, "title": cfg.PROJECT_TITLE,
            "run_at": datetime.now().isoformat(timespec="seconds"),
            "source_file": raw_file.name, "source_sha256": _sha256(raw_file),
            "source_rows": int(len(raw)), "analysed_rows": int(len(clean)),
            "stage_seconds": timings, "python": platform.python_version(),
            "numpy": np.__version__, "pandas": pd.__version__, "matplotlib": matplotlib.__version__,
            "ddof": cfg.DDOF, "rolling_window": cfg.ROLLING_WINDOW,
            "skewness_definition": "adjusted Fisher-Pearson sample skewness (G1)",
            "correlation_method": "Pearson r (linear) with Spearman rho (rank) as a robustness check",
        },
        "standardize": std_info, "filter": filter_info, "cleaning": clean_info,
        "tables": {k: _records(v) for k, v in tables.items()},
        "preview": _records(clean.head(20)),
        "volatility": {
            "max_gap_minutes": getattr(cfg, "MAX_GAP_SECONDS", 900) // 60,
            "windows_total": int(len(_window_mask(clean, cfg.ROLLING_WINDOW))),
            "windows_used": int(_window_mask(clean, cfg.ROLLING_WINDOW).sum()),
        },
        "animations": frames,
        "files": {
            "static": sorted(p.name for p in cfg.STATIC_OUT.glob("*.png")),
            "animations": sorted(p.name for p in cfg.ANIM_OUT.glob("*.html")),
        },
    }
    results["interpretations"] = build_interpretations(results)
    t0 = time.perf_counter()
    export_results(clean, results, frames)
    timings["8 Export"] = round(time.perf_counter() - t0, 3)
    timings["Total"] = round(time.perf_counter() - t_start, 3)
    results["meta"]["stage_seconds"] = timings
    cfg.RESULTS_FILE.write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


def load_results() -> dict | None:
    """Return the cached results written by the last run, or None."""
    try:
        return json.loads(cfg.RESULTS_FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None


if __name__ == "__main__":
    try:
        res = run_pipeline()
    except PipelineError as err:
        print(f"PIPELINE ERROR: {err}")
        raise SystemExit(1)
    m = res["meta"]
    print(f"Done. {m['analysed_rows']:,} of {m['source_rows']:,} rows analysed "
          f"in {m['stage_seconds']['Total']} s. Results: {cfg.RESULTS_FILE}")
