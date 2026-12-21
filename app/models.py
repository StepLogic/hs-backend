import uuid
from datetime import datetime
from enum import Enum as PyEnum

from sqlalchemy import Column, String, Integer, Float, Boolean, Date, DateTime, ForeignKey, Enum, JSON, Text, Table, UniqueConstraint, text
from sqlalchemy import func, select
from sqlalchemy.orm import column_property, relationship

from app.database import Base


class Subject(str, PyEnum):
    MATH = "math"
    ENGLISH_LANGUAGE_ARTS = "english_language_arts"
    SCIENCE = "science"
    SOCIAL_STUDIES = "social_studies"
    WORLD_LANGUAGES = "world_languages"
    TEST_PREP = "test_prep"
    COLLEGE_READINESS = "college_readiness"


class Role(str, PyEnum):
    STUDENT = "student"
    PARENT = "parent"
    TEACHER = "teacher"
    ADMIN = "admin"


class QuestionType(str, PyEnum):
    MULTIPLE_CHOICE = "multiple-choice"
    FILL_IN = "fill-in"
    ORDERING = "ordering"
    MATCHING = "matching"


class MasteryLevel(str, PyEnum):
    BEGINNER = "beginner"
    DEVELOPING = "developing"
    PROFICIENT = "proficient"
    ADVANCED = "advanced"


class CourseType(str, PyEnum):
    CORE = "core"
    TEST_PREP = "test_prep"
    COLLEGE_READINESS = "college_readiness"


class ReviewStatus(str, PyEnum):
    DRAFT = "draft"
    IN_REVIEW = "in_review"
    PUBLISHED = "published"
    REJECTED = "rejected"


class EnrollmentStatus(str, PyEnum):
    ACTIVE = "active"
    COMPLETED = "completed"
    DROPPED = "dropped"


class CertificateStatus(str, PyEnum):
    EARNED = "earned"
    REVOKED = "revoked"


class LessonProgressStatus(str, PyEnum):
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class Difficulty(str, PyEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"

# The digital SAT is two sections, each a first module and then a harder or an easier
# second module depending on how the first went. A mock carries both variants.
MOCK_MODULES = ("rw1", "rw2_hard", "rw2_easy", "math1", "math2_hard", "math2_easy")


class Question(Base):
    __tablename__ = "questions"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    subject = Column(Enum(Subject), nullable=False)
    grade_level = Column(Integer, nullable=False)
    question_type = Column("type", Enum(QuestionType), nullable=False)
    prompt = Column(Text, nullable=False)
    context = Column(Text, nullable=True)
    options = Column(JSON, nullable=True)
    pairs = Column(JSON, nullable=True)
    items = Column(JSON, nullable=True)
    correct_answer = Column("correct_answer", JSON, nullable=False)
    skill = Column(String, nullable=False)
    explanation = Column(Text, nullable=False)
    hint = Column(Text, nullable=True)
    wrong_feedback = Column(JSON, nullable=True)
    review_status = Column(Enum(ReviewStatus), nullable=False, default=ReviewStatus.PUBLISHED)
    difficulty = Column(Enum(Difficulty), nullable=False, default=Difficulty.MEDIUM)
    source_test_id = Column(String, nullable=True)
    # Where the question sits in a full mock: one of MOCK_MODULES, and its order within
    # that module. Null for ordinary bank questions and for mocks imported before these
    # existed (the import dropped the source's section index).
    mock_module = Column(String, nullable=True)
    mock_position = Column(Integer, nullable=True)
    # A figure the question cannot be answered without: an image (with a text
    # description for screen readers) or a data table {"headers": [...], "rows": [[...]]}.
    image_url = Column(String, nullable=True)
    image_alt = Column(Text, nullable=True)
    figure_table = Column(JSON, nullable=True)
    lesson_id = Column(String, ForeignKey("lessons.id"), nullable=True)
    unit_id = Column(String, ForeignKey("units.id"), nullable=True)
    course_id = Column(String, ForeignKey("courses.id"), nullable=True)
    is_full_test = Column(Boolean, nullable=False, default=False)

    unit = relationship("Unit")
    course = relationship("Course")
    lessons = relationship("Lesson", secondary="lesson_questions", back_populates="questions")


# Association table for many-to-many between lessons and questions
lesson_questions = Table(
    "lesson_questions",
    Base.metadata,
    Column("lesson_id", String, ForeignKey("lessons.id", ondelete="CASCADE"), primary_key=True),
    Column("question_id", String, ForeignKey("questions.id", ondelete="CASCADE"), primary_key=True),
)


class Course(Base):
    __tablename__ = "courses"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    subject = Column(Enum(Subject), nullable=False)
    course_type = Column(Enum(CourseType), nullable=False, default=CourseType.CORE)
    title = Column(String, nullable=False)
    short_title = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    icon = Column(String, nullable=False)
    color = Column(String, nullable=False)
    price = Column(Float, nullable=False)
    original_price = Column(Float, nullable=True)
    skills = Column(JSON, nullable=False, default=list)
    grade_range = Column(String, nullable=False)
    lesson_count = Column(Integer, nullable=False, default=0)
    student_count = Column(Integer, nullable=False, default=0)
    # rating / review_count are column_property aggregates over `ratings` — see below.
    features = Column(JSON, nullable=False, default=list)
    image_emoji = Column(String, nullable=False)
    certificate_enabled = Column(Boolean, nullable=False, default=False)
    certificate_passing_score = Column(Integer, nullable=False, default=70)
    banner_image_url = Column(String, nullable=True)

    units = relationship("Unit", back_populates="course", cascade="all, delete-orphan", order_by="Unit.order_index")


class SkillTaxonomy(Base):
    __tablename__ = "skill_taxonomy"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    subject = Column(Enum(Subject), nullable=False)
    skill = Column(String, nullable=False)
    description = Column(Text, nullable=True)

    __table_args__ = (UniqueConstraint("subject", "skill"),)


class Unit(Base):
    __tablename__ = "units"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    course_id = Column(String, ForeignKey("courses.id"), nullable=False)
    title = Column(String, nullable=False)
    slug = Column(String, nullable=False)
    order_index = Column(Integer, nullable=False, default=0)
    description = Column(Text, nullable=True)

    course = relationship("Course", back_populates="units")
    lessons = relationship("Lesson", back_populates="unit", cascade="all, delete-orphan", order_by="Lesson.order_index")


class Lesson(Base):
    __tablename__ = "lessons"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    unit_id = Column(String, ForeignKey("units.id"), nullable=False)
    title = Column(String, nullable=False)
    slug = Column(String, nullable=False)
    order_index = Column(Integer, nullable=False, default=0)
    content = Column(Text, nullable=False)
    content_blocks = Column(JSON, nullable=False, default=list)
    resources = Column(JSON, nullable=False, default=list)
    objectives = Column(JSON, nullable=False, default=list)
    homework = Column(JSON, nullable=False, default=list)
    duration_min = Column(Integer, nullable=False, default=10)
    skills = Column(JSON, nullable=False, default=list)
    review_status = Column(Enum(ReviewStatus), nullable=False, default=ReviewStatus.PUBLISHED)
    difficulty = Column(Enum(Difficulty), nullable=False, default=Difficulty.MEDIUM)
    prerequisite_lesson_id = Column(String, ForeignKey("lessons.id"), nullable=True)

    unit = relationship("Unit", back_populates="lessons")
    prerequisite = relationship("Lesson", remote_side="Lesson.id")
    questions = relationship("Question", secondary="lesson_questions", back_populates="lessons")

class Student(Base):
    __tablename__ = "students"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, nullable=False)
    email = Column(String, nullable=True)
    grade_level = Column(Integer, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    owner_user_id = Column(String, ForeignKey("users.id"), nullable=True)
    profile_image_url = Column(String, nullable=True)
    guardian_name = Column(String(120), nullable=True)
    guardian_email = Column(String(255), nullable=True)
    study_tip = Column(Text, nullable=True)
    study_tip_at = Column(DateTime, nullable=True)

    test_results = relationship("TestResult", back_populates="student", cascade="all, delete-orphan")
    owner = relationship("User", back_populates="owned_students")

    @property
    def login_method(self):
        """How the owning account signs in: "password", "google" (no password is ever
        set for Google-created accounts), or None when the student has no login."""
        if self.owner is None:
            return None
        return "password" if self.owner.password_hash else "google"
    enrollments = relationship("Enrollment", back_populates="student", cascade="all, delete-orphan")
    lesson_progress = relationship("LessonProgress", back_populates="student", cascade="all, delete-orphan")
    skill_masteries = relationship("SkillMastery", back_populates="student", cascade="all, delete-orphan")
    study_plans = relationship("StudyPlan", back_populates="student", cascade="all, delete-orphan")


class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String, unique=True, nullable=False)
    name = Column(String, nullable=True)
    password_hash = Column(String, nullable=False)
    role = Column(Enum(Role), nullable=False, default=Role.STUDENT)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    owned_students = relationship("Student", back_populates="owner")


class Enrollment(Base):
    __tablename__ = "enrollments"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id = Column(String, ForeignKey("students.id"), nullable=False)
    course_id = Column(String, ForeignKey("courses.id"), nullable=False)
    enrolled_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    status = Column(Enum(EnrollmentStatus), nullable=False, default=EnrollmentStatus.ACTIVE)

    student = relationship("Student", back_populates="enrollments")
    __table_args__ = (UniqueConstraint("student_id", "course_id"),)


class LessonProgress(Base):
    __tablename__ = "lesson_progress"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id = Column(String, ForeignKey("students.id"), nullable=False)
    lesson_id = Column(String, ForeignKey("lessons.id"), nullable=False)
    status = Column(Enum(LessonProgressStatus), nullable=False, default=LessonProgressStatus.NOT_STARTED)
    mastery_score = Column(Integer, nullable=False, default=0)
    attempts = Column(Integer, nullable=False, default=0)
    last_accessed = Column(DateTime, default=datetime.utcnow, nullable=False)

    student = relationship("Student", back_populates="lesson_progress")
    __table_args__ = (UniqueConstraint("student_id", "lesson_id"),)


class SkillMastery(Base):
    __tablename__ = "skill_mastery"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id = Column(String, ForeignKey("students.id"), nullable=False)
    subject = Column(Enum(Subject), nullable=False)
    skill = Column(String, nullable=False)
    mastery_level = Column(Enum(MasteryLevel), nullable=False, default=MasteryLevel.BEGINNER)
    mastery_score = Column(Integer, nullable=False, default=0)
    repetitions = Column(Integer, nullable=False, default=0)
    easiness = Column(Float, nullable=False, default=2.5)
    interval_days = Column(Integer, nullable=False, default=1)
    due_date = Column(Date, default=datetime.utcnow, nullable=False)
    last_practiced = Column(DateTime, nullable=True)
    student = relationship("Student", back_populates="skill_masteries")
    __table_args__ = (UniqueConstraint("student_id", "subject", "skill"),)


class ExamType(str, PyEnum):
    SAT = "sat"
    ACT = "act"
    AP = "ap"
    SECTION_QUIZ = "section_quiz"


class ExamBlueprint(Base):
    __tablename__ = "exam_blueprints"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    exam_type = Column(Enum(ExamType), nullable=False)
    subject = Column(Enum(Subject), nullable=True)
    section = Column(String, nullable=True)
    question_count = Column(Integer, nullable=False, default=10)
    time_limit_sec = Column(Integer, nullable=False, default=1800)
    grade_level = Column(Integer, nullable=True)
    skill_weights = Column(JSON, nullable=False, default=dict)


class TestResult(Base):
    __tablename__ = "test_results"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id = Column(String, ForeignKey("students.id"), nullable=False)
    subject = Column(Enum(Subject), nullable=False)
    score = Column(Integer, nullable=False)
    grade_equivalent = Column(Integer, nullable=False)
    percentile = Column(Integer, nullable=False)
    correct_count = Column(Integer, nullable=False)
    total_questions = Column(Integer, nullable=False)
    skill_breakdown = Column(JSON, nullable=False, default=dict)
    mastery_level = Column(Enum(MasteryLevel), nullable=False)
    exam_type = Column(Enum(ExamType), nullable=True)
    timed = Column(Boolean, nullable=False, default=False)
    time_limit_sec = Column(Integer, nullable=True)
    section = Column(String, nullable=True)
    source = Column(String, nullable=True)
    # Full mocks only: the estimated SAT score from app.mock_scoring (sections, total).
    scaled_score = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    student = relationship("Student", back_populates="test_results")
    user_answers = relationship("UserAnswer", back_populates="test_result", cascade="all, delete-orphan")


class UserAnswer(Base):
    __tablename__ = "user_answers"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    test_result_id = Column(String, ForeignKey("test_results.id"), nullable=False)
    question_id = Column(String, nullable=False)
    answer = Column(JSON, nullable=False)
    is_correct = Column(Boolean, nullable=False)
    time_spent = Column(Integer, nullable=False)
    # The student opened the AI hint before answering. Recorded, not yet scored.
    used_hint = Column(Boolean, nullable=False, default=False, server_default="false")

    test_result = relationship("TestResult", back_populates="user_answers")


class Theme(str, PyEnum):
    SYSTEM = "system"
    LIGHT = "light"
    DARK = "dark"


class LiveStatus(str, PyEnum):
    SCHEDULED = "scheduled"
    LIVE = "live"
    ENDED = "ended"
    CANCELLED = "cancelled"


class LiveSession(Base):
    __tablename__ = "live_sessions"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    course_id = Column(String, ForeignKey("courses.id"), nullable=False)
    title = Column(String(200), nullable=False)
    starts_at = Column(DateTime, nullable=False)
    duration_min = Column(Integer, nullable=False, default=60)
    meeting_url = Column(String(500), nullable=True)
    recording_url = Column(String(500), nullable=True)
    status = Column(Enum(LiveStatus), nullable=False, default=LiveStatus.SCHEDULED)
    max_students = Column(Integer, nullable=False, default=30)
    teacher_id = Column(String, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

class MeetingStatus(str, PyEnum):
    REQUESTED = "requested"
    SCHEDULED = "scheduled"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    DECLINED = "declined"


class TutorMeeting(Base):
    __tablename__ = "tutor_meetings"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id = Column(String, ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    course_id = Column(String, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    tutor_id = Column(String, ForeignKey("users.id"), nullable=True)
    topic = Column(String(300), nullable=False)
    scheduled_at = Column(DateTime, nullable=True)
    duration_min = Column(Integer, nullable=False, default=30)
    status = Column(Enum(MeetingStatus), nullable=False, default=MeetingStatus.REQUESTED)
    meeting_url = Column(String(500), nullable=True)
    student_notes = Column(Text, nullable=True)
    tutor_notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    student = relationship("Student")
    course = relationship("Course")
    tutor = relationship("User")


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id = Column(String, ForeignKey("students.id"), nullable=False)
    subject = Column(Enum(Subject), nullable=True)
    title = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(String, ForeignKey("chat_sessions.id"), nullable=False)
    role = Column(String(20), nullable=False)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class WritingSubmission(Base):
    __tablename__ = "writing_submissions"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id = Column(String, ForeignKey("students.id"), nullable=False)
    prompt = Column(Text, nullable=False)
    essay_text = Column(Text, nullable=False)
    ai_feedback = Column(JSON, nullable=True)
    human_grade = Column(JSON, nullable=True)
    status = Column(String(20), default="submitted")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class UserProfile(Base):
    __tablename__ = "user_profiles"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, ForeignKey("users.id"), nullable=False, unique=True)
    xp = Column(Integer, nullable=False, default=0)
    level = Column(Integer, nullable=False, default=1)
    streak_days = Column(Integer, nullable=False, default=0)
    last_active = Column(Date, nullable=True)
    badges = Column(JSON, nullable=False, default=list)
    display_name = Column(String(80), nullable=True)
    bio = Column(Text, nullable=True)
    theme = Column(String(10), nullable=False, server_default="system", default="system")
    notify_weekly_email = Column(Boolean, nullable=False, server_default=text("true"), default=True)
    notify_practice_tips = Column(Boolean, nullable=False, server_default=text("false"), default=False)

    user = relationship("User", backref="profile")


class DiagnosticResult(Base):
    __tablename__ = "diagnostic_results"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id = Column(String, ForeignKey("students.id"), nullable=False)
    subject = Column(Enum(Subject), nullable=False)
    grade_level_equivalent = Column(Integer, nullable=False)
    skill_gaps = Column(JSON, nullable=False, default=list)
    recommended_courses = Column(JSON, nullable=False, default=list)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class StudyPlan(Base):
    __tablename__ = "study_plans"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id = Column(String, ForeignKey("students.id"), nullable=False)
    title = Column(String(200), nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    target_exam = Column(String(50), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    items = relationship("StudyPlanItem", back_populates="plan", cascade="all, delete-orphan")
    student = relationship("Student", back_populates="study_plans")

class StudyPlanItem(Base):
    __tablename__ = "study_plan_items"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    study_plan_id = Column(String(36), ForeignKey("study_plans.id"), nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    due_date = Column(Date, nullable=True)
    status = Column(String(20), default="scheduled")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    plan = relationship("StudyPlan", back_populates="items")


class Subscription(Base):
    __tablename__ = "subscriptions"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    stripe_subscription_id = Column(String(100), nullable=True, unique=True)
    stripe_customer_id = Column(String(100), nullable=True)
    plan = Column(String(50), nullable=False, default="monthly")  # monthly, annual, lifetime
    status = Column(String(50), nullable=False, default="active")  # active, cancelled, past_due
    current_period_end = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

class ForumPost(Base):
    __tablename__ = "forum_posts"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    course_id = Column(String, ForeignKey("courses.id"), nullable=False)
    student_id = Column(String, ForeignKey("students.id"), nullable=False)
    title = Column(String, nullable=False)
    body = Column(Text, nullable=False)
    tags = Column(JSON, nullable=False, default=list)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    student = relationship("Student")
    course = relationship("Course")


class PersonalizedCourseStatus(str, PyEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    COMPLETED = "completed"
    ABANDONED = "abandoned"


class PersonalizedCourse(Base):
    __tablename__ = "personalized_courses"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id = Column(String, ForeignKey("students.id"), nullable=False)
    base_course_id = Column(String, ForeignKey("courses.id"), nullable=False)
    unit_ids = Column(JSON, nullable=False, default=list)
    status = Column(Enum(PersonalizedCourseStatus), nullable=False, default=PersonalizedCourseStatus.DRAFT)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=True)

    __table_args__ = (UniqueConstraint("student_id", "base_course_id"),)


class CourseGoal(Base):
    """What a student committed to after their diagnostic, and how to tell if they got there.

    scope is a plain String, not an Enum: every enum type in this schema is created
    from member names, and adding another one is a migration hazard for no gain.
    """
    __tablename__ = "course_goals"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id = Column(String, ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    course_id = Column(String, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    scope = Column(String(20), nullable=False, default="weak_units")
    # Skills the diagnostic flagged weak — the things this student is here to fix.
    target_skills = Column(JSON, nullable=False, default=list)
    # {skill: percent} at diagnostic time, so progress can be shown as before/after.
    baseline = Column(JSON, nullable=False, default=dict)
    target_mastery = Column(Integer, nullable=False, default=70)
    target_exam_score = Column(Integer, nullable=False, default=70)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    achieved_at = Column(DateTime, nullable=True)

    student = relationship("Student")
    course = relationship("Course")
    __table_args__ = (UniqueConstraint("student_id", "course_id"),)


class FinalExam(Base):
    __tablename__ = "final_exams"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    course_id = Column(String, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    prompt = Column(Text, nullable=False)
    question_type = Column("type", Enum(QuestionType), nullable=False)
    options = Column(JSON, nullable=True)
    correct_answer = Column("correct_answer", JSON, nullable=False)
    skill = Column(String, nullable=False)
    difficulty = Column(Enum(Difficulty), nullable=False, default=Difficulty.MEDIUM)
    order_index = Column(Integer, nullable=False, default=0)


class FinalExamAttempt(Base):
    __tablename__ = "final_exam_attempts"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id = Column(String, ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    course_id = Column(String, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    score = Column(Integer, nullable=False)
    passed = Column(Boolean, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class Certificate(Base):
    __tablename__ = "certificates"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id = Column(String, ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    course_id = Column(String, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    earned_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    final_score = Column(Integer, nullable=False)
    status = Column(Enum(CertificateStatus), nullable=False, default=CertificateStatus.EARNED)
    certificate_hash = Column(String, nullable=False)

    __table_args__ = (UniqueConstraint("student_id", "course_id"),)

class Testimonial(Base):
    """A quote from a parent or student. Submitted publicly, published by an admin.

    ponytail: no rating column — the marketing cards draw a fixed 5 stars, and
    nobody has asked for a per-quote score.
    """
    __tablename__ = "testimonials"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, nullable=False, default="Anonymous")
    role = Column(String, nullable=False, default="Parent")
    quote = Column(Text, nullable=False)
    stars = Column(Integer, nullable=False, default=5)
    published = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class Rating(Base):
    """A student's star rating of one course or one lesson.

    target_type is a plain String for the same reason CourseGoal.scope is: adding an
    enum member to this schema is a migration hazard for no gain.
    """
    __tablename__ = "ratings"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id = Column(String, ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    target_type = Column(String(10), nullable=False)  # "course" | "lesson"
    target_id = Column(String, nullable=False)
    stars = Column(Integer, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (UniqueConstraint("student_id", "target_type", "target_id"),)


def _rating_aggregates(target_type: str, id_column):
    """Average and count of real ratings, as read-only columns on the rated model.

    ponytail: a correlated subquery per row, so every course/lesson SELECT pays for it.
    Materialise onto the table with a trigger only if a listing query actually shows up slow.
    """
    where = (Rating.target_type == target_type, Rating.target_id == id_column)
    average = column_property(
        select(func.avg(Rating.stars)).where(*where).correlate_except(Rating).scalar_subquery()
    )
    count = column_property(
        select(func.count(Rating.id)).where(*where).correlate_except(Rating).scalar_subquery()
    )
    return average, count


# None until somebody actually rates it — the frontends hide the stars on None.
Course.rating, Course.review_count = _rating_aggregates("course", Course.id)
Lesson.rating, Lesson.review_count = _rating_aggregates("lesson", Lesson.id)


class InviteCode(Base):
    """A single-use code an admin issues once someone has paid. Creating an account —
    by password or by Google — claims one; an account that already exists never needs one."""
    __tablename__ = "invite_codes"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    code = Column(String, unique=True, nullable=False)
    note = Column(String, nullable=True)  # who paid, so the admin can tell codes apart
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    used_at = Column(DateTime, nullable=True)
    used_by_user_id = Column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    used_by = relationship("User")

    @property
    def used_by_email(self):
        return self.used_by.email if self.used_by else None
