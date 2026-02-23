# models/__init__.py
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

# Import ALL models so the rest of the app can find them
from .unified_models import (
    College,
    Institution, # <-- THIS WAS MISSING
    User,
    Student,
    Staff,
    Setting,
    Subject,
    Mark,
    UploadedFile,
    Semester,
    Attendance,
    HostelRequest,
    Notification,
    HodReason,
    Face,
    StudentSemesterStat
)