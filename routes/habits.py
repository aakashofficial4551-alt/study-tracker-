from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from flask_login import login_required, current_user

from extensions import db
from models.habits import DailyProgress, ensure_habit_columns

habits_bp = Blueprint(
    "habits",
    __name__,
    url_prefix="/daily"
)

_HABIT_SCHEMA_READY = False


def ensure_habit_schema_once():
    global _HABIT_SCHEMA_READY
    if _HABIT_SCHEMA_READY:
        return
    ensure_habit_columns()
    _HABIT_SCHEMA_READY = True


def get_ist_today():
    return (datetime.utcnow() + timedelta(hours=5, minutes=30)).date()


def calculate_streak_from_logs(logs, today_date):
    if not logs:
        return 0
    log_dates = {log.log_date for log in logs if log.log_date}
    streak = 0
    check_date = today_date if today_date in log_dates else today_date - timedelta(days=1)
    while check_date in log_dates:
        streak += 1
        check_date -= timedelta(days=1)
    return streak


def build_period_stats(all_logs, today_date, days_count):
    start_date = today_date - timedelta(days=days_count - 1)
    period_logs = [l for l in all_logs if l.log_date and start_date <= l.log_date <= today_date]
    logged_days = len(period_logs)

    if logged_days == 0:
        return {
            "days_window": days_count,
            "logged_days": 0,
            "avg_score": 0,
            "study_days": 0,
            "gym_days": 0,
            "running_days": 0,
            "diet_days": 0,
            "sleep_days": 0,
            "bath_days": 0,
            "learn_new_days": 0,
            "meditation_days": 0,
            "insta_days": 0,
            "better_days": 0,
            "diary_days": 0,
            "record_video_days": 0,
            "walking_30m_days": 0,
            "typing_practice_days": 0,
            "prayer_days": 0,
            "hair_care_days": 0,
            "home_workout_days": 0,
            "water_5l_days": 0,
            "clean_bad_habit": 0,
            "clean_junk_food": 0,
            "clean_social_media": 0,
            "clean_no_game": 0,
            "total_study_hrs": 0.0,
            "total_gym_mins": 0,
            "total_run_mins": 0,
            "avg_sleep_hrs": 0.0,
            "total_sm_mins": 0,
        }

    return {
        "days_window": days_count,
        "logged_days": logged_days,
        "avg_score": round(sum(l.score or 0 for l in period_logs) / logged_days),
        "study_days": sum(1 for l in period_logs if l.study),
        "gym_days": sum(1 for l in period_logs if l.gym),
        "running_days": sum(1 for l in period_logs if l.running),
        "diet_days": sum(1 for l in period_logs if l.diet),
        "sleep_days": sum(1 for l in period_logs if l.sleep),
        "bath_days": sum(1 for l in period_logs if l.bath),
        "learn_new_days": sum(1 for l in period_logs if l.learn_new),
        "meditation_days": sum(1 for l in period_logs if l.meditation),
        "insta_days": sum(1 for l in period_logs if l.insta_upload),
        "better_days": sum(1 for l in period_logs if l.better_than_yesterday),
        "diary_days": sum(1 for l in period_logs if getattr(l, "diary", False)),
        "record_video_days": sum(1 for l in period_logs if getattr(l, "record_video", False)),
        "walking_30m_days": sum(1 for l in period_logs if getattr(l, "walking_30m", False)),
        "typing_practice_days": sum(1 for l in period_logs if getattr(l, "typing_practice", False)),
        "prayer_days": sum(1 for l in period_logs if getattr(l, "prayer", False)),
        "hair_care_days": sum(1 for l in period_logs if getattr(l, "hair_care", False)),
        "home_workout_days": sum(1 for l in period_logs if getattr(l, "home_workout", False)),
        "water_5l_days": sum(1 for l in period_logs if getattr(l, "water_5l", False)),
        "clean_bad_habit": sum(1 for l in period_logs if not l.bad_habit),
        "clean_junk_food": sum(1 for l in period_logs if not l.junk_food),
        "clean_social_media": sum(1 for l in period_logs if not l.social_media),
        "clean_no_game": sum(1 for l in period_logs if not getattr(l, "no_game", True)),
        "total_study_hrs": round(sum(l.study_hours or 0 for l in period_logs), 1),
        "total_gym_mins": sum(l.gym_mins or 0 for l in period_logs),
        "total_run_mins": sum(l.running_mins or 0 for l in period_logs),
        "avg_sleep_hrs": round(sum(l.sleep_hours or 0 for l in period_logs) / logged_days, 1),
        "total_sm_mins": sum(l.social_media_mins or 0 for l in period_logs),
    }


@habits_bp.route("/")
@login_required
def daily_tracker():
    ensure_habit_schema_once()
    today = get_ist_today()
    date_str = request.args.get("date")

    try:
        selected_date = (
            datetime.strptime(date_str, "%Y-%m-%d").date()
            if date_str
            else today
        )
    except ValueError:
        selected_date = today

    cutoff_date = today - timedelta(days=365)
    all_logs = (
        DailyProgress.query
        .filter(
            DailyProgress.user_id == current_user.id,
            DailyProgress.log_date >= cutoff_date,
        )
        .order_by(DailyProgress.log_date.desc())
        .all()
    )

    entry = next((l for l in all_logs if l.log_date == selected_date), None)

    week_stats = build_period_stats(all_logs, today, 7)
    month_stats = build_period_stats(all_logs, today, 30)
    year_stats = build_period_stats(all_logs, today, 365)
    streak = calculate_streak_from_logs(all_logs, today)

    return render_template(
        "habits/daily.html",
        entry=entry,
        selected_date=selected_date,
        today=today,
        recent_logs=all_logs[:30],
        week_stats=week_stats,
        month_stats=month_stats,
        year_stats=year_stats,
        streak=streak,
    )


@habits_bp.route("/save", methods=["POST"])
@login_required
def save_daily():
    ensure_habit_schema_once()
    today = get_ist_today()
    date_str = request.form.get("log_date")

    try:
        selected_date = (
            datetime.strptime(date_str, "%Y-%m-%d").date()
            if date_str
            else today
        )
    except ValueError:
        selected_date = today

    entry = DailyProgress.query.filter_by(
        user_id=current_user.id,
        log_date=selected_date
    ).first()

    if not entry:
        entry = DailyProgress(
            user_id=current_user.id,
            log_date=selected_date
        )
        db.session.add(entry)

    entry.study = "study" in request.form
    entry.gym = "gym" in request.form
    entry.running = "running" in request.form
    entry.diet = "diet" in request.form
    entry.sleep = "sleep" in request.form
    entry.bath = "bath" in request.form
    entry.learn_new = "learn_new" in request.form
    entry.meditation = "meditation" in request.form
    entry.insta_upload = "insta_upload" in request.form
    entry.better_than_yesterday = "better_than_yesterday" in request.form
    entry.diary = "diary" in request.form
    entry.record_video = "record_video" in request.form
    entry.walking_30m = "walking_30m" in request.form
    entry.typing_practice = "typing_practice" in request.form
    entry.prayer = "prayer" in request.form
    entry.hair_care = "hair_care" in request.form
    entry.home_workout = "home_workout" in request.form
    entry.water_5l = "water_5l" in request.form

    entry.bad_habit = ("no_porn" not in request.form) and ("no_bad_habits" not in request.form)
    entry.junk_food = "no_junk_food" not in request.form
    entry.social_media = ("less_social_media" not in request.form) and ("no_social_media" not in request.form)
    entry.no_game = "no_game" not in request.form

    entry.study_hours = float(request.form.get("study_hours") or 0)
    entry.gym_mins = int(request.form.get("gym_mins") or 0)
    entry.running_mins = int(request.form.get("running_mins") or 0)
    entry.sleep_hours = float(request.form.get("sleep_hours") or 0)
    entry.social_media_mins = int(request.form.get("social_media_mins") or 0)

    entry.thoughts = (request.form.get("thoughts") or "").strip()
    entry.regret = (request.form.get("regret") or "").strip()

    entry.calculate_score()
    db.session.commit()

    score_val = int(round(float(entry.score or 0)))
    date_key = selected_date.isoformat()
    task_pct_map = dict(session.get("task_pct_by_date") or {})
    task_pct_map[date_key] = score_val
    session["task_pct_by_date"] = task_pct_map
    session.modified = True

    flash(
        f"Saved for {selected_date.strftime('%d %b %Y')} • Score: {score_val}%",
        "success"
    )
    return redirect(url_for("habits.daily_tracker", date=selected_date.isoformat()))
