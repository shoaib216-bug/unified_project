# routes/hostel_routes.py

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, session
from flask_login import login_required, current_user
from models import db
from models.unified_models import (
    User, Student, HostelRequest, Face, Notification, HodReason
)
from datetime import datetime
import io

# Face Recognition (now guaranteed installed)
import face_recognition
import numpy as np
from PIL import Image

hostel_bp = Blueprint('hostel', __name__)

# ---------------------------------------------------
# WARDEN DASHBOARD
# ---------------------------------------------------
@hostel_bp.route('/warden-dashboard')
@login_required
def warden_dashboard():
    # FIX: Allow 'admin' OR 'warden' to see this page
    if current_user.role not in ['warden', 'admin']:
        flash("Access Denied", "danger")
        return redirect(url_for('auth.login'))

    requests = HostelRequest.query.filter(
        HostelRequest.status.in_(['Pending (Warden)', 'Pending Parent Verification'])
    ).order_by(HostelRequest.created_at.desc()).all()

    notifications = Notification.query.filter_by(to_role='warden').order_by(Notification.time.desc()).all()

    return render_template('hostel/warden_dashboard.html', 
                           requests=requests, 
                           notifications=notifications)
    
# ---------------------------------------------------
# APPROVE REQUEST (WARDEN)
# ---------------------------------------------------
@hostel_bp.route('/approve/<int:req_id>', methods=['POST'])
@login_required
def warden_approve(req_id):
    req = HostelRequest.query.get_or_404(req_id)
    req.status = 'Pending Parent Verification'
    db.session.commit()

    notif = Notification(
        to_role=f"student-{req.student_id}",
        message="Request approved by Warden. Complete Parent Face Verification."
    )
    db.session.add(notif)
    db.session.commit()

    session['pending_req_id'] = req.id

    # FIXED: student lookup via user_id
    student = Student.query.filter_by(user_id=req.student_id).first()

    parent_face = Face.query.filter_by(name=student.parent_name).first()

    if parent_face:
        return redirect(url_for('hostel.verify_page', name=student.parent_name))
    else:
        return redirect(url_for('hostel.upload_page', name=student.parent_name))

# ---------------------------------------------------
# REJECT REQUEST
# ---------------------------------------------------
@hostel_bp.route('/reject/<int:req_id>', methods=['POST'])
@login_required
def warden_reject(req_id):
    reason = request.form.get('reason', 'Rejected by Warden')
    req = HostelRequest.query.get_or_404(req_id)

    req.status = 'Rejected by Warden'

    log = HodReason(
        student_id=req.student_id,
        hod_name=current_user.full_name,
        hod_role='WARDEN',
        reason=reason,
        time=datetime.utcnow()
    )

    db.session.add(log)
    db.session.commit()

    return redirect(url_for('hostel.warden_dashboard'))

# ---------------------------------------------------
# FACE UPLOAD PAGE
# ---------------------------------------------------
@hostel_bp.route('/upload')
@login_required
def upload_page():
    name = request.args.get('name', '')
    return render_template('hostel/upload.html', name=name)

# ---------------------------------------------------
# SAVE FACE
# ---------------------------------------------------
@hostel_bp.route('/upload-face', methods=['POST'])
@login_required
def upload_face():
    name = request.form.get('name')
    file = request.files.get('image')

    if not file:
        flash("No image uploaded", "danger")
        return redirect(url_for('hostel.upload_page', name=name))

    img_data = file.read()
    new_face = Face(name=name, image=img_data)

    db.session.add(new_face)
    db.session.commit()

    return redirect(url_for('hostel.verify_page', name=name))

# ---------------------------------------------------
# VERIFY PAGE
# ---------------------------------------------------
@hostel_bp.route('/verify')
@login_required
def verify_page():
    name = request.args.get('name', '')
    return render_template('hostel/verify.html', name=name)

# ---------------------------------------------------
# FACE VERIFY API
# ---------------------------------------------------
@hostel_bp.route('/verify-api', methods=['POST'])
@login_required
def verify_api():
    try:
        name = request.form.get('name')
        file = request.files.get('image')

        stored_face = Face.query.filter_by(name=name).first()
        if not stored_face:
            return jsonify(success=False, error="Stored face not found")

        # Live image
        live_img = Image.open(file.stream).convert('RGB')
        live_np = np.array(live_img)
        live_enc = face_recognition.face_encodings(live_np)

        if not live_enc:
            return jsonify(success=False, error="No face detected")

        # Stored image
        stored_img = Image.open(io.BytesIO(stored_face.image)).convert('RGB')
        stored_np = np.array(stored_img)
        stored_enc = face_recognition.face_encodings(stored_np)

        if not stored_enc:
            return jsonify(success=False, error="Invalid stored image")

        match = face_recognition.compare_faces(
            [stored_enc[0]], live_enc[0]
        )[0]

        if match:
            req_id = session.get('pending_req_id')
            if req_id:
                req = HostelRequest.query.get(req_id)
                req.status = 'Approved'
                db.session.commit()

            return jsonify(success=True, message="Face Verified. Request Approved.")
        else:
            return jsonify(success=False, message="Face mismatch")

    except Exception as e:
        return jsonify(success=False, error=str(e))

# ---------------------------------------------------
# HISTORY
# ---------------------------------------------------
@hostel_bp.route('/history')
@login_required
def history():
    if current_user.role == 'student':
        reqs = HostelRequest.query.filter_by(
            student_id=current_user.id
        ).all()

        decisions = HodReason.query.filter_by(
            student_id=current_user.id
        ).all()

        view_for = "My History"
    else:
        reqs = HostelRequest.query.all()
        decisions = HodReason.query.all()
        view_for = "All History"

    return render_template(
        'hostel/history.html',
        requests=reqs,
        decisions=decisions,
        view_for=view_for
    )
