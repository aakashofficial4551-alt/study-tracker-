from datetime import datetime, timedelta, date
from flask import Blueprint, render_template, session
from flask_login import login_required, current_user

from models.habits import DailyProgress
from models.study_session import StudySession
from models.gym import GymLog

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/dashboard")

MIN_TRACKER_DATE = date(2027, 1, 1)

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


def _extract_date(obj):
    for field in ("log_date", "workout_date", "date", "created_at"):
        val = getattr(obj, field, None)
        if val is not None:
            return val.date() if hasattr(val, "date") else val
    return None


def _session_duration_seconds(s):
    dur = getattr(s, "duration", None)
    if dur is None:
        dur = getattr(s, "seconds", None)
    if dur is None:
        dur = (getattr(s, "minutes", 0) or 0) * 60
    return int(dur or 0)


@dashboard_bp.route("/")
@login_required
def dashboard():
    now_ist = get_ist_now()
    today = now_ist.date()
    today_str = today.strftime("%Y-%m-%d")

    today_log = None
    today_score = 0
    try:
        today_log = DailyProgress.query.filter_by(
            user_id=current_user.id,
            log_date=today,
        ).first()

        if today_log is None:
            today_log = (
                DailyProgress.query
                .filter(
                    DailyProgress.user_id == current_user.id,
                    DailyProgress.log_date >= MIN_TRACKER_DATE,
                )
                .order_by(DailyProgress.log_date.desc(), DailyProgress.id.desc())
                .first()
            )

        if today_log is not None:
            if getattr(today_log, "score", None) is None and hasattr(today_log, "calculate_score"):
                today_log.calculate_score()
            today_score = int(round(float(getattr(today_log, "score", 0) or 0)))
    except Exception:
        today_log = None
        today_score = 0

    if today_score == 0:
        try:
            task_pct_map = session.get("task_pct_by_date") or {}
            if today_str in task_pct_map:
                today_score = int(task_pct_map[today_str] or 0)
            else:
                future_vals = [
                    int(v or 0)
                    for k, v in task_pct_map.items()
                    if k >= MIN_TRACKER_DATE.isoformat()
                ]
                if future_vals:
                    today_score = future_vals[-1]
        except Exception:
            pass

    study_secs = 0
    try:
        date_col = getattr(StudySession, "session_date", None) or getattr(StudySession, "date", None)
        if date_col is not None:
            rows = StudySession.query.filter(
                StudySession.user_id == current_user.id,
                date_col == today,
            ).all()
            study_secs = sum(_session_duration_seconds(s) for s in rows)
        else:
            cutoff = datetime.combine(today - timedelta(days=1), datetime.min.time())
            created_col = getattr(StudySession, "created_at", None)
            q = StudySession.query.filter(StudySession.user_id == current_user.id)
            if created_col is not None:
                q = q.filter(created_col >= cutoff)
            for s in q.all():
                if _extract_date(s) == today:
                    study_secs += _session_duration_seconds(s)
    except Exception:
        study_secs = 0

    study_time_str = format_duration(study_secs)
    running_time_str = format_duration(0)

    next_gym_day = 1
    gym_pct = 0
    try:
        recent_gym = (
            GymLog.query
            .filter_by(user_id=current_user.id)
            .order_by(GymLog.id.desc())
            .limit(15)
            .all()
        )
        last_gym = recent_gym[0] if recent_gym else None
        if last_gym:
            raw_day = getattr(last_gym, "day_number", None)
            if raw_day is None:
                raw_day = getattr(last_gym, "day", None)
            if isinstance(raw_day, int) and raw_day in GYM_PLAN_TITLES:
                if _extract_date(last_gym) == today:
                    next_gym_day = raw_day
                else:
                    next_gym_day = (raw_day % 4) + 1

            done_c = getattr(last_gym, "completed_count", None)
            if done_c is None:
                done_c = getattr(last_gym, "done_count", None)
            total_c = getattr(last_gym, "total_count", None)
            if done_c is not None and (total_c or 0) > 0:
                gym_pct = round((int(done_c or 0) / int(total_c)) * 100)
    except Exception:
        pass

    next_gym_title = GYM_PLAN_TITLES.get(next_gym_day, "Chest & Triceps")

    if gym_pct == 0:
        try:
            gym_pct_map = session.get("gym_pct_by_date") or {}
            if today_str in gym_pct_map:
                gym_pct = int(gym_pct_map[today_str] or 0)
            elif session.get("last_gym_pct") is not None:
                gym_pct = int(session.get("last_gym_pct") or 0)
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
