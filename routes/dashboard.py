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
    today_str = today.strftime("%Y-%m-%d")

    today_log = DailyProgress.query.filter_by(user_id=current_user.id, date=today).first()
    today_score = compute_today_score(today_log)

    study_secs = 0
    try:
        for s in StudySession.query.filter_by(user_id=current_user.id).all():
            s_date = getattr(s, "date", None) or (
                s.created_at.date() if getattr(s, "created_at", None) else None
            )
            if s_date == today:
                dur = getattr(s, "duration", None)
                if dur is None:
                    dur = getattr(s, "seconds", None) or ((getattr(s, "minutes", 0) or 0) * 60)
                study_secs += int(dur or 0)
    except Exception:
        pass

    study_time_str = format_duration(study_secs)
    running_time_str = format_duration(0)

    last_gym = (
        GymLog.query
        .filter_by(user_id=current_user.id)
        .order_by(GymLog.workout_date.desc(), GymLog.id.desc())
        .first()
    )

    next_gym_day = 1
    if last_gym and last_gym.day_number in GYM_PLAN_TITLES:
        if last_gym.workout_date == today:
            next_gym_day = last_gym.day_number
        else:
            next_gym_day = (last_gym.day_number % 4) + 1

    next_gym_title = GYM_PLAN_TITLES.get(next_gym_day, "Chest & Triceps")

    gym_pct = 0
    today_gym = (
        GymLog.query
        .filter_by(user_id=current_user.id, workout_date=today)
        .order_by(GymLog.id.desc())
        .first()
    )
    if today_gym and (today_gym.total_count or 0) > 0:
        gym_pct = round(((today_gym.completed_count or 0) / today_gym.total_count) * 100)
    else:
        gym_pct_map = session.get("gym_pct_by_date") or {}
        if today_str in gym_pct_map:
            gym_pct = int(gym_pct_map[today_str] or 0)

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
