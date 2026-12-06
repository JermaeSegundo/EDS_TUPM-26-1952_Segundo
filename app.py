"""Engineering Data Analytics Web Application (AGR-04) - Flask entry point.

Continues Laboratory Activity 10: same Flask / Flask-WTF / Flask-SQLAlchemy /
Flask-Login structure, now protecting a research dashboard.

Run:   flask --app app run        (or)        python app.py
"""
import os
import secrets
import threading
from pathlib import Path
from urllib.parse import urljoin, urlparse

from flask import (Flask, abort, flash, redirect, render_template, request,
                   send_from_directory, url_for)
from flask_login import (LoginManager, current_user, login_required,
                         login_user, logout_user)
from flask_wtf.csrf import CSRFError, CSRFProtect
from jinja2 import Undefined
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

import analysis
import config as cfg
from forms import LoginForm, RegisterForm
from models import User, db

BASE_DIR = Path(__file__).resolve().parent


# -----------------------------------------------------------------------------
# Configuration - the secret key is NEVER stored in source code.
# Order: SECRET_KEY environment variable -> .env file -> instance/secret_key.txt
# (auto-generated on first run; instance/ is git-ignored).
# -----------------------------------------------------------------------------
def _read_dotenv(name):
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return None
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            if key.strip() == name:
                return value.strip().strip("'\"") or None
    return None


def load_secret_key(instance_path):
    key = os.environ.get("SECRET_KEY") or _read_dotenv("SECRET_KEY")
    if key:
        return key
    key_file = Path(instance_path) / "secret_key.txt"
    if key_file.exists():
        return key_file.read_text(encoding="utf-8").strip()
    key_file.parent.mkdir(parents=True, exist_ok=True)
    key = secrets.token_hex(32)
    key_file.write_text(key, encoding="utf-8")
    return key


app = Flask(__name__, instance_relative_config=True)
os.makedirs(app.instance_path, exist_ok=True)
app.config.update(
    SECRET_KEY=load_secret_key(app.instance_path),
    SQLALCHEMY_DATABASE_URI="sqlite:///" + os.path.join(app.instance_path, "app.db"),
    SQLALCHEMY_TRACK_MODIFICATIONS=False,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    WTF_CSRF_TIME_LIMIT=3600,          # CSRF tokens expire after 1 hour
    MAX_CONTENT_LENGTH=1 * 1024 * 1024,
)

csrf = CSRFProtect(app)
db.init_app(app)
with app.app_context():
    db.create_all()                    # empty account database on first run

login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Please sign in to open the research dashboard."
login_manager.login_message_category = "info"
login_manager.session_protection = "strong"

_analysis_lock = threading.Lock()      # one pipeline run at a time


@login_manager.user_loader
def load_user(user_id):
    try:
        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None


# -----------------------------------------------------------------------------
# Template helpers
# -----------------------------------------------------------------------------
@app.context_processor
def inject_project():
    return {"project": {
        "title": cfg.PROJECT_TITLE, "topic_id": cfg.TOPIC_ID, "topic_name": cfg.TOPIC_NAME,
        "pillar": cfg.PILLAR, "problem": cfg.ENGINEERING_PROBLEM, "student": cfg.STUDENT_NAME,
        "student_number": cfg.STUDENT_NUMBER, "section": cfg.SECTION, "dataset_name": cfg.DATASET_NAME,
        "dataset_url": cfg.DATASET_URL, "dataset_provider": cfg.DATASET_PROVIDER,
        "dataset_license": cfg.DATASET_LICENSE, "temp_unit": cfg.TEMP_UNIT,
        "humidity_unit": cfg.HUMIDITY_UNIT, "exclude_zero": cfg.EXCLUDE_ZERO_READINGS,
    }}


@app.template_filter("num")
def num_filter(value, digits=2):
    """Format numbers for tables; blanks and NaN show as a dash."""
    if value is None or isinstance(value, Undefined):
        return "-"          # missing key in an old cached results file
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return f"{value:,}"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return value
    return "-" if number != number else f"{number:,.{digits}f}"


@app.after_request
def no_store(response):
    """Stop the browser re-showing protected pages from cache after sign-out."""
    if request.endpoint != "static":
        response.headers["Cache-Control"] = "no-store"
    return response


def is_safe_next(target):
    if not target:
        return False
    host = urlparse(request.host_url)
    dest = urlparse(urljoin(request.host_url, target))
    return dest.scheme in ("http", "https") and host.netloc == dest.netloc


# -----------------------------------------------------------------------------
# Public pages
# -----------------------------------------------------------------------------
@app.route("/")
def home():
    return render_template("home.html", filter_rule=cfg.SUBSET_FILTER)


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/methodology")
def methodology():
    return render_template("methodology.html",
                           filter_rule=cfg.SUBSET_FILTER,
                           results=analysis.load_results())


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    form = RegisterForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        if User.query.filter_by(email=email).first():
            form.email.errors.append("That email is already registered. Try signing in instead.")
            return render_template("register.html", form=form)
        user = User(email=email, password=generate_password_hash(form.password.data))
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            form.email.errors.append("That email is already registered. Try signing in instead.")
            return render_template("register.html", form=form)
        flash("Account created. Please sign in.", "success")
        return redirect(url_for("login"))
    return render_template("register.html", form=form)


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.strip().lower()).first()
        if user and check_password_hash(user.password, form.password.data):
            login_user(user)
            target = request.args.get("next")
            return redirect(target if is_safe_next(target) else url_for("dashboard"))
        flash("Incorrect email or password. Please try again.", "error")
    return render_template("login.html", form=form)


@app.route("/logout", methods=["POST"])
def logout():
    """POST + CSRF token: a link or image on another site cannot sign you out."""
    logout_user()
    return redirect(url_for("signed_out"))


@app.route("/signed-out")
def signed_out():
    return render_template("signed_out.html")


# -----------------------------------------------------------------------------
# Protected research views
# -----------------------------------------------------------------------------
@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", results=analysis.load_results())


@app.route("/dataset")
@login_required
def dataset():
    return render_template("dataset.html", results=analysis.load_results(),
                           filter_rule=cfg.SUBSET_FILTER)


@app.route("/analysis/run", methods=["POST"])
@login_required
def run_analysis():
    destination = request.form.get("next")
    destination = destination if destination in ("dashboard", "dataset") else "dashboard"
    if not _analysis_lock.acquire(blocking=False):
        flash("An analysis run is already in progress. Please wait a moment.", "info")
        return redirect(url_for(destination))
    try:
        results = analysis.run_pipeline()
        meta = results["meta"]
        flash(f"Analysis complete: {meta['analysed_rows']:,} of {meta['source_rows']:,} rows analysed "
              f"in {meta['stage_seconds']['Total']} s.", "success")
    except analysis.PipelineError as err:
        flash(f"Analysis could not finish: {err}", "error")
    except (OSError, ValueError, KeyError) as err:
        app.logger.exception("Unexpected pipeline failure")
        flash(f"Unexpected processing error ({type(err).__name__}): {err}", "error")
    finally:
        _analysis_lock.release()
    return redirect(url_for(destination))


@app.route("/download/cleaned-data")
@login_required
def download_cleaned():
    """The final cleaned dataset produced by the pipeline (protected download)."""
    return send_from_directory(cfg.DATA_DIR, cfg.CLEAN_FILE.name, as_attachment=True)


OUTPUT_FOLDERS = {"static": cfg.STATIC_OUT, "animations": cfg.ANIM_OUT, "tables": cfg.TABLE_OUT}
OUTPUT_TYPES = {".png", ".html", ".csv", ".json"}


@app.route("/outputs/<folder>/<path:filename>")
@login_required
def research_output(folder, filename):
    """Serve generated graphs, animations and tables to signed-in users only."""
    base = OUTPUT_FOLDERS.get(folder)
    if base is None or Path(filename).suffix.lower() not in OUTPUT_TYPES:
        abort(404)
    return send_from_directory(base, filename, as_attachment=request.args.get("download") == "1")


# -----------------------------------------------------------------------------
# Readable error pages (no stack traces for users)
# -----------------------------------------------------------------------------
@app.errorhandler(CSRFError)
def handle_csrf(err):
    flash("Your form expired or was not valid. Please try again.", "error")
    return redirect(url_for("dashboard" if current_user.is_authenticated else "login"))


def _error_page(code, title, message):
    return render_template("error.html", code=code, title=title, message=message), code


@app.errorhandler(403)
def forbidden(_):
    return _error_page(403, "Access denied", "You do not have permission to open that page.")


@app.errorhandler(404)
def not_found(_):
    return _error_page(404, "Page not found", "That page or file does not exist.")


@app.errorhandler(405)
def not_allowed(_):
    return _error_page(405, "Action not allowed", "That page cannot be opened this way.")


@app.errorhandler(413)
def too_large(_):
    return _error_page(413, "Request too large", "The submitted data was too large.")


@app.errorhandler(500)
def server_error(_):
    return _error_page(500, "Something went wrong",
                       "The server hit an unexpected problem. Details were written to the server log.")


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
