from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from models import db
from models.unified_models import Student, Attendance
from datetime import datetime

attendance_bp = Blueprint('attendance_bp', __name__)

@attendance_bp.route('/dashboard')
@login_required
def dashboard():
    if current_user.role != 'staff':
        flash("Only staff can access this.", "danger")
        return redirect(url_for('index'))
    return render_template('staff/dashboard.html')

@attendance_bp.route('/mark/<branch>/<int:semester>', methods=['GET', 'POST'])
@login_required
def mark_attendance(branch, semester):
    students = Student.query.filter_by(branch=branch, semester=semester).all()
    
    if request.method == 'POST':
        date_today = datetime.now().date()
        period = request.form.get('period')
        subject = request.form.get('subject')

        for student in students:
            status = request.form.get(f'status_{student.student_id}')
            if status:
                att = Attendance(
                    student_id=student.student_id,
                    staff_id=current_user.staff_profile.staff_id,
                    date=date_today,
                    period=period,
                    subject=subject,
                    status=status
                )
                db.session.add(att)
        
        db.session.commit()
        flash("Attendance recorded successfully!", "success")
        return redirect(url_for('attendance_bp.dashboard'))

    return render_template('staff/mark_attendance.html', students=students, branch=branch, semester=semester)