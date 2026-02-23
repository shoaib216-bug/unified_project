# routes/hod_routes.py
import os
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from sqlalchemy import func
from models import db, User, Staff, Student, Attendance
from functools import wraps

hod_bp = Blueprint('hod', __name__)

# --- SECURITY DECORATOR ---
def hod_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Logic: Allow if role is 'cse_hod', 'ec_hod', or any role ending in '_hod'
        if not current_user.is_authenticated or not current_user.role.endswith('_hod'):
            flash('Access restricted to HODs only.', 'danger')
            return redirect(url_for('auth_bp.login'))
        return f(*args, **kwargs)
    return decorated_function

# --- 1. DASHBOARD (Fully Dynamic based on DB Department) ---
@hod_bp.route('/dashboard')
@login_required
@hod_required
def dashboard():
    # SCOPE: Get current college ID and the HOD's assigned department
    cid = current_user.college_id
    dept = current_user.department 

    if not dept:
        flash("System Error: No department assigned to your profile. Please contact Admin.", "danger")
        return redirect(url_for('auth_bp.profile'))

    # --- HOD LOGIC BY DEPARTMENT ---
    if dept == 'General':
        # General HOD sees Staff in 'General' and Students in Semester 1-4
        staff_count = Staff.query.filter_by(college_id=cid, branch='General').count()
        students = Student.query.filter(Student.college_id == cid, Student.semester <= 4).order_by(Student.roll_no).all()
    else:
        # Standard HOD sees only their specific department's Staff and Students
        staff_count = Staff.query.filter_by(college_id=cid, branch=dept).count()
        students = Student.query.filter_by(college_id=cid, branch=dept).order_by(Student.roll_no).all()

    student_count = len(students)

    # Prepare Graph Data (Semester Distribution 1-8)
    sem_counts = [0] * 8 
    for s in students:
        try:
            sem = int(s.semester) 
            if 1 <= sem <= 8:
                sem_counts[sem - 1] += 1
        except: continue

    sem_labels = [f"Sem {i}" for i in range(1, 9)]
    
    return render_template('hod/dashboard.html', 
                           dept=dept, 
                           student_count=student_count, 
                           staff_count=staff_count,
                           students=students,      
                           sem_labels=sem_labels,  
                           sem_data=sem_counts)

# --- 2. STUDENT DETAILS (With College Isolation) ---
@hod_bp.route('/student_details/<int:student_id>')
@login_required
@hod_required
def student_details(student_id):
    cid = current_user.college_id
    hod_dept = current_user.department
    
    # Fetch student belonging ONLY to this college
    student = Student.query.filter_by(student_id=student_id, college_id=cid).first_or_404()

    # Authorization Check
    authorized = False
    if hod_dept == 'General':
        if student.semester and student.semester <= 4:
            authorized = True
    else:
        if hod_dept == student.branch:
            authorized = True

    if not authorized:
        flash(f"Access Denied: You are the HOD of {hod_dept}, but this student is in {student.branch}.", "danger")
        return redirect(url_for('hod.dashboard'))

    # Fetch Attendance History
    attendance_records = Attendance.query.filter_by(student_id=student.student_id).order_by(Attendance.date.desc()).all()
    total_classes = len(attendance_records)
    present_count = sum(1 for a in attendance_records if a.status == 'Present')
    percentage = (present_count / total_classes * 100) if total_classes > 0 else 0

    return render_template('hod/student_details.html', 
                           student=student,
                           attendance=attendance_records,
                           total=total_classes,
                           present=present_count,
                           percentage=round(percentage, 2))

# --- 3. VIEW STAFF LIST ---
@hod_bp.route('/my-staff')
@login_required
@hod_required
def view_dept_staff():
    cid = current_user.college_id
    dept = current_user.department
    staff_list = Staff.query.filter_by(college_id=cid, branch=dept).all()
    return render_template('hod/view_staff.html', staff=staff_list)

# --- 4. VIEW STUDENTS LIST ---
@hod_bp.route('/my-students')
@login_required
@hod_required
def view_dept_students():
    cid = current_user.college_id
    dept = current_user.department
    if dept == 'General':
        students = Student.query.filter(Student.college_id == cid, Student.semester <= 4).order_by(Student.roll_no).all()
    else:
        students = Student.query.filter_by(college_id=cid, branch=dept).order_by(Student.roll_no).all()
    return render_template('hod/view_students.html', students=students)

# --- 5. STAFF DETAILS ---
@hod_bp.route('/staff_details/<int:staff_id>')
@login_required
@hod_required
def staff_details(staff_id):
    cid = current_user.college_id
    my_dept = current_user.department
    
    staff = Staff.query.filter_by(staff_id=staff_id, college_id=cid).first_or_404()
    
    if staff.branch != my_dept:
        flash("Access Denied: This staff member is not in your department.", "danger")
        return redirect(url_for('hod.view_dept_staff'))

    # Get history of classes taken by this staff member
    attendance_history = Attendance.query.filter_by(staff_id=staff.staff_id).order_by(Attendance.date.desc()).all()

    return render_template('hod/staff_details.html', staff=staff, history=attendance_history)

# --- 6. UPLOAD TIMETABLE ---
@hod_bp.route('/upload_timetable/<int:staff_id>', methods=['POST'])
@login_required
@hod_required
def upload_timetable(staff_id):
    cid = current_user.college_id
    staff = Staff.query.filter_by(staff_id=staff_id, college_id=cid).first_or_404()
    
    file = request.files.get('timetable')
    if not file or file.filename == '':
        flash('No file selected.', 'danger')
        return redirect(url_for('hod.staff_details', staff_id=staff_id))

    filename = secure_filename(f"timetable_{cid}_{staff.staff_id}_{file.filename}")
    upload_folder = os.path.join(current_app.root_path, 'static', 'uploads', 'timetables')
    os.makedirs(upload_folder, exist_ok=True)
    file.save(os.path.join(upload_folder, filename))
    
    staff.timetable_file = filename
    db.session.commit()
    flash('Timetable updated successfully!', 'success')
    return redirect(url_for('hod.staff_details', staff_id=staff_id))

# --- 7. DELETE TIMETABLE ---
@hod_bp.route('/delete_timetable/<int:staff_id>', methods=['POST'])
@login_required
@hod_required
def delete_timetable(staff_id):
    cid = current_user.college_id
    staff = Staff.query.filter_by(staff_id=staff_id, college_id=cid).first_or_404()
    
    if staff.timetable_file:
        file_path = os.path.join(current_app.root_path, 'static', 'uploads', 'timetables', staff.timetable_file)
        if os.path.exists(file_path):
            os.remove(file_path)
        staff.timetable_file = None
        db.session.commit()
        flash('Timetable removed.', 'success')
    
    return redirect(url_for('hod.staff_details', staff_id=staff_id))