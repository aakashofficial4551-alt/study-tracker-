from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from flask_login import login_required, current_user

from extensions import db
from models.habits import DailyProgress

habits_bp = Blueprint("habits", __name__, url_prefix="/habits")

POSITIVE_HABIT_FIELDS = [
    "study",
    "gym",
    "running",
    "diet",
    "sleep",
    "bath",
    "meditation",
    "learn_new",
    "insta_upload",
    "better_than_yesterday",
]

NEGATIVE_HABIT_FIELDS = [
    "bad_habit",
    "junk_food",
    "social_media",
]


def get_ist_now():
    return datetime.utcnow() + timedelta(hours=5, minutes=30)


def calculate_task_percentage(log_obj):
    if not log_obj:
        return 0
    total = len(POSITIVE_HABIT_FIELDS) + len(NEGATIVE_HABIT_FIELDS)
    done = 0

    for field in POSITIVE_HABIT_FIELDS:
        if hasattr(log_obj, field) and bool(getattr(log_obj, field)):
            done += 1

    for field in NEGATIVE_HABIT_FIELDS:
        if hasattr(log_obj, field) and not bool(getattr(log_obj, field)):
            done += 1

    return round((done / total) * 100) if total > 0 else 0


@habits_bp.route("/", methods=["GET", "POST"])
@login_required
def daily_tracker():
    now_ist = get_ist_now()
    today = now_ist.date()
    today_key = today.strftime("%Y-%m-%d")

    log = None
    try:
        log = DailyProgress.query.filter_by(user_id=current_user.id, date=today).first()
    except Exception:
        log = None

    if request.method == "POST":
        if not log:
            log = DailyProgress(user_id=current_user.id, date=today)
            db.session.add(log)

        form_keys = set(request.form.keys())

        for field in POSITIVE_HABIT_FIELDS:
            if hasattr(log, field):
                try:
                    setattr(log, field, field in form_keys)
                except Exception:
                    pass

        for field in NEGATIVE_HABIT_FIELDS:
            if hasattr(log, field):
                try:
                    avoid_key = f"avoided_{field}"
                    if avoid_key in form_keys:
                        setattr(log, field, False)
                    elif field in form_keys:
                        val = str(request.form.get(field) or "").strip().lower()
                        setattr(log, field, val in ("1", "true", "on", "yes"))
                    else:
                        setattr(log, field, True)
                except Exception:
                    pass

        pct = calculate_task_percentage(log)
        for score_field in ("score", "completion_pct", "percentage"):
            if hasattr(log, score_field):
                try:
                    setattr(log, score_field, pct)
                except Exception:
                    pass

        db.session.commit()

        task_pct_map = dict(session.get("task_pct_by_date") or {})
        task_pct_map[today_key] = pct
        session["task_pct_by_date"] = task_pct_map
        session["today_task_pct"] = pct
        session.modified = True

        flash(f"Task saved ({pct}%).", "success")
        return redirect(url_for("habits.daily_tracker"))

    current_pct = calculate_task_percentage(log)
    if current_pct == 0:
        task_pct_map = session.get("task_pct_by_date") or {}
        if today_key in task_pct_map:
            current_pct = int(task_pct_map[today_key] or 0)

    return render_template(
        "habits/daily_tracker.html",
        today=today,
        log=log,
        today_log=log,
        task_pct=current_pct,
        today_score=current_pct,
    )
