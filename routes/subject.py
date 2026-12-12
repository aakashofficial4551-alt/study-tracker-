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
