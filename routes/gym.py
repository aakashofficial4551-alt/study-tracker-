from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from flask_login import login_required, current_user
from sqlalchemy import inspect, text

from extensions import db
from models.gym import GymLog

gym_bp = Blueprint("gym", __name__, url_prefix="/gym")

GYM_DAYS = {
    1: {
        "title": "Chest & Triceps",
        "exercises": [
            "Flat Bench Press",
            "Incline Dumbbell Press",
            "Chest Flys",
            "Cable Crossovers",
            "Tricep Pushdowns",
            "Overhead Tricep Extension",
            "Dips",
        ],
    },
    2: {
        "title": "Back & Biceps",
        "exercises": [
            "Lat Pulldowns",
            "Barbell Rows",
            "Seated Cable Rows",
            "T-Bar Row",
            "Barbell Bicep Curls",
            "Hammer Curls",
            "Concentration Curls",
        ],
    },
    3: {
        "title": "Legs & Squats",
        "exercises": [
            "Squats",
            "Leg Press",
            "Walking Lunges",
            "Leg Extensions",
            "Hamstring Curls",
            "Calf Raises",
        ],
    },
    4: {
        "title": "Shoulders & Abs",
        "exercises": [
            "Overhead Press",
            "Lateral Raises",
            "Front Raises",
            "Rear Delt Flys",
            "Shrugs",
            "Planks",
            "Crunches",
        ],
    },
}


def get_ist_now():
    return datetime.utcnow() + timedelta(hours=5, minutes=30)


def ensure_gym_columns():
    try:
        inspector = inspect(db.engine)
        if "gym_logs" not in inspector.get_table_names():
            return
        cols = {c["name"] for c in inspector.get_columns("gym_logs")}
        changed = False
        if "done_count" not in cols:
            db.session.execute(text("ALTER TABLE gym_logs ADD COLUMN done_count INTEGER DEFAULT 0"))
            changed = True
        if "total_count" not in cols:
            db.session.execute(text("ALTER TABLE gym_logs ADD COLUMN total_count INTEGER DEFAULT 0"))
            changed = True
        if changed:
            db.session.commit()
    except Exception:
        db.session.rollback()


def _set_if_exists(obj, field_names, value):
    for name in field_names:
        if hasattr(obj, name):
            try:
                setattr(obj, name, value)
                return True
            except Exception:
                pass
    return False


@gym_bp.route("/", methods=["GET", "POST"])
@login_required
def index():
    ensure_gym_columns()
    now_ist = get_ist_now()

    try:
        day = int(request.values.get("day") or 1)
    except ValueError:
        day = 1
    if day not in GYM_DAYS:
        day = 1

    plan = GYM_DAYS[day]
    total_ex = len(plan["exercises"])

    if request.method == "POST":
        checked = request.form.getlist("completed_exercises")
        done_count = len(checked)
        pct = round((done_count / total_ex) * 100) if total_ex > 0 else 0

        date_str = request.form.get("log_date")
        try:
            log_date = datetime.strptime(date_str, "%Y-%m-%d").date() if date_str else now_ist.date()
        except ValueError:
            log_date = now_ist.date()

        try:
            duration_val = int(request.form.get("duration_min") or 60)
        except ValueError:
            duration_val = 60

        notes_val = (request.form.get("notes") or "").strip()
        muscle_val = (request.form.get("muscle_group") or plan["title"]).strip()

        entry = GymLog()
        _set_if_exists(entry, ["user_id"], current_user.id)
        _set_if_exists(entry, ["day_number", "day"], day)
        _set_if_exists(entry, ["muscle_group", "muscle", "workout_type"], muscle_val)
        _set_if_exists(entry, ["log_date", "date"], log_date)
        _set_if_exists(entry, ["duration_min", "duration", "minutes"], duration_val)
        _set_if_exists(entry, ["notes"], notes_val)
        _set_if_exists(entry, ["done_count", "completed_count"], done_count)
        _set_if_exists(entry, ["total_count", "total_exercises"], total_ex)

        db.session.add(entry)
        db.session.commit()

        today_key = now_ist.strftime("%Y-%m-%d")
        gym_pct_map = session.get("gym_pct_by_date") or {}
        gym_pct_map[today_key] = pct
        session["gym_pct_by_date"] = gym_pct_map
        session["last_gym_pct"] = pct

        flash(f"Saved ({pct}%).", "success")
        return redirect(url_for("gym.index", day=day))

    history = []
    try:
        history = (
            GymLog.query
            .filter_by(user_id=current_user.id)
            .order_by(GymLog.id.desc())
            .limit(20)
            .all()
        )
    except Exception:
        history = []

    return render_template(
        "gym/index.html",
        gym_days=GYM_DAYS,
        day=day,
        history=history,
        today_str=now_ist.strftime("%Y-%m-%d"),
    )


@gym_bp.route("/delete/<int:log_id>", methods=["POST"])
@login_required
def delete_log(log_id):
    entry = GymLog.query.get_or_404(log_id)
    if getattr(entry, "user_id", None) == current_user.id:
        db.session.delete(entry)
        db.session.commit()
        flash("Deleted.", "info")
    return redirect(url_for("gym.index"))
