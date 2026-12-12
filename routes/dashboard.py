from datetime import datetime, timedelta
from flask import Blueprint, render_template, session
from flask_login import login_required, current_user

from models.habits import DailyProgress
from models.study_session import StudySession
from models.gym import GymLog

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/dashboard")

GYM_PLAN_TITLES = {
    1: "Chest & Triceps",
    2: "Back & Biceps",
    3: "Legs & Squats",
    4: "Shoulders & Abs",
}


def get_ist_now():
    return datetime.utcnow() + timedelta(hours=5, minutes=30)


def format_duration(total_seconds):
    total_seconds = max(0, int(total_seconds or 0))
    hrs = total_seconds // 3600
    mins = (total_seconds % 3600) // 60
    if hrs > 0:
        return f"{hrs}h {mins}m"
    return f"{mins} mins"


def compute_today_score(log):
    if not log:
        return 0
    checks = [
        bool(getattr(log, "study", False)),
        bool(getattr(log, "gym", False)),
        bool(getattr(log, "running", False)),
        bool(getattr(log, "diet", False)),
        bool(getattr(log, "sleep", False)),
        bool(getattr(log, "bath", False)),
        not bool(getattr(log, "bad_habit", True)),
        not bool(getattr(log, "junk_food", True)),
        not bool(getattr(log, "social_media", True)),
        bool(getattr(log, "meditation", False)),
        bool(getattr(log, "learn_new", False)),
        bool(getattr(log, "insta_upload", False)),
        bool(getattr(log, "better_than_yesterday", False)),
    ]
    return round((sum(1 for c in checks if c) / len(checks)) * 100)


def get_record_date(obj):
    for attr in ("date", "log_date", "created_at"):
        val = getattr(obj, attr, None)
        if val is not None:
            return val.date() if hasattr(val, "date") else val
    return None


@dashboard_bp.route("/")
@login_required
def dashboard():
    now_ist = get_ist_now()
    today = now_ist.date()

    # 1. Today's Tasks Score
    today_log = None
    try:
        today_log = DailyProgress.query.filter_by(user_id=current_user.id, date=today).first()
    except Exception:
        pass
    today_score = compute_today_score(today_log)

    # 2. Study Timer
    study_secs = 0
    try:
        sessions = StudySession.query.filter_by(user_id=current_user.id).all()
        for s in sessions:
            if get_record_date(s) == today:
                dur = getattr(s, "duration", None)
                if dur is None:
                    dur = getattr(s, "seconds", None) or ((getattr(s, "minutes", 0) or 0) * 60)
                study_secs += int(dur or 0)
    except Exception:
        pass
    study_time_str = format_duration(study_secs)

    # 3. Running
    running_time_str = format_duration(0)

    # 4. Gym Day & Exercise Percentage (Safe for any GymLog schema)
    last_gym = None
    try:
        logs = GymLog.query.filter_by(user_id=current_user.id).order_by(GymLog.id.desc()).all()
        if logs:
            last_gym = logs[0]
    except Exception:
        pass

    next_gym_day = 1
    if last_gym:
        raw_day = getattr(last_gym, "day", None)
        if raw_day is None:
            raw_day = getattr(last_gym, "day_number", None)
        if isinstance(raw_day, int) and raw_day in GYM_PLAN_TITLES:
            if get_record_date(last_gym) == today:
                next_gym_day = raw_day
            else:
                next_gym_day = (raw_day % 4) + 1

    next_gym_title = GYM_PLAN_TITLES.get(next_gym_day, "Chest & Triceps")

    gym_pct = 0
    if last_gym and get_record_date(last_gym) == today:
        done_c = getattr(last_gym, "done_count", None)
        if done_c is None:
            done_c = getattr(last_gym, "completed_count", None)
        total_c = getattr(last_gym, "total_count", None)
        if total_c is None:
            total_c = getattr(last_gym, "total_exercises", None)

        if done_c is not None and total_c:
            gym_pct = round((done_c / total_c) * 100)
        elif session.get("last_gym_pct") is not None:
            gym_pct = int(session.get("last_gym_pct") or 0)

    return render_template(
        "dashboard/dashboard.html",
        today=today,
        today_log=today_log,
        today_score=today_score,
        study_time_str=study_time_str,
        running_time_str=running_time_str,
        next_gym_day=next_gym_day,
        next_gym_title=next_gym_title,
        gym_pct=gym_pct,
    )
