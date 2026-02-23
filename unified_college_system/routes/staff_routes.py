# routes/staff_routes.py
import pytz
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from models import db, Student, Attendance, Setting, Staff, Semester, UploadedFile
from services.sms_service import send_absent_notification_sms
from datetime import datetime
from sqlalchemy import distinct
from functools import wraps
from math import sin, cos, sqrt, atan2, radians

staff_bp = Blueprint('staff', __name__)

def get_ist_time():
    ist_tz = pytz.timezone('Asia/Kolkata')
    return datetime.now(ist_tz)

def staff_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'staff':
            flash('Access restricted to staff.', 'danger')
            return redirect(url_for('auth_bp.login'))
        return f(*args, **kwargs)
    return decorated_function

def calculate_distance(lat1, lon1, lat2, lon2):
    R = 6371e3
    lat1_rad, lat2_rad = radians(lat1), radians(lat2)
    delta_lat, delta_lon = radians(lat2 - lat1), radians(lon2 - lon1)
    a = sin(delta_lat / 2)**2 + cos(lat1_rad) * cos(lat2_rad) * sin(delta_lon / 2)**2
    c = 2 * atan2(sqrt(a), sqrt(1 - a))
    return R * c

# =========================================================
# === 1. STAFF HUB DASHBOARD (ATTENDANCE + MARKS) ===
# =========================================================
@staff_bp.route('/dashboard', methods=['GET', 'POST'])
@login_required
@staff_required
def dashboard():
    cid = current_user.college_id
    ist_now = get_ist_time()
    today = ist_now.date()
    
    # --- POST: FETCH STUDENTS FOR ATTENDANCE ---
    if request.method == 'POST':
        branch = request.form.get('branch')
        semester = request.form.get('semester')
        period = request.form.get('period')
        subject = request.form.get('subject')
        
        if not all([branch, semester, period, subject]):
            flash('All attendance fields are required.', 'danger')
            return redirect(url_for('staff.dashboard'))
        
        # Check duplicate attendance
        existing = Attendance.query.filter_by(
            college_id=cid, date=today, period=period, subject=subject
        ).first()
        
        if existing:
            flash(f'Attendance for "{subject}" (Period {period}) already logged.', 'warning')
            return redirect(url_for('staff.dashboard'))
        
        students = Student.query.filter_by(
            college_id=cid, branch=branch, semester=semester
        ).order_by(Student.roll_no).all()
        
        if not students:
            flash('No students found for this class.', 'warning')
            return redirect(url_for('staff.dashboard'))
        
        # Go to marking table
        return render_template('staff/mark_attendance.html', 
                               students=students, 
                               date=today.strftime('%d-%b-%Y'), 
                               period=period, 
                               subject=subject,
                               branch=branch,
                               semester=semester)

    # --- GET: LOAD DASHBOARD DATA (Attendance + Academic) ---
    
    # 1. Branches
    setting = Setting.query.filter_by(setting_key='college_branches', college_id=cid).first()
    branches = [b.strip() for b in setting.setting_value.split(',')] if setting else ['CSE', 'ECE', 'MECH', 'CIVIL']
    
    # 2. Semesters
    active_sems = Semester.query.filter_by(college_id=cid, is_active=True).all()
    semesters = sorted(list(set([s.semester_num for s in active_sems]))) or [1,2,3,4,5,6,7,8]
    
    # 3. Academic Stats (File Count)
    upload_count = UploadedFile.query.filter_by(uploaded_by=current_user.id, college_id=cid).count()
    
    return render_template('staff/dashboard.html', 
                           branches=branches, 
                           semesters=semesters, 
                           upload_count=upload_count)

# =========================================================
# === 2. SUBMIT ATTENDANCE LOGIC ===
# =========================================================
@staff_bp.route('/submit-attendance', methods=['POST'])
@login_required
@staff_required
def submit_attendance():
    cid = current_user.college_id
    settings = {s.setting_key: s.setting_value for s in Setting.query.filter_by(college_id=cid).all()}
    
    # Geolocation Check
    if settings.get('geolocation_enabled') == '1':
        try:
            user_lat = float(request.form.get('latitude'))
            user_lon = float(request.form.get('longitude'))
            college_lat = float(settings.get('college_latitude'))
            college_lon = float(settings.get('college_longitude'))
            radius = int(settings.get('allowed_radius_meters', 100))
            
            dist = calculate_distance(college_lat, college_lon, user_lat, user_lon)
            if dist > radius:
                flash(f'Attendance Failed. You are {int(dist)}m away.', 'danger')
                return redirect(url_for('staff.dashboard'))
        except (ValueError, TypeError):
            flash('Location error. Enable GPS.', 'danger')
            return redirect(url_for('staff.dashboard'))
    
    # Save Attendance
    student_ids = request.form.getlist('student_id')
    period = request.form.get('period')
    subject = request.form.get('subject')
    
    ist_now = get_ist_time()
    attendance_date = ist_now.date()
    time_str = ist_now.strftime('%I:%M %p')

    staff_profile = current_user.staff_profile

    for student_id in student_ids:
        status = request.form.get(f'status_{student_id}')
        if status:
            record = Attendance(
                college_id=cid,
                staff_id=staff_profile.staff_id, 
                student_id=student_id, 
                date=attendance_date, 
                period=int(period), 
                subject=subject, 
                status=status
            )
            db.session.add(record)
            
            # SMS Logic
            if status == 'Absent' and settings.get('sms_enabled') == 'yes':
                student = Student.query.get(student_id)
                if student and student.parent_contact:
                    send_absent_notification_sms(
                        to_number=student.parent_contact, 
                        student_name=student.user_account.full_name, 
                        date_str=attendance_date.strftime('%d-%b-%Y'), 
                        period=period,
                        subject=subject,
                        time_str=time_str
                    )
    
    db.session.commit()
    flash(f'Attendance submitted at {time_str}!', 'success')
    return redirect(url_for('staff.dashboard'))

# =========================================================
# === 3. ATTENDANCE HISTORY ===
# =========================================================
@staff_bp.route('/attendance-history', methods=['GET', 'POST'])
@login_required
@staff_required
def attendance_history():
    cid = current_user.college_id
    records = None
    search_date = ""
    
    if request.method == 'POST':
        search_date = request.form.get('date')
        if search_date:
            try:
                date_obj = datetime.strptime(search_date, '%Y-%m-%d').date()
                records = Attendance.query.filter_by(college_id=cid, date=date_obj).order_by(Attendance.period).all()
            except ValueError:
                flash('Invalid date format.', 'danger')
                
    return render_template('staff/attendance_history.html', records=records, search_date=search_date)