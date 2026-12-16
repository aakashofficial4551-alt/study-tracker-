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
    total = len(POSITIVE_HABIT_FIELDS) + len(NEGATIVE_HABIT_FIELDS)
    done = 0
    matched_any = False

    for field in POSITIVE_HABIT_FIELDS:
        if hasattr(log, field):
            matched_any = True
            if bool(getattr(log, field)):
                done += 1

    for field in NEGATIVE_HABIT_FIELDS:
        if hasattr(log, field):
            matched_any = True
            if not bool(getattr(log, field)):
                done += 1

    if matched_any and total > 0:
        return round((done / total) * 100)

    for score_field in ("score", "completion_pct", "percentage"):
        if hasattr(log, score_field) and getattr(log, score_field) is not None:
            return int(round(float(getattr(log, score_field) or 0)))

    return 0


def _extract_date(obj):
    for field in ("workout_date", "date", "log_date", "created_at"):
        val = getattr(obj, field, None)
        if val is not None:
            return val.date() if hasattr(val, "date") else val
    return None


@dashboard_bp.route("/")
@login_required
def dashboard():
    now_ist = get_ist_now()
    today = now_ist.date()
    today_str = today.strftime("%Y-%m-%d")

    today_log = None
    try:
        today_log = DailyProgress.query.filter_by(user_id=current_user.id, date=today).first()
    except Exception:
        today_log = None

    today_score = compute_today_score(today_log)
    if today_score == 0:
        try:
            task_pct_map = session.get("task_pct_by_date") or {}
            if today_str in task_pct_map:
                today_score = int(task_pct_map[today_str] or 0)
        except Exception:
            pass

    study_secs = 0
    try:
        for s in StudySession.query.filter_by(user_id=current_user.id).all():
            if _extract_date(s) == today:
                dur = getattr(s, "duration", None)
                if dur is None:
                    dur = getattr(s, "seconds", None)
                if dur is None:
                    dur = (getattr(s, "minutes", 0) or 0) * 60
                study_secs += int(dur or 0)
    except Exception:
        study_secs = 0

    study_time_str = format_duration(study_secs)
    running_time_str = format_duration(0)

    user_gym_logs = []
    try:
        user_gym_logs = (
            GymLog.query
            .filter_by(user_id=current_user.id)
            .order_by(GymLog.id.desc())
            .all()
        )
    except Exception:
        user_gym_logs = []

    last_gym = user_gym_logs[0] if user_gym_logs else None
    next_gym_day = 1
    if last_gym:
        raw_day = getattr(last_gym, "day_number", None)
        if raw_day is None:
            raw_day = getattr(last_gym, "day", None)
        if isinstance(raw_day, int) and raw_day in GYM_PLAN_TITLES:
            if _extract_date(last_gym) == today:
                next_gym_day = raw_day
            else:
                next_gym_day = (raw_day % 4) + 1

    next_gym_title = GYM_PLAN_TITLES.get(next_gym_day, "Chest & Triceps")

    gym_pct = 0
    today_gym = None
    for g in user_gym_logs:
        if _extract_date(g) == today:
            today_gym = g
            break

    if today_gym:
        done_c = getattr(today_gym, "completed_count", None)
        if done_c is None:
            done_c = getattr(today_gym, "done_count", None)
        total_c = getattr(today_gym, "total_count", None)
        if done_c is not None and (total_c or 0) > 0:
            gym_pct = round((int(done_c or 0) / int(total_c)) * 100)

    if gym_pct == 0:
        try:
            gym_pct_map = session.get("gym_pct_by_date") or {}
            if today_str in gym_pct_map:
                gym_pct = int(gym_pct_map[today_str] or 0)
        except Exception:
            pass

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
