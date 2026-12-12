from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user

from extensions import db
from models import Subject
from models.topic import SyllabusChapter, THEORY_MARKS_MAP, seed_cbse_syllabus
from models.mock_test import TestRecord

subject_bp = Blueprint(
    "subject",
    __name__,
    url_prefix="/subjects"
)

GRAMMAR_SUBJECT_NAME = "Grammer"
GRAMMAR_CHAPTERS = [
    "Parts of Speech",
    "Noun",
    "Pronoun",
    "Adjective",
    "Articles",
    "Determiners",
    "Verb",
    "Adverb",
    "Preposition",
    "Conjunction",
    "Interjection",
    "Present Tense",
    "Past Tense",
    "Future Tense",
    "Forms of Verb",
    "Main Verb",
    "Helping Verb",
    "Modal Verbs",
    "Regular and Irregular Verbs",
    "Transitive and Intransitive Verbs",
    "Auxiliary Verbs",
    "Subject-Verb Agreement",
    "Non-Finite Verbs",
    "Infinitive",
    "Gerund",
    "Participle",
    "Phrasal Verbs",
    "Affirmative Sentences",
    "Negative Sentences",
    "Interrogative Sentences",
    "Imperative Sentences",
    "Exclamatory Sentences",
    "Simple Sentences",
    "Compound Sentences",
    "Complex Sentences",
    "Phrase",
    "Clause",
    "Conditional Sentences",
    "Question Tags",
    "WH Questions",
    "Active and Passive Voice",
    "Direct and Indirect Speech",
    "Transformation of Sentences",
    "Synthesis of Sentences",
    "Analysis of Sentences",
    "Inversion",
    "Parallelism",
    "Ellipsis",
    "Cleft Sentences",
    "Common Errors",
    "Misplaced Modifiers",
    "Dangling Modifiers",
    "Punctuation",
    "Capitalization",
    "Redundancy",
]


def get_ist_now():
    return datetime.utcnow() + timedelta(hours=5, minutes=30)


def ensure_grammar_subject():
    g_subj = Subject.query.filter_by(name=GRAMMAR_SUBJECT_NAME).first()
    if not g_subj:
        g_subj = Subject(
            name=GRAMMAR_SUBJECT_NAME,
            icon="",
            color="#f59e0b",
            total_chapters=len(GRAMMAR_CHAPTERS),
        )
        db.session.add(g_subj)
        db.session.flush()
    else:
        g_subj.total_chapters = len(GRAMMAR_CHAPTERS)

    existing_titles = {
        c.title.strip().lower()
        for c in SyllabusChapter.query.filter_by(subject_name=GRAMMAR_SUBJECT_NAME).all()
    }
    current_max_num = (
        db.session.query(db.func.max(SyllabusChapter.chapter_number))
        .filter_by(subject_name=GRAMMAR_SUBJECT_NAME)
        .scalar()
        or 0
    )

    added = False
    for title in GRAMMAR_CHAPTERS:
        if title.strip().lower() not in existing_titles:
            current_max_num += 1
            db.session.add(
                SyllabusChapter(
                    subject_name=GRAMMAR_SUBJECT_NAME,
                    chapter_number=current_max_num,
                    title=title,
                    completed=False,
                )
            )
            added = True

    if added or g_subj.id is None:
        db.session.commit()


@subject_bp.route("/")
@login_required
def subjects():
    seed_cbse_syllabus()
    ensure_grammar_subject()
    now_ist = get_ist_now()

    all_subjects = Subject.query.order_by(Subject.id.asc()).all()
    all_chapters = SyllabusChapter.query.order_by(
        SyllabusChapter.subject_name.asc(),
        SyllabusChapter.chapter_number.asc()
    ).all()

    chapters_by_subject = {}
    for ch in all_chapters:
        chapters_by_subject.setdefault(ch.subject_name, []).append(ch)

    syllabus_blocks = []
    active_subjects = []
    active_chapters = []

    for s in all_subjects:
        ch_list = chapters_by_subject.get(s.name, [])
        if len(ch_list) == 0:
            continue

        done_count = sum(1 for c in ch_list if c.completed)
        total_count = len(ch_list)
        pct = round((done_count / total_count) * 100) if total_count > 0 else 0

        active_subjects.append(s)
        active_chapters.extend(ch_list)
        syllabus_blocks.append({
            "subject": s,
            "theory_marks": THEORY_MARKS_MAP.get(s.name),
            "chapters": ch_list,
            "done": done_count,
            "total": total_count,
            "pct": pct,
        })

    total_subjects = len(active_subjects)
    total_chapters = len(active_chapters)
    completed_chapters = sum(1 for c in active_chapters if c.completed)
    pending_chapters = total_chapters - completed_chapters
    syllabus_progress = (
        round((completed_chapters / total_chapters) * 100)
        if total_chapters > 0 else 0
    )

    tests = (
        TestRecord.query
        .filter_by(user_id=current_user.id)
        .order_by(TestRecord.test_date.desc(), TestRecord.id.desc())
        .all()
    )

    avg_test_pct = (
        round(sum(t.percentage for t in tests) / len(tests), 1)
        if tests else 0
    )

    return render_template(
        "subjects/index.html",
        subjects=active_subjects,
        syllabus_blocks=syllabus_blocks,
        total_subjects=total_subjects,
        total_chapters=total_chapters,
        completed_chapters=completed_chapters,
        pending_chapters=pending_chapters,
        syllabus_progress=syllabus_progress,
        tests=tests,
        avg_test_pct=avg_test_pct,
        today_str=now_ist.strftime("%Y-%m-%d"),
        now_time_str=now_ist.strftime("%H:%M"),
    )


@subject_bp.route("/chapter/toggle/<int:id>", methods=["POST"])
@login_required
def toggle_chapter(id):
    ch = SyllabusChapter.query.get_or_404(id)
    ch.completed = not ch.completed
    db.session.commit()

    subj_chapters = SyllabusChapter.query.filter_by(subject_name=ch.subject_name).all()
    subj_done = sum(1 for c in subj_chapters if c.completed)
    subj_total = len(subj_chapters)
    subj_pct = round((subj_done / subj_total) * 100) if subj_total > 0 else 0

    all_subjects = Subject.query.all()
    valid_names = {
        s.name for s in all_subjects
        if SyllabusChapter.query.filter_by(subject_name=s.name).count() > 0
    }
    valid_chapters = (
        SyllabusChapter.query.filter(SyllabusChapter.subject_name.in_(valid_names)).all()
        if valid_names else []
    )

    total_all = len(valid_chapters)
    done_all = sum(1 for c in valid_chapters if c.completed)
    overall_pct = round((done_all / total_all) * 100) if total_all > 0 else 0

    return jsonify({
        "ok": True,
        "completed": ch.completed,
        "subject_name": ch.subject_name,
        "subj_done": subj_done,
        "subj_total": subj_total,
        "subj_pct": subj_pct,
        "done_all": done_all,
        "total_all": total_all,
        "pending_all": total_all - done_all,
        "overall_pct": overall_pct,
    })


@subject_bp.route("/add", methods=["POST"])
@login_required
def add_subject():
    name = (request.form.get("name") or "").strip()
    color = request.form.get("color") or "#ff2e88"
    chapters = int(request.form.get("chapters") or 0)

    if not name:
        return redirect(url_for("subject.subjects"))

    new_subject = Subject(
        name=name,
        icon="",
        color=color,
        total_chapters=chapters
    )
    db.session.add(new_subject)
    db.session.commit()
    flash("Subject added.", "success")
    return redirect(url_for("subject.subjects"))


@subject_bp.route("/delete/<int:id>")
@login_required
def delete_subject(id):
    subject = Subject.query.get_or_404(id)
    SyllabusChapter.query.filter_by(subject_name=subject.name).delete()
    db.session.delete(subject)
    db.session.commit()
    flash("Subject deleted.", "info")
    return redirect(url_for("subject.subjects"))


@subject_bp.route("/test/add", methods=["POST"])
@login_required
def add_test():
    test_name = (request.form.get("test_name") or "").strip()
    date_str = request.form.get("test_date")
    test_time = (request.form.get("test_time") or "").strip()
    subject_name = (request.form.get("subject_name") or "").strip()

    try:
        marks_obtained = float(request.form.get("marks_obtained") or 0)
        total_marks = float(request.form.get("total_marks") or 100)
    except ValueError:
        flash("Enter valid marks.", "danger")
        return redirect(url_for("subject.subjects"))

    if not test_name or not subject_name:
        flash("Test name and subject are required.", "warning")
        return redirect(url_for("subject.subjects"))

    try:
        parsed_date = (
            datetime.strptime(date_str, "%Y-%m-%d").date()
            if date_str
            else get_ist_now().date()
        )
    except ValueError:
        parsed_date = get_ist_now().date()

    display_time = test_time
    if test_time and ":" in test_time:
        try:
            display_time = datetime.strptime(test_time, "%H:%M").strftime("%I:%M %p")
        except ValueError:
            display_time = test_time

    record = TestRecord(
        user_id=current_user.id,
        test_name=test_name,
        test_date=parsed_date,
        test_time=display_time,
        subject_name=subject_name,
        marks_obtained=marks_obtained,
        total_marks=total_marks if total_marks > 0 else 100.0,
    )
    db.session.add(record)
    db.session.commit()
    flash("Test saved.", "success")
    return redirect(url_for("subject.subjects"))


@subject_bp.route("/test/delete/<int:id>", methods=["POST"])
@login_required
def delete_test(id):
    record = TestRecord.query.get_or_404(id)
    if record.user_id == current_user.id:
        db.session.delete(record)
        db.session.commit()
        flash("Deleted.", "info")
    return redirect(url_for("subject.subjects"))
```[cite: 14]

---

### 2. `templates/subjects/index.html` (Full File)

```html
{% extends "base.html" %}
{% block title %}Subject - UR RECORDS{% endblock %}

{% block content %}
<style>
    .two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
    @media (max-width: 520px) { .two-col { grid-template-columns: 1fr; gap: 0; } }

    .subj-accordion {
        border: 1px solid var(--border-subtle);
        border-radius: 14px;
        background: var(--bg-black);
        margin-bottom: 10px;
        overflow: hidden;
    }
    .subj-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 10px;
        padding: 14px;
        cursor: pointer;
        user-select: none;
    }
    .subj-title-wrap {
        display: flex;
        align-items: center;
        gap: 9px;
    }
    .subj-dot {
        width: 10px;
        height: 10px;
        border-radius: 50%;
        flex-shrink: 0;
    }
    .subj-meta {
        font-size: 0.76rem;
        color: var(--text-muted);
        margin-top: 2px;
    }
    .subj-body {
        display: none;
        padding: 0 12px 12px 12px;
        border-top: 1px solid var(--border-subtle);
    }
    .subj-accordion.open .subj-body {
        display: block;
    }
    .ch-row {
        display: flex;
        align-items: center;
        gap: 11px;
        padding: 10px 8px;
        border-bottom: 1px solid var(--border-subtle);
        cursor: pointer;
        user-select: none;
    }
    .ch-row:last-child { border-bottom: none; }
    .ch-row input[type="checkbox"] {
        width: 19px;
        height: 19px;
        margin: 0;
        accent-color: #22c55e;
        flex-shrink: 0;
        cursor: pointer;
    }
    .ch-num {
        font-size: 0.78rem;
        font-weight: 800;
        color: var(--text-muted);
        width: 24px;
        flex-shrink: 0;
    }
    .ch-title {
        font-size: 0.88rem;
        font-weight: 600;
        color: var(--text-main);
    }
    .ch-row.done .ch-title {
        color: #16c784;
        text-decoration: line-through;
        opacity: 0.85;
    }

    .test-item {
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 10px;
        background: var(--bg-black);
        border: 1px solid var(--border-subtle);
        border-radius: 12px;
        padding: 12px;
        margin-bottom: 10px;
    }
    .pct-badge {
        display: inline-block;
        padding: 3px 9px;
        border-radius: 999px;
        font-size: 0.76rem;
        font-weight: 800;
        margin-left: 6px;
    }
    .pct-high { background: rgba(22, 199, 132, 0.16); color: #16c784; border: 1px solid rgba(22, 199, 132, 0.4); }
    .pct-mid { background: rgba(245, 158, 11, 0.16); color: #f59e0b; border: 1px solid rgba(245, 158, 11, 0.4); }
    .pct-low { background: rgba(255, 36, 66, 0.16); color: #ff2442; border: 1px solid rgba(255, 36, 66, 0.4); }
</style>

<h1 style="margin-bottom: 14px;">Subject</h1>

<div class="stats-grid">
    <div class="card" style="margin-bottom:0; padding:13px;">
        <div style="font-size:0.74rem; color:var(--text-muted); font-weight:700;">SUBJECTS</div>
        <div style="font-size:1.35rem; font-weight:800; color:#ff2e88; margin-top:3px;">{{ total_subjects }}</div>
    </div>
    <div class="card" style="margin-bottom:0; padding:13px;">
        <div style="font-size:0.74rem; color:var(--text-muted); font-weight:700;">CHAPTERS</div>
        <div id="top-chapters-count" style="font-size:1.35rem; font-weight:800; color:#16c784; margin-top:3px;">{{ completed_chapters }}/{{ total_chapters }}</div>
    </div>
    <div class="card" style="margin-bottom:0; padding:13px;">
        <div style="font-size:0.74rem; color:var(--text-muted); font-weight:700;">TESTS</div>
        <div style="font-size:1.35rem; font-weight:800; color:var(--text-main); margin-top:3px;">{{ tests|length }}</div>
    </div>
    <div class="card" style="margin-bottom:0; padding:13px;">
        <div style="font-size:0.74rem; color:var(--text-muted); font-weight:700;">AVG SCORE</div>
        <div style="font-size:1.35rem; font-weight:800; color:#16c784; margin-top:3px;">{{ avg_test_pct }}%</div>
    </div>
</div>

<!-- OVERALL SYLLABUS PROGRESS -->
<div class="card" style="margin-top:14px;">
    <div style="display:flex; justify-content:space-between; align-items:center;">
        <h3>Syllabus</h3>
        <strong id="overall-pct-text" style="color:#16c784;">{{ syllabus_progress }}%</strong>
    </div>
    <div class="progress-bar">
        <div id="overall-pct-bar" class="progress-fill" style="width: {{ syllabus_progress }}%;"></div>
    </div>
    <p id="overall-sub-text" style="font-size:0.8rem; color:var(--text-muted); margin-top:8px;">
        Completed: {{ completed_chapters }} &nbsp;|&nbsp; Pending: {{ pending_chapters }}
    </p>
</div>

<!-- SUBJECT-WISE CHAPTERS -->
<div class="card">
    <h3 style="margin-bottom:12px;">Syllabus Chapters</h3>

    {% for blk in syllabus_blocks %}
    <div class="subj-accordion {% if loop.first %}open{% endif %}" data-subj="{{ blk.subject.name }}">
        <div class="subj-header" onclick="this.parentElement.classList.toggle('open')">
            <div class="subj-title-wrap">
                <span class="subj-dot" style="background:{{ blk.subject.color or '#ff2e88' }};"></span>
                <div>
                    <strong style="font-size:0.98rem;">{{ blk.subject.name }}</strong>
                    <div class="subj-meta">
                        {% if blk.theory_marks %}Theory: {{ blk.theory_marks }} marks &nbsp;•&nbsp; {% endif %}
                        <span class="subj-count">{{ blk.done }}/{{ blk.total }}</span> Chapters
                    </div>
                </div>
            </div>
            <strong class="subj-pct" style="color:#16c784; font-size:0.92rem;">{{ blk.pct }}%</strong>
        </div>

        <div class="subj-body">
            {% for ch in blk.chapters %}
            <label class="ch-row {% if ch.completed %}done{% endif %}">
                <input type="checkbox" {% if ch.completed %}checked{% endif %} onchange="toggleChapter({{ ch.id }}, this)">
                <span class="ch-num">{{ ch.chapter_number }}.</span>
                <span class="ch-title">{{ ch.title }}</span>
            </label>
            {% endfor %}
        </div>
    </div>
    {% endfor %}
</div>

<!-- ADD TEST -->
<div class="card">
    <h3 style="margin-bottom: 12px; color:#ff2e88;">Add Test</h3>
    <form method="POST" action="{{ url_for('subject.add_test') }}">
        <div class="two-col">
            <div>
                <label>Test Name</label>
                <input type="text" name="test_name" required>
            </div>
            <div>
                <label>Subject</label>
                <input list="subject-options" name="subject_name" required>
                <datalist id="subject-options">
                    {% for s in subjects %}
                        <option value="{{ s.name }}">
                    {% endfor %}
                </datalist>
            </div>
        </div>

        <div class="two-col">
            <div>
                <label>Date</label>
                <input type="date" name="test_date" value="{{ today_str }}" required>
            </div>
            <div>
                <label>Time</label>
                <input type="time" name="test_time" value="{{ now_time_str }}">
            </div>
        </div>

        <div class="two-col">
            <div>
                <label>Marks</label>
                <input type="number" step="0.5" min="0" name="marks_obtained" required>
            </div>
            <div>
                <label>Out of</label>
                <input type="number" step="0.5" min="1" name="total_marks" value="100" required>
            </div>
        </div>

        <button type="submit" class="btn" style="width:100%;">Save</button>
    </form>
</div>

<!-- TEST RECORDS -->
<div class="card">
    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">
        <h3>Test Records</h3>
        <span style="font-size:0.8rem; color:var(--text-muted);">{{ tests|length }}</span>
    </div>

    {% if tests %}
        {% for t in tests %}
        <div class="test-item">
            <div>
                <div style="font-weight:800; font-size:0.96rem; color:var(--text-main);">
                    {{ t.test_name }}
                    <span class="pct-badge {% if t.percentage >= 75 %}pct-high{% elif t.percentage >= 50 %}pct-mid{% else %}pct-low{% endif %}">
                        {{ t.percentage }}%
                    </span>
                </div>
                <div style="font-size:0.8rem; color:var(--text-muted); margin-top:3px;">
                    <strong style="color:var(--text-main);">{{ t.subject_name }}</strong> &nbsp;•&nbsp;
                    <strong style="color:#16c784;">{{ '%g'|format(t.marks_obtained) }} / {{ '%g'|format(t.total_marks) }}</strong>
                </div>
                <div style="font-size:0.75rem; color:var(--text-muted); margin-top:2px;">
                    {{ t.test_date.strftime('%d %b %Y') }}{% if t.test_time %} • {{ t.test_time }}{% endif %}
                </div>
            </div>
            <form method="POST" action="{{ url_for('subject.delete_test', id=t.id) }}" onsubmit="return confirm('Delete this record?');">
                <button type="submit" class="btn btn-danger btn-sm">Delete</button>
            </form>
        </div>
        {% endfor %}
    {% else %}
        <p style="color:var(--text-muted); font-size:0.86rem;">No records.</p>
    {% endif %}
</div>

<!-- ADD SUBJECT -->
<div class="card">
    <h3 style="margin-bottom: 12px;">Add Subject</h3>
    <form method="POST" action="{{ url_for('subject.add_subject') }}">
        <div class="two-col">
            <div>
                <label>Subject Name</label>
                <input type="text" name="name" required>
            </div>
            <div>
                <label>Total Chapters</label>
                <input type="number" name="chapters" min="0" value="0" required>
            </div>
        </div>
        <label>Color</label>
        <input type="color" name="color" value="#ff2e88" style="height:44px; padding:4px;">

        <button type="submit" class="btn btn-dark" style="width:100%;">Save</button>
    </form>
</div>

<script>
    async function toggleChapter(id, checkbox) {
        const row = checkbox.closest('.ch-row');
        const accordion = checkbox.closest('.subj-accordion');

        try {
            const res = await fetch(`/subjects/chapter/toggle/${id}`, { method: 'POST' });
            if (!res.ok) return;
            const data = await res.json();

            row.classList.toggle('done', data.completed);
            accordion.querySelector('.subj-count').textContent = `${data.subj_done}/${data.subj_total}`;
            accordion.querySelector('.subj-pct').textContent = `${data.subj_pct}%`;

            document.getElementById('top-chapters-count').textContent = `${data.done_all}/${data.total_all}`;
            document.getElementById('overall-pct-text').textContent = `${data.overall_pct}%`;
            document.getElementById('overall-pct-bar').style.width = `${data.overall_pct}%`;
            document.getElementById('overall-sub-text').innerHTML =
                `Completed: ${data.done_all} &nbsp;|&nbsp; Pending: ${data.pending_all}`;
        } catch (e) {}
    }
</script>
{% endblock %}
```[cite: 15]

### Deploy & Verify
1. Dono files GitHub mein commit karke Render par **Manual Deploy - Deploy latest commit** dabao.
2. **Subject** page kholo—`0` chapter wale subjects hat chuke honge aur **`Grammer`** subject ke saare chapters tick karne ke liye ready dikhenge.

Agla kya update karna hai, bata do.
