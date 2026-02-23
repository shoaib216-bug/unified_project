# routes/student_routes.py
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from models import db
from models.unified_models import HostelRequest, Notification, HodReason
from datetime import datetime

student_bp = Blueprint('student', __name__)

@student_bp.route('/dashboard')
@login_required
def dashboard():
    # FIX: Use 'auth_bp.login' instead of 'auth.login'
    if current_user.role != 'student':
        return redirect(url_for('auth_bp.login'))

    student_profile = current_user.student_profile
    if not student_profile:
        flash("Student profile not found", "warning")
        return render_template('student/dashboard.html', 
                               student={'name': current_user.full_name, 'branch': 'N/A', 'year': 'N/A'}, 
                               requests=[], notifications=[], reasons=[])

    my_requests = HostelRequest.query.filter_by(student_id=student_profile.student_id).order_by(HostelRequest.created_at.desc()).all()
    my_notifs = Notification.query.filter_by(to_role=f'student-{student_profile.student_id}').order_by(Notification.time.desc()).all()
    my_reasons = HodReason.query.filter_by(student_id=student_profile.student_id).order_by(HodReason.time.desc()).all()

    student_data = {
        'name': current_user.full_name,
        'branch': student_profile.branch,
        'year': student_profile.year
    }

    return render_template('student/dashboard.html', 
                           student=student_data, 
                           requests=my_requests, 
                           notifications=my_notifs, 
                           reasons=my_reasons)

@student_bp.route('/apply_leave', methods=['POST'])
@login_required
def apply_leave():
    reason = request.form.get('reason')
    from_date_str = request.form.get('from_date')
    to_date_str = request.form.get('to_date')
    
    # FIX: Use 'student.dashboard' (assuming blueprint is named 'student')
    if not from_date_str or not to_date_str:
        flash("Please select dates", "danger")
        return redirect(url_for('student.dashboard'))

    from_date = datetime.strptime(from_date_str, '%Y-%m-%d')
    to_date = datetime.strptime(to_date_str, '%Y-%m-%d')
    
    student_profile = current_user.student_profile

    new_req = HostelRequest(
        student_id=student_profile.student_id,
        student_name=current_user.full_name,
        branch=student_profile.branch,
        reason=reason,
        from_date=from_date,
        to_date=to_date,
        status='Pending (HOD)'
    )
    
    db.session.add(new_req)
    
    hod_role = 'cse_hod' if student_profile.branch == 'CSE' else 'ec_hod'
    notif = Notification(
        to_role=hod_role,
        message=f"New leave request from {current_user.full_name} ({student_profile.roll_no})"
    )
    db.session.add(notif)
    
    db.session.commit()
    flash("Request Submitted!", "success")
    
    return redirect(url_for('student.dashboard'))