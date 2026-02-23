# routes/admin_routes.py
import pandas as pd
import io
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from functools import wraps
from models import User, Student, Staff, Setting, Semester, Attendance, db
from sqlalchemy import or_, func
from datetime import datetime

admin_bp = Blueprint('admin', __name__)

# =========================================================
# === SECURITY: ADMIN ONLY DECORATOR ===
# =========================================================
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('Admin access required.', 'danger')
            return redirect(url_for('auth_bp.login'))
        return f(*args, **kwargs)
    return decorated_function

# =========================================================
# === HELPERS: BRANCH LOADER & FUZZY MAPPING ===
# =========================================================
def get_branches(college_id):
    """Fetches branches from settings table or returns defaults."""
    setting = Setting.query.filter_by(setting_key='college_branches', college_id=college_id).first()
    if setting and setting.setting_value:
        return [b.strip() for b in setting.setting_value.split(',') if b.strip()]
    return ['CSE', 'ECE', 'MECH', 'CIVIL', 'General']

def find_col(cols, keys):
    """Finds a column index by searching for keywords in the header list."""
    for col in cols:
        c_clean = str(col).strip().lower()
        for k in keys:
            if k in c_clean:
                return col
    return None

# =========================================================
# === 1. MASTER DASHBOARD ===
# =========================================================
@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    cid = current_user.college_id
    total_students = Student.query.filter_by(college_id=cid).count()
    total_staff = Staff.query.filter_by(college_id=cid).count()
    total_users = User.query.filter_by(college_id=cid).count()
    students = Student.query.filter_by(college_id=cid).order_by(Student.student_id.desc()).limit(10).all()
    
    return render_template('admin/dashboard.html', 
                           total_students=total_students, 
                           total_staff=total_staff, 
                           total_users=total_users, 
                           students=students)

# =========================================================
# === 2. STUDENT MANAGEMENT (CRUD & BULK UPLOAD) ===
# =========================================================
@admin_bp.route('/add-student', methods=['GET', 'POST'])
@login_required
@admin_required
def add_student():
    cid = current_user.college_id
    branches = get_branches(cid)

    if request.method == 'POST':
        # --- BULK EXCEL UPLOAD LOGIC ---
        if 'file' in request.files and request.files['file'].filename != '':
            file = request.files['file']
            try:
                df = pd.read_excel(file)
                cols = df.columns.tolist()

                # EXTENDED FUZZY MAPPING
                m_uname = find_col(cols, ['username', 'user', 'login', 'id', 'uid'])
                m_pass  = find_col(cols, ['password', 'pwd', 'pass', 'secret', 'code'])
                m_pin   = find_col(cols, ['pin', 'roll', 'reg', 'usn', 'admission', 'index', 'number'])
                m_name  = find_col(cols, ['full name', 'student name', 'name', 'candidate', 'display'])
                m_branch= find_col(cols, ['branch', 'dept', 'department', 'course', 'stream', 'major'])
                m_year  = find_col(cols, ['year', 'batch', 'session', 'academic year', 'class'])
                m_sem   = find_col(cols, ['semester', 'sem', 'term', 'level', 'period'])
                m_pname = find_col(cols, ['parent name', 'father', 'mother', 'guardian'])
                m_pcont = find_col(cols, ['parent contact', 'mobile', 'phone', 'tel', 'cell', 'sms'])

                if not m_uname:
                    flash("Excel must contain a 'Username' column.", "danger")
                    return redirect(url_for('admin.add_student'))

                count = 0
                for _, row in df.iterrows():
                    uname = str(row.get(m_uname, '')).strip()
                    if not uname or uname == 'nan': continue

                    user = User.query.filter_by(username=uname, college_id=cid).first()
                    if not user:
                        user = User(username=uname, role='student', college_id=cid)
                        db.session.add(user)
                    
                    user.full_name = str(row.get(m_name, 'Student'))
                    user.set_password(str(row.get(m_pass, 'Student@123')))
                    db.session.flush()

                    student = Student.query.filter_by(user_id=user.id, college_id=cid).first()
                    if not student:
                        student = Student(user_id=user.id, college_id=cid)
                        db.session.add(student)
                    
                    student.roll_no = str(row.get(m_pin, uname))
                    student.branch = str(row.get(m_branch, 'General'))
                    y_val = str(row.get(m_year, '2024'))
                    student.exam_year = int(y_val) if y_val.isdigit() else 2024
                    s_val = str(row.get(m_sem, '1'))
                    student.semester = int(s_val) if s_val.isdigit() else 1
                    student.parent_name = str(row.get(m_pname, ''))
                    student.parent_contact = str(row.get(m_pcont, ''))
                    count += 1
                
                db.session.commit()
                flash(f'Import Success! {count} students updated/created.', 'success')
                return redirect(url_for('admin.view_students'))
            except Exception as e:
                db.session.rollback()
                flash(f'Excel Error: {str(e)}', 'danger')
                return redirect(url_for('admin.add_student'))

        # --- MANUAL FORM LOGIC ---
        username = request.form.get('username')
        if User.query.filter_by(username=username, college_id=cid).first():
            flash('Username exists.', 'danger')
            return redirect(url_for('admin.add_student'))
        
        user = User(username=username, role='student', full_name=request.form.get('full_name'), college_id=cid)
        user.set_password(request.form.get('password'))
        db.session.add(user)
        db.session.flush() 
        
        student = Student(user_id=user.id, roll_no=request.form.get('roll_no'), branch=request.form.get('branch'), 
                          semester=request.form.get('semester'), parent_contact=request.form.get('parent_contact'), college_id=cid)
        db.session.add(student)
        db.session.commit()
        flash('Student added successfully.', 'success')
        return redirect(url_for('admin.view_students'))
        
    return render_template('admin/add_student.html', branches=branches)

@admin_bp.route('/view-students')
@login_required
@admin_required
def view_students():
    search_query = request.args.get('q', '').strip()
    cid = current_user.college_id
    query = Student.query.filter_by(college_id=cid)
    if search_query:
        query = query.join(User).filter(or_(Student.roll_no.ilike(f'%{search_query}%'), User.full_name.ilike(f'%{search_query}%')))
    students = query.all()
    branches = get_branches(cid)
    return render_template('admin/view_students.html', students=students, available_branches=branches)

@admin_bp.route('/edit-student/<int:student_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_student(student_id):
    student = Student.query.filter_by(student_id=student_id, college_id=current_user.college_id).first_or_404()
    branches = get_branches(current_user.college_id)
    if request.method == 'POST':
        student.user_account.full_name = request.form.get('full_name')
        student.branch = request.form.get('branch')
        student.semester = request.form.get('semester')
        student.parent_contact = request.form.get('parent_contact')
        db.session.commit()
        flash('Student updated successfully.', 'success')
        return redirect(url_for('admin.view_students'))
    return render_template('admin/edit_student.html', student=student, branches=branches)

@admin_bp.route('/delete-student/<int:student_id>', methods=['POST'])
@login_required
@admin_required
def delete_student(student_id):
    student = Student.query.filter_by(student_id=student_id, college_id=current_user.college_id).first_or_404()
    user = student.user_account
    db.session.delete(student)
    if user: db.session.delete(user)
    db.session.commit()
    flash('Student deleted.', 'success')
    return redirect(url_for('admin.view_students'))

@admin_bp.route('/delete-all-students', methods=['POST'])
@login_required
@admin_required
def delete_all_students():
    cid = current_user.college_id
    student_users = db.session.query(Student.user_id).filter_by(college_id=cid).all()
    u_ids = [u[0] for u in student_users]
    Student.query.filter_by(college_id=cid).delete()
    User.query.filter(User.id.in_(u_ids)).delete(synchronize_session=False)
    db.session.commit()
    flash('All student records wiped.', 'warning')
    return redirect(url_for('admin.view_students'))

# =========================================================
# === 3. STAFF MANAGEMENT ===
# =========================================================
@admin_bp.route('/add-staff', methods=['GET', 'POST'])
@login_required
@admin_required
def add_staff():
    cid = current_user.college_id
    branches = get_branches(cid)
    if request.method == 'POST':
        username = request.form.get('username')
        if User.query.filter_by(username=username, college_id=cid).first():
            flash('Username exists.', 'danger')
            return redirect(url_for('admin.add_staff'))
        user = User(username=username, role='staff', full_name=request.form.get('full_name'), contact_no=request.form.get('contact_no'), college_id=cid)
        user.set_password(request.form.get('password'))
        db.session.add(user)
        db.session.flush()
        staff = Staff(user_id=user.id, branch=request.form.get('branch'), college_id=cid)
        db.session.add(staff)
        db.session.commit()
        flash('Staff added.', 'success')
        return redirect(url_for('admin.view_staff'))
    return render_template('admin/add_staff.html', branches=branches)

@admin_bp.route('/view-staff')
@login_required
@admin_required
def view_staff():
    staff_list = Staff.query.filter_by(college_id=current_user.college_id).all()
    return render_template('admin/view_staff.html', staff=staff_list)

@admin_bp.route('/edit-staff/<int:staff_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_staff(staff_id):
    staff = Staff.query.filter_by(staff_id=staff_id, college_id=current_user.college_id).first_or_404()
    branches = get_branches(current_user.college_id)
    if request.method == 'POST':
        staff.user_account.full_name = request.form.get('full_name')
        staff.user_account.contact_no = request.form.get('contact_no')
        staff.branch = request.form.get('branch')
        db.session.commit()
        flash('Staff updated.', 'success')
        return redirect(url_for('admin.view_staff'))
    return render_template('admin/edit_staff.html', staff=staff, branches=branches)

@admin_bp.route('/delete-staff/<int:staff_id>', methods=['POST'])
@login_required
@admin_required
def delete_staff(staff_id):
    staff = Staff.query.filter_by(staff_id=staff_id, college_id=current_user.college_id).first_or_404()
    user = staff.user_account
    db.session.delete(staff)
    if user: db.session.delete(user)
    db.session.commit()
    flash('Staff removed.', 'success')
    return redirect(url_for('admin.view_staff'))

# =========================================================
# === 4. HOD MANAGEMENT ===
# =========================================================
@admin_bp.route('/add-hod', methods=['GET', 'POST'])
@login_required
@admin_required
def add_hod():
    cid = current_user.college_id
    branches = get_branches(cid)
    if request.method == 'POST':
        dept = request.form.get('department')
        user = User(username=request.form.get('username'), role='cse_hod' if dept=='CSE' else 'ec_hod', full_name=request.form.get('full_name'), department=dept, contact_no=request.form.get('contact_no'), college_id=cid)
        user.set_password(request.form.get('password'))
        db.session.add(user)
        db.session.commit()
        flash('HOD assigned.', 'success')
        return redirect(url_for('admin.view_hods'))
    return render_template('admin/add_hod.html', branches=branches)

@admin_bp.route('/view-hods')
@login_required
@admin_required
def view_hods():
    hods = User.query.filter(User.role.endswith('_hod'), User.college_id == current_user.college_id).all()
    return render_template('admin/view_hods.html', hods=hods)

@admin_bp.route('/edit-hod/<int:hod_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_hod(hod_id):
    hod = User.query.filter_by(id=hod_id, college_id=current_user.college_id).first_or_404()
    branches = get_branches(current_user.college_id)
    if request.method == 'POST':
        hod.full_name = request.form.get('full_name')
        hod.department = request.form.get('department')
        hod.contact_no = request.form.get('contact_no')
        db.session.commit()
        flash('HOD updated.', 'success')
        return redirect(url_for('admin.view_hods'))
    return render_template('admin/edit_hod.html', hod=hod, branches=branches)

@admin_bp.route('/delete-hod/<int:hod_id>', methods=['POST'])
@login_required
@admin_required
def delete_hod(hod_id):
    hod = User.query.filter_by(id=hod_id, college_id=current_user.college_id).first_or_404()
    db.session.delete(hod)
    db.session.commit()
    flash('HOD removed.', 'success')
    return redirect(url_for('admin.view_hods'))

@admin_bp.route('/hod-details/<int:hod_id>')
@login_required
@admin_required
def hod_details(hod_id):
    hod = User.query.filter_by(id=hod_id, college_id=current_user.college_id).first_or_404()
    dept = hod.department
    cid = current_user.college_id
    staff_count = Staff.query.filter_by(branch=dept, college_id=cid).count()
    students = Student.query.filter_by(branch=dept, college_id=cid).all()
    sem_counts = [0] * 8 
    for s in students:
        if s.semester and 1 <= s.semester <= 8: sem_counts[s.semester - 1] += 1
    return render_template('admin/hod_details.html', hod=hod, staff_count=staff_count, student_count=len(students), students=students, sem_labels=[f"Sem {i}" for i in range(1, 9)], sem_data=sem_counts)

# =========================================================
# === 5. SYSTEM SETTINGS & SEMESTERS ===
# =========================================================
@admin_bp.route('/settings', methods=['GET', 'POST'])
@login_required
@admin_required
def settings():
    cid = current_user.college_id
    if request.method == 'POST':
        keys = ['college_name', 'college_branches', 'college_latitude', 'college_longitude', 'allowed_radius_meters', 'sms_enabled']
        for key in keys:
            val = request.form.get(key)
            if val is not None:
                s = Setting.query.filter_by(setting_key=key, college_id=cid).first()
                if not s: s = Setting(setting_key=key, college_id=cid)
                s.setting_value = val
        db.session.commit()
        flash('Settings updated.', 'success')
    settings_all = {s.setting_key: s.setting_value for s in Setting.query.filter_by(college_id=cid).all()}
    return render_template('admin/settings.html', settings=settings_all)

@admin_bp.route('/manage-semesters', methods=['GET', 'POST'])
@login_required
@admin_required
def manage_semesters():
    cid = current_user.college_id
    if request.method == 'POST':
        new_sem = Semester(branch=request.form.get('branch'), semester_num=int(request.form.get('semester_num')), is_active=True, college_id=cid)
        db.session.add(new_sem); db.session.commit()
    semesters = Semester.query.filter_by(college_id=cid).all()
    return render_template('admin/manage_semesters.html', semesters=semesters)

@admin_bp.route('/end-semester/<int:sem_id>', methods=['POST'])
@login_required
@admin_required
def end_semester(sem_id):
    sem = Semester.query.filter_by(id=sem_id, college_id=current_user.college_id).first_or_404()
    sem.is_active = False; db.session.commit()
    flash('Semester finalized.', 'info')
    return redirect(url_for('admin.manage_semesters'))

# =========================================================
# === 6. ATTENDANCE LOGS & STUDENT VIEW ===
# =========================================================
@admin_bp.route('/attendance-logs')
@login_required
@admin_required
def view_attendance_logs():
    all_logs = Attendance.query.filter_by(college_id=current_user.college_id).order_by(Attendance.date.desc()).all()
    return render_template('admin/attendance_logs.html', logs=all_logs)

@admin_bp.route('/student-profile/<int:student_id>')
@login_required
@admin_required
def student_details(student_id):
    student = Student.query.filter_by(student_id=student_id, college_id=current_user.college_id).first_or_404()
    records = student.attendances
    total = len(records)
    present = len([r for r in records if r.status == 'Present'])
    percentage = (present / total * 100) if total > 0 else 0
    return render_template('admin/student_details.html', student=student, records=records, percentage=percentage)