# models/unified_models.py
from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from . import db

# =========================================================
# === 1. CORE SYSTEM TABLES (Multi-Tenancy & Auth) ===
# =========================================================

class College(db.Model):
    """The master tenant table. Every independent college gets one row here."""
    __tablename__ = 'colleges'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    users = db.relationship('User', back_populates='college_ref', lazy=True)


class Institution(db.Model):
    """Compatibility table for Project 1 'Institution' logic."""
    __tablename__ = 'institution'
    id = db.Column(db.Integer, primary_key=True)
    college_id = db.Column(db.Integer, db.ForeignKey('colleges.id'), nullable=False)
    name = db.Column(db.String(255), nullable=False)


class User(UserMixin, db.Model):
    """Unified Login for all roles (Admin, HOD, Staff, Student, Warden)."""
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    college_id = db.Column(db.Integer, db.ForeignKey('colleges.id'), nullable=False)

    username = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(150))
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(40), nullable=False)  # admin, staff, cse_hod, ec_hod, warden, student
    full_name = db.Column(db.String(150))
    department = db.Column(db.String(50))
    contact_no = db.Column(db.String(20))
    profile_image = db.Column(db.String(255), default='default.png')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Constraint: Allows same username (e.g. 'admin') in different colleges
    __table_args__ = (db.UniqueConstraint('username', 'college_id', name='_username_college_uc'),)

    # Relationships
    # (one-to-one style relationships)
    student_profile = db.relationship('Student', back_populates='user_account', uselist=False, cascade="all, delete-orphan")
    staff_profile = db.relationship('Staff', back_populates='user_account', uselist=False, cascade="all, delete-orphan")
    college_ref = db.relationship('College', back_populates='users')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def get_id(self):
        return str(self.id)


# =========================================================
# === 2. ACADEMIC & ATTENDANCE TABLES (Proj 1 & 2) ===
# =========================================================

class Subject(db.Model):
    __tablename__ = 'subjects'
    sub_code = db.Column(db.String(50), primary_key=True)
    college_id = db.Column(db.Integer, db.ForeignKey('colleges.id'), primary_key=True)
    sub_name = db.Column(db.String(255), nullable=False)
    branch = db.Column(db.String(50), nullable=False)
    year = db.Column(db.Integer, nullable=False)
    semester = db.Column(db.Integer, nullable=False)


class Student(db.Model):
    """
    Student model.

    IMPORTANT: Python attribute is `student_id` but DB column name is also `student_id`.
    App code throughout expects `student.student_id`, so we keep that attribute name.
    """
    __tablename__ = 'students'

    # Keep Python attribute student_id (used across your routes/code).
    # Map it to DB column named 'student_id'.
    student_id = db.Column('student_id', db.Integer, primary_key=True)

    college_id = db.Column(db.Integer, db.ForeignKey('colleges.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True)

    roll_no = db.Column(db.String(50), nullable=False)  # PIN
    branch = db.Column(db.String(50), nullable=False)
    exam_year = db.Column(db.Integer)
    semester = db.Column(db.Integer)
    parent_name = db.Column(db.String(100))
    parent_contact = db.Column(db.String(20))

    # Relationships
    user_account = db.relationship('User', back_populates='student_profile')
    attendances = db.relationship('Attendance', backref='student_ref', lazy=True, cascade="all, delete-orphan")
    marks = db.relationship('Mark', backref='student_ref', lazy=True, cascade="all, delete-orphan")


class Mark(db.Model):
    """Marks for students. Composite primary key (student_id, sub_code)."""
    __tablename__ = 'marks'

    student_id = db.Column(db.Integer, db.ForeignKey('students.student_id'), primary_key=True)
    sub_code = db.Column(db.String(50), primary_key=True)

    # Integer mark components
    mid1 = db.Column(db.Integer)
    mid2 = db.Column(db.Integer)
    internal = db.Column(db.Integer)
    end_sem = db.Column(db.Integer)
    attendance = db.Column(db.Integer)
    total = db.Column(db.Integer)

    # Results Analysis
    subject_score = db.Column(db.Numeric(5, 2))
    risk = db.Column(db.String(20))
    semester = db.Column(db.Integer)
    year = db.Column(db.Integer)

    # Passing Flags
    mid_fail = db.Column(db.Boolean, default=False)
    backlog = db.Column(db.Boolean, default=False)
    eligible_for_endsem = db.Column(db.Boolean, default=True)

    # Tracking
    uploaded_file_id = db.Column(db.Integer, db.ForeignKey('uploaded_files.id'), nullable=True)
    updated_on = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class StudentSemesterStat(db.Model):
    __tablename__ = "student_semester_stats"
    id = db.Column(db.Integer, primary_key=True)
    college_id = db.Column(db.Integer, db.ForeignKey('colleges.id'), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('students.student_id'), nullable=False)
    semester = db.Column(db.Integer, nullable=False)
    overall_score = db.Column(db.Float)
    risk = db.Column(db.String(16))
    computed_on = db.Column(db.DateTime, default=datetime.utcnow)


# =========================================================
# === 3. STAFF, HOSTEL & LOGGING TABLES (Proj 2 & 3) ===
# =========================================================

class Staff(db.Model):
    __tablename__ = 'staff'
    staff_id = db.Column(db.Integer, primary_key=True)
    college_id = db.Column(db.Integer, db.ForeignKey('colleges.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True)
    branch = db.Column(db.String(50))
    contact_no = db.Column(db.String(20))

    user_account = db.relationship('User', back_populates='staff_profile')


class Attendance(db.Model):
    __tablename__ = 'attendance'
    id = db.Column(db.Integer, primary_key=True)
    college_id = db.Column(db.Integer, db.ForeignKey('colleges.id'), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('students.student_id'))
    staff_id = db.Column(db.Integer, db.ForeignKey('staff.staff_id'))
    date = db.Column(db.Date, nullable=False)
    period = db.Column(db.Integer)
    subject = db.Column(db.String(100))
    status = db.Column(db.String(10))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)


class UploadedFile(db.Model):
    __tablename__ = 'uploaded_files'
    id = db.Column(db.Integer, primary_key=True)
    college_id = db.Column(db.Integer, db.ForeignKey('colleges.id'), nullable=False)
    file_name = db.Column(db.String(255), nullable=False)
    original_file_name = db.Column(db.String(255), nullable=False)
    exam_type = db.Column(db.String(20), nullable=False)
    uploaded_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    uploaded_on = db.Column(db.DateTime, default=datetime.utcnow)

    uploader = db.relationship('User', backref='uploads')
    marks = db.relationship('Mark', backref='source_file', lazy=True)


class HostelRequest(db.Model):
    __tablename__ = 'requests'
    id = db.Column(db.Integer, primary_key=True)
    college_id = db.Column(db.Integer, db.ForeignKey('colleges.id'), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('students.student_id'))
    student_name = db.Column(db.String(100))
    branch = db.Column(db.String(20))
    reason = db.Column(db.Text)
    from_date = db.Column(db.Date)
    to_date = db.Column(db.Date)
    status = db.Column(db.String(50), default='Pending (HOD)')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Notification(db.Model):
    __tablename__ = 'notifications'
    id = db.Column(db.Integer, primary_key=True)
    college_id = db.Column(db.Integer, db.ForeignKey('colleges.id'), nullable=False)
    to_role = db.Column(db.String(50))
    message = db.Column(db.Text)
    time = db.Column(db.DateTime, default=datetime.utcnow)


class HodReason(db.Model):
    __tablename__ = 'hod_reasons'
    id = db.Column(db.Integer, primary_key=True)
    college_id = db.Column(db.Integer, db.ForeignKey('colleges.id'), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('students.student_id'))
    hod_name = db.Column(db.String(100))
    hod_role = db.Column(db.String(50))
    reason = db.Column(db.Text)
    time = db.Column(db.DateTime, default=datetime.utcnow)


class Face(db.Model):
    __tablename__ = 'faces'
    id = db.Column(db.Integer, primary_key=True)
    college_id = db.Column(db.Integer, db.ForeignKey('colleges.id'), nullable=False)
    name = db.Column(db.String(100))
    image = db.Column(db.LargeBinary)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Setting(db.Model):
    __tablename__ = 'settings'
    id = db.Column(db.Integer, primary_key=True)
    college_id = db.Column(db.Integer, db.ForeignKey('colleges.id'), nullable=False)
    setting_key = db.Column(db.String(50))
    setting_value = db.Column(db.String(255))


class Semester(db.Model):
    __tablename__ = 'semesters'
    id = db.Column(db.Integer, primary_key=True)
    college_id = db.Column(db.Integer, db.ForeignKey('colleges.id'), nullable=False)
    branch = db.Column(db.String(100))
    semester_num = db.Column(db.Integer)
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    is_active = db.Column(db.Boolean, default=True)