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


@dashboard_bp.route("/")
@login_required
def dashboard():
    now_ist = get_ist_now()
    today = now_ist.date()

    today_log = DailyProgress.query.filter_by(user_id=current_user.id, date=today).first()
    today_score = compute_today_score(today_log)

    sessions = StudySession.query.filter_by(user_id=current_user.id).all()
    today_sessions = [
        s for s in sessions
        if getattr(s, "date", None) == today
        or (getattr(s, "created_at", None) and s.created_at.date() == today)
    ]
    study_secs = sum((getattr(s, "duration", 0) or 0) for s in today_sessions)
    study_time_str = format_duration(study_secs)

    running_secs = 0
    running_time_str = format_duration(running_secs)

    last_gym = (
        GymLog.query
        .filter_by(user_id=current_user.id)
        .order_by(GymLog.log_date.desc(), GymLog.id.desc())
        .first()
    )

    if last_gym and getattr(last_gym, "day_number", None) in GYM_PLAN_TITLES:
        if getattr(last_gym, "log_date", None) == today:
            next_gym_day = last_gym.day_number
        else:
            next_gym_day = (last_gym.day_number % 4) + 1
    else:
        next_gym_day = 1

    next_gym_title = GYM_PLAN_TITLES.get(next_gym_day, "Chest & Triceps")

    # Calculate Gym % ONLY from actual Gym exercise logs (never from Task checkbox)
    gym_pct = 0
    if last_gym and getattr(last_gym, "log_date", None) == today:
        done_c = getattr(last_gym, "done_count", None)
        total_c = getattr(last_gym, "total_count", None)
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
