"""Safe migration: adds missing columns to existing tables on production.
Idempotent — checks if column exists before adding.
"""
from sqlalchemy import text
from app.database import engine

MIGRATIONS = [
    # lessons table
    ("lessons", "content_blocks", "ALTER TABLE lessons ADD COLUMN IF NOT EXISTS content_blocks JSON DEFAULT '[]' NOT NULL"),
    ("lessons", "resources", "ALTER TABLE lessons ADD COLUMN IF NOT EXISTS resources JSON DEFAULT '[]' NOT NULL"),
    ("lessons", "objectives", "ALTER TABLE lessons ADD COLUMN IF NOT EXISTS objectives JSON DEFAULT '[]' NOT NULL"),
    ("lessons", "homework", "ALTER TABLE lessons ADD COLUMN IF NOT EXISTS homework JSON DEFAULT '[]' NOT NULL"),
    ("lessons", "difficulty", "ALTER TABLE lessons ADD COLUMN IF NOT EXISTS difficulty VARCHAR DEFAULT 'medium' NOT NULL"),
    ("lessons", "review_status", "ALTER TABLE lessons ADD COLUMN IF NOT EXISTS review_status VARCHAR DEFAULT 'published' NOT NULL"),
    ("lessons", "prerequisite_lesson_id", "ALTER TABLE lessons ADD COLUMN IF NOT EXISTS prerequisite_lesson_id VARCHAR REFERENCES lessons(id)"),
    ("lessons", "skills", "ALTER TABLE lessons ADD COLUMN IF NOT EXISTS skills JSON DEFAULT '[]' NOT NULL"),

    # user_answers: make test_result_id nullable
    ("user_answers", "test_result_id_nullable", "ALTER TABLE user_answers ALTER COLUMN test_result_id DROP NOT NULL"),

    # courses: add missing columns
    ("courses", "course_type", "ALTER TABLE courses ADD COLUMN IF NOT EXISTS course_type VARCHAR DEFAULT 'core' NOT NULL"),
    ("courses", "price", "ALTER TABLE courses ADD COLUMN IF NOT EXISTS price FLOAT DEFAULT 0 NOT NULL"),
    ("courses", "original_price", "ALTER TABLE courses ADD COLUMN IF NOT EXISTS original_price FLOAT"),
    ("courses", "skills", "ALTER TABLE courses ADD COLUMN IF NOT EXISTS skills JSON DEFAULT '[]' NOT NULL"),
    ("courses", "grade_range", "ALTER TABLE courses ADD COLUMN IF NOT EXISTS grade_range VARCHAR DEFAULT '9-12' NOT NULL"),
    ("courses", "lesson_count", "ALTER TABLE courses ADD COLUMN IF NOT EXISTS lesson_count INTEGER DEFAULT 0 NOT NULL"),
    ("courses", "student_count", "ALTER TABLE courses ADD COLUMN IF NOT EXISTS student_count INTEGER DEFAULT 0 NOT NULL"),
    ("courses", "features", "ALTER TABLE courses ADD COLUMN IF NOT EXISTS features JSON DEFAULT '[]' NOT NULL"),
    ("courses", "image_emoji", "ALTER TABLE courses ADD COLUMN IF NOT EXISTS image_emoji VARCHAR DEFAULT '📚' NOT NULL"),

    # tutor_meetings table
    ("tutor_meetings", "create_table", """
    CREATE TABLE IF NOT EXISTS tutor_meetings (
        id VARCHAR PRIMARY KEY,
        student_id VARCHAR NOT NULL REFERENCES students(id) ON DELETE CASCADE,
        course_id VARCHAR NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
        tutor_id VARCHAR REFERENCES users(id),
        topic VARCHAR(300) NOT NULL,
        scheduled_at TIMESTAMP WITHOUT TIME ZONE,
        duration_min INTEGER DEFAULT 30 NOT NULL,
        status VARCHAR DEFAULT 'requested' NOT NULL,
        meeting_url VARCHAR(500),
        student_notes TEXT,
        tutor_notes TEXT,
        created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT NOW() NOT NULL,
        updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT NOW() NOT NULL
    )
    """),

    # Course.rating / Lesson.rating are aggregates over this table, so EVERY course and
    # lesson query needs it to exist. Migrations do not run on deploy here, which would
    # otherwise leave production 500ing between the deploy and the alembic run.
    ("ratings", "create_table", """
    CREATE TABLE IF NOT EXISTS ratings (
        id VARCHAR PRIMARY KEY,
        student_id VARCHAR NOT NULL REFERENCES students(id) ON DELETE CASCADE,
        target_type VARCHAR(10) NOT NULL,
        target_id VARCHAR NOT NULL,
        stars INTEGER NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
        CONSTRAINT uq_rating_student_target UNIQUE (student_id, target_type, target_id)
    )
    """),

    # Every question query selects these, so they must exist before the code that maps
    # them serves a request — migrations do not run on deploy.
    ("questions", "mock_module", "ALTER TABLE questions ADD COLUMN IF NOT EXISTS mock_module VARCHAR"),
    ("questions", "mock_position", "ALTER TABLE questions ADD COLUMN IF NOT EXISTS mock_position INTEGER"),
    ("questions", "image_url", "ALTER TABLE questions ADD COLUMN IF NOT EXISTS image_url VARCHAR"),
    ("questions", "image_alt", "ALTER TABLE questions ADD COLUMN IF NOT EXISTS image_alt TEXT"),
    ("questions", "figure_table", "ALTER TABLE questions ADD COLUMN IF NOT EXISTS figure_table JSON"),
    ("user_answers", "used_hint", "ALTER TABLE user_answers ADD COLUMN IF NOT EXISTS used_hint BOOLEAN NOT NULL DEFAULT FALSE"),
    ("questions", "wrong_feedback", "ALTER TABLE questions ADD COLUMN IF NOT EXISTS wrong_feedback JSON"),
    ("students", "study_tip", "ALTER TABLE students ADD COLUMN IF NOT EXISTS study_tip TEXT"),
    ("students", "study_tip_at", "ALTER TABLE students ADD COLUMN IF NOT EXISTS study_tip_at TIMESTAMP WITHOUT TIME ZONE"),
    ("test_results", "source", "ALTER TABLE test_results ADD COLUMN IF NOT EXISTS source VARCHAR"),
    ("test_results", "scaled_score", "ALTER TABLE test_results ADD COLUMN IF NOT EXISTS scaled_score JSON"),

    # /auth/register reads this on every sign-up, so it has to exist before alembic runs.
    ("invite_codes", "create_table", """
    CREATE TABLE IF NOT EXISTS invite_codes (
        id VARCHAR PRIMARY KEY,
        code VARCHAR NOT NULL UNIQUE,
        note VARCHAR,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
        used_at TIMESTAMP,
        used_by_user_id VARCHAR REFERENCES users(id) ON DELETE SET NULL
    )
    """),
]


def run_safe_migrations():
    """Run all migrations. SQLite ignores most ALTER statements, Postgres supports them."""
    applied = []
    skipped = []
    for table, check_name, sql in MIGRATIONS:
        try:
            with engine.connect() as conn:
                conn.execute(text(sql))
                conn.commit()
                applied.append(f"{table}.{check_name}")
        except Exception as e:
            skipped.append(f"{table}.{check_name}: {str(e)[:80]}")
    return {"applied": applied, "skipped": skipped}