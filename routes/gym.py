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
            workout_dt = datetime.strptime(date_str, "%Y-%m-%d").date() if date_str else now_ist.date()
        except ValueError:
            workout_dt = now_ist.date()

        try:
            duration_val = int(request.form.get("duration_min") or 60)
        except ValueError:
            duration_val = 60

        notes_val = (request.form.get("notes") or "").strip()

        entry = GymLog(
            user_id=current_user.id,
            workout_date=workout_dt,
            day_number=day,
            day_title=plan["title"],
            exercises_done=", ".join(checked),
            completed_count=done_count,
            total_count=total_ex,
            duration_mins=duration_val,
            notes=notes_val,
        )

        db.session.add(entry)
        db.session.commit()

        today_key = now_ist.strftime("%Y-%m-%d")
        gym_pct_map = session.get("gym_pct_by_date") or {}
        gym_pct_map[today_key] = pct
        session["gym_pct_by_date"] = gym_pct_map
        session["last_gym_pct"] = pct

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
    entry = GymLog.query.get_or_404(log_id)
    if entry.user_id == current_user.id:
        db.session.delete(entry)
        db.session.commit()
        flash("Deleted.", "info")
    return redirect(url_for("gym.index"))
```[cite: 15]

---

#### 2. `templates/gym/index.html` (Full Code — History Table Fixed for `workout_date`, `day_title`, `completed_count`, `duration_mins`)

```html
{% extends "base.html" %}
{% block title %}Gym - UR RECORDS{% endblock %}

{% block content %}
{% set raw_days = gym_days | default({
    1: {"title": "Chest & Triceps", "exercises": ["Flat Bench Press", "Incline Dumbbell Press", "Chest Flys", "Cable Crossovers", "Tricep Pushdowns", "Overhead Tricep Extension", "Dips"]},
    2: {"title": "Back & Biceps", "exercises": ["Lat Pulldowns", "Barbell Rows", "Seated Cable Rows", "T-Bar Row", "Barbell Bicep Curls", "Hammer Curls", "Concentration Curls"]},
    3: {"title": "Legs & Squats", "exercises": ["Squats", "Leg Press", "Walking Lunges", "Leg Extensions", "Hamstring Curls", "Calf Raises"]},
    4: {"title": "Shoulders & Abs", "exercises": ["Overhead Press", "Lateral Raises", "Front Raises", "Rear Delt Flys", "Shrugs", "Planks", "Crunches"]}
}) %}

{% set active_day = (day | default(1)) | int %}
{% if active_day not in [1, 2, 3, 4] %}{% set active_day = 1 %}{% endif %}
{% set current_plan = raw_days.get(active_day, {"title": "Workout", "exercises": []}) %}
{% set ex_list = current_plan.exercises | default([]) %}
{% set total_ex = ex_list | length %}

<style>
    .day-tabs {
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: 8px;
        margin-bottom: 14px;
    }
    .day-tab {
        display: block;
        text-align: center;
        text-decoration: none;
        padding: 11px 8px;
        border-radius: 12px;
        font-weight: 800;
        font-size: 0.88rem;
        background: var(--bg-card);
        color: var(--text-main);
        border: 1px solid var(--border-subtle);
    }
    .day-tab.active {
        background: var(--grad-primary);
        color: #ffffff;
        border-color: transparent;
    }
    .gym-grid {
        display: grid;
        grid-template-columns: 1.25fr 1fr;
        gap: 12px;
    }
    @media (max-width: 760px) {
        .gym-grid { grid-template-columns: 1fr; }
    }
    .ex-row {
        display: flex;
        align-items: center;
        gap: 10px;
        padding: 11px 12px;
        border-radius: 11px;
        background: var(--bg-black);
        border: 1px solid var(--border-subtle);
        margin-bottom: 8px;
        cursor: pointer;
        user-select: none;
    }
    .ex-row input[type="checkbox"] {
        width: 18px;
        height: 18px;
        margin: 0;
        accent-color: #16c784;
        cursor: pointer;
    }
    .ex-row.done span {
        color: #16c784;
        text-decoration: line-through;
    }
    .hist-table {
        width: 100%;
        border-collapse: collapse;
        font-size: 0.84rem;
    }
    .hist-table th, .hist-table td {
        padding: 10px 8px;
        border-bottom: 1px solid var(--border-subtle);
        text-align: left;
    }
    .hist-table th {
        font-size: 0.72rem;
        text-transform: uppercase;
        color: var(--text-muted);
    }
</style>

<h1 style="margin-bottom: 14px;">Gym</h1>

<div class="day-tabs">
    {% for d_num in [1, 2, 3, 4] %}
        <a href="{{ url_for('gym.index', day=d_num) }}" class="day-tab {% if active_day == d_num %}active{% endif %}">
            Day {{ d_num }}
        </a>
    {% endfor %}
</div>

<form id="gym-log-form" method="POST" action="{{ url_for('gym.index', day=active_day) }}">
    <input type="hidden" name="day" value="{{ active_day }}">
    <input type="hidden" name="muscle_group" value="{{ current_plan.title }}">

    <div class="gym-grid">
        <div class="card">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">
                <h3 style="color:#ff2e88;">{{ current_plan.title }}</h3>
                <strong id="ex-ratio" style="color:#16c784;">0/{{ total_ex }} (0%)</strong>
            </div>

            {% for ex in ex_list %}
            <label class="ex-row">
                <input type="checkbox" class="gym-ex-cb" name="completed_exercises" value="{{ ex }}" onchange="recalcGym()">
                <span>{{ ex }}</span>
            </label>
            {% endfor %}
        </div>

        <div class="card">
            <label>Date</label>
            <input type="date" id="gym-log-date" name="log_date" value="{{ today_str if today_str is defined else '2026-12-16' }}" required>

            <label>Duration (min)</label>
            <input type="number" name="duration_min" min="0" value="60">

            <label>Notes</label>
            <textarea name="notes" rows="3"></textarea>

            <button type="submit" class="btn" style="width:100%; margin-top:6px;">Save</button>
        </div>
    </div>
</form>

<div class="card" style="margin-top:14px;">
    <h3 style="margin-bottom:10px;">History</h3>
    <div style="overflow-x:auto;">
        <table class="hist-table">
            <thead>
                <tr>
                    <th>Date</th>
                    <th>Muscle</th>
                    <th>Done</th>
                    <th>Time</th>
                    <th>Notes</th>
                    <th></th>
                </tr>
            </thead>
            <tbody>
                {% for row in history | default([]) %}
                <tr>
                    <td>{{ row.workout_date.strftime('%d %b') if row.workout_date else '' }}</td>
                    <td>{{ row.day_title }}</td>
                    <td>{{ row.completed_count }}/{{ row.total_count }}</td>
                    <td>{{ row.duration_mins }} min</td>
                    <td>{{ row.notes or '-' }}</td>
                    <td>
                        <form method="POST" action="{{ url_for('gym.delete_log', log_id=row.id) }}" style="display:inline;">
                            <button type="submit" class="btn btn-danger btn-sm">Delete</button>
                        </form>
                    </td>
                </tr>
                {% else %}
                <tr>
                    <td colspan="6" style="color:var(--text-muted);">No workout history yet.</td>
                </tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
</div>

<script>
    function recalcGym() {
        const boxes = Array.from(document.querySelectorAll(".gym-ex-cb"));
        const total = boxes.length;
        const done = boxes.filter(cb => cb.checked).length;
        const pct = total > 0 ? Math.round((done / total) * 100) : 0;

        boxes.forEach(cb => {
            cb.closest(".ex-row").classList.toggle("done", cb.checked);
        });

        const ratioEl = document.getElementById("ex-ratio");
        if (ratioEl) ratioEl.textContent = `${done}/${total} (${pct}%)`;

        const dateEl = document.getElementById("gym-log-date");
        const logDateStr = (dateEl && dateEl.value) ? dateEl.value : new Date().toISOString().slice(0, 10);
        localStorage.setItem("ur_gym_pct", String(pct));
        localStorage.setItem("ur_gym_pct_date", logDateStr);
    }

    document.getElementById("gym-log-form").addEventListener("submit", function () {
        recalcGym();
    });

    recalcGym();
</script>
{% endblock %}
```[cite: 15]

---

#### 3. `routes/dashboard.py` (Full Code — Home par Task % aur Gym % Show Karne ke Liye)

```python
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
            s_date = getattr(s, "date", None) or (s.created_at.date() if getattr(s, "created_at", None) else None)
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

    # Gym % directly from today's GymLog completed_count / total_count
    gym_pct = 0
    today_gym = (
        GymLog.query
        .filter_by(user_id=current_user.id, workout_date=today)
        .order_by(GymLog.id.desc())
        .first()
    )
    if today_gym and today_gym.total_count:
        gym_pct = round((today_gym.completed_count / today_gym.total_count) * 100)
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
