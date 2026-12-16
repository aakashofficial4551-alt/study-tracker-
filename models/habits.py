from datetime import datetime, timedelta
from sqlalchemy import inspect, text

from extensions import db


def get_ist_now():
    return datetime.utcnow() + timedelta(hours=5, minutes=30)


HABIT_BOOLEAN_FIELDS = [
    "study",
    "gym",
    "running",
    "diet",
    "sleep",
    "bath",
    "bad_habit",
    "junk_food",
    "social_media",
    "meditation",
    "learn_new",
    "insta_upload",
    "better_than_yesterday",
    "diary",
    "record_video",
    "walking_30m",
    "typing_practice",
    "prayer",
    "no_game",
    "hair_care",
    "home_workout",
    "water_5l",
]


class DailyProgress(db.Model):
    __tablename__ = "daily_progress"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    log_date = db.Column(db.Date, nullable=False, index=True)

    # Core habit & discipline flags
    study = db.Column(db.Boolean, default=False, nullable=False)
    gym = db.Column(db.Boolean, default=False, nullable=False)
    running = db.Column(db.Boolean, default=False, nullable=False)
    diet = db.Column(db.Boolean, default=False, nullable=False)
    sleep = db.Column(db.Boolean, default=False, nullable=False)
    bath = db.Column(db.Boolean, default=False, nullable=False)

    # Negative / restraint flags (True = did not avoid / indulged, False = clean / avoided)
    bad_habit = db.Column(db.Boolean, default=True, nullable=False)       # Displayed as NO PORN
    junk_food = db.Column(db.Boolean, default=True, nullable=False)
    social_media = db.Column(db.Boolean, default=True, nullable=False)    # Displayed as LESS SOCIAL MEDIA
    no_game = db.Column(db.Boolean, default=True, nullable=False)         # Displayed as NO GAME

    # Extra daily habits
    meditation = db.Column(db.Boolean, default=False, nullable=False)
    learn_new = db.Column(db.Boolean, default=False, nullable=False)
    insta_upload = db.Column(db.Boolean, default=False, nullable=False)
    better_than_yesterday = db.Column(db.Boolean, default=False, nullable=False)
    diary = db.Column(db.Boolean, default=False, nullable=False)
    record_video = db.Column(db.Boolean, default=False, nullable=False)
    walking_30m = db.Column(db.Boolean, default=False, nullable=False)
    typing_practice = db.Column(db.Boolean, default=False, nullable=False)
    prayer = db.Column(db.Boolean, default=False, nullable=False)
    hair_care = db.Column(db.Boolean, default=False, nullable=False)
    home_workout = db.Column(db.Boolean, default=False, nullable=False)
    water_5l = db.Column(db.Boolean, default=False, nullable=False)

    # Time & metrics
    study_hours = db.Column(db.Float, default=0.0)
    gym_mins = db.Column(db.Integer, default=0)
    running_mins = db.Column(db.Integer, default=0)
    sleep_hours = db.Column(db.Float, default=0.0)
    social_media_mins = db.Column(db.Integer, default=0)

    # Reflections & score
    thoughts = db.Column(db.Text, default="")
    regret = db.Column(db.Text, default="")
    score = db.Column(db.Integer, default=0, nullable=False)
    created_at = db.Column(db.DateTime, default=get_ist_now, nullable=False)

    __table_args__ = (
        db.UniqueConstraint("user_id", "log_date", name="uq_user_daily_progress_date"),
    )

    def calculate_score(self):
        positive_flags = [
            bool(self.study),
            bool(self.gym),
            bool(self.running),
            bool(self.diet),
            bool(self.sleep),
            bool(self.bath),
            bool(self.meditation),
            bool(self.learn_new),
            bool(self.insta_upload),
            bool(self.better_than_yesterday),
            bool(self.diary),
            bool(self.record_video),
            bool(self.walking_30m),
            bool(self.typing_practice),
            bool(self.prayer),
            bool(self.hair_care),
            bool(self.home_workout),
            bool(self.water_5l),
        ]
        clean_flags = [
            not bool(self.bad_habit),      # NO PORN
            not bool(self.junk_food),
            not bool(self.social_media),   # LESS SOCIAL MEDIA
            not bool(self.no_game),        # NO GAME
        ]
        all_checks = positive_flags + clean_flags
        total = len(all_checks)
        done = sum(1 for item in all_checks if item)
        self.score = round((done / total) * 100) if total > 0 else 0
        return self.score


def ensure_habit_columns():
    try:
        inspector = inspect(db.engine)
        if "daily_progress" not in inspector.get_table_names():
            return
        existing_cols = {c["name"] for c in inspector.get_columns("daily_progress")}
        new_bool_cols = [
            "diary",
            "record_video",
            "walking_30m",
            "typing_practice",
            "prayer",
            "no_game",
            "hair_care",
            "home_workout",
            "water_5l",
        ]
        changed = False
        for col_name in new_bool_cols:
            if col_name not in existing_cols:
                default_sql = "1" if col_name == "no_game" else "0"
                db.session.execute(
                    text(f"ALTER TABLE daily_progress ADD COLUMN {col_name} BOOLEAN NOT NULL DEFAULT {default_sql}")
                )
                changed = True
        if changed:
            db.session.commit()
    except Exception:
        db.session.rollback()
