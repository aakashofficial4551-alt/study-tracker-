from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from flask_login import login_required, current_user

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


@gym_bp.route("/", methods=["GET", "POST"])
@login_required
def index():
    now_ist = get_ist_now()

    try:
        day = int(request.values.get("day") or 1)
    except (TypeError, ValueError):
        day = 1
    if day not in GYM_DAYS:
        day = 1

    plan = GYM_DAYS[day]
    total_ex = len(plan["exercises"])

    if request.method == "POST":
        checked = request.form.getlist("completed_exercises")
        done_count = len(checked)
        pct = round((done_count / total_ex) * 100) if total_ex > 0 else 0

        date_str = (request.form.get("log_date") or "").strip()
        try:
            workout_dt = (
                datetime.strptime(date_str, "%Y-%m-%d").date()
                if date_str
                else now_ist.date()
            )
        except ValueError:
            workout_dt = now_ist.date()

        try:
            duration_val = max(0, int(request.form.get("duration_min") or 60))
        except (TypeError, ValueError):
            duration_val = 60

        notes_val = (request.form.get("notes") or "").strip()
        muscle_val = (request.form.get("muscle_group") or plan["title"]).strip() or plan["title"]

        entry = GymLog(
            user_id=current_user.id,
            workout_date=workout_dt,
            day_number=day,
            day_title=muscle_val,
            exercises_done=", ".join(checked),
            completed_count=done_count,
            total_count=total_ex,
            duration_mins=duration_val,
            notes=notes_val,
        )

        db.session.add(entry)
        db.session.commit()

        date_key = workout_dt.strftime("%Y-%m-%d")
        gym_pct_map = dict(session.get("gym_pct_by_date") or {})
        gym_pct_map[date_key] = pct
        session["gym_pct_by_date"] = gym_pct_map
        session["last_gym_pct"] = pct
        session.modified = True

        flash(f"Saved ({done_count}/{total_ex} - {pct}%).", "success")
        return redirect(url_for("gym.index", day=day))

    history = (
        GymLog.query
        .filter_by(user_id=current_user.id)
        .order_by(GymLog.workout_date.desc(), GymLog.id.desc())
        .limit(20)
        .all()
    )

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
    entry = GymLog.query.get(log_id)
    if entry and entry.user_id == current_user.id:
        db.session.delete(entry)
        db.session.commit()
        flash("Deleted.", "info")
    return redirect(url_for("gym.index"))
