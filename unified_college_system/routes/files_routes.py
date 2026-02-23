# routes/files_routes.py
import os
from flask import Blueprint, request, jsonify, current_app, send_file, render_template
from flask_login import login_required, current_user
from models import db
from models.unified_models import UploadedFile
from sqlalchemy import or_

# Blueprint name is "files_api" to match our app registration
files_bp = Blueprint("files_api", __name__, url_prefix="/api/files")

def get_uploads_dir():
    """Returns absolute path to the uploads folder."""
    return current_app.config['UPLOAD_FOLDER']

# 1. LIST ALL FILES (Filtered by College)
@files_bp.route("", methods=["GET"])
@login_required
def list_files():
    q = (request.args.get("q") or "").strip()
    exam_type = (request.args.get("exam_type") or "").strip()
    cid = current_user.college_id

    # IMPORTANT: Only show files belonging to this college
    query = UploadedFile.query.filter_by(college_id=cid)

    if q:
        like = f"%{q}%"
        query = query.filter(UploadedFile.original_file_name.ilike(like))

    if exam_type:
        query = query.filter_by(exam_type=exam_type)

    files = query.order_by(UploadedFile.id.desc()).all()
    items = []
    for f in files:
        items.append({
            "id": f.id,
            "file_name": f.file_name,
            "original_file_name": f.original_file_name,
            "exam_type": f.exam_type,
            "uploaded_on": f.uploaded_on.isoformat() if f.uploaded_on else None,
            "uploaded_by": f.uploader.full_name if f.uploader else "Unknown"
        })

    return jsonify({"total": len(items), "items": items})

# 2. DOWNLOAD FILE
@files_bp.route("/<int:file_id>/download", methods=["GET"])
@login_required
def download_file(file_id):
    # Security: check college_id
    f = UploadedFile.query.filter_by(id=file_id, college_id=current_user.college_id).first_or_404()
    
    file_path = os.path.join(get_uploads_dir(), f.file_name)
    if not os.path.exists(file_path):
        return jsonify({"error": "File missing on disk"}), 404

    return send_file(file_path, as_attachment=True, download_name=f.original_file_name)

# 3. HTML FILE VIEW (PREVIEW)
@files_bp.route('/<int:file_id>/view')
@login_required
def file_view(file_id):
    """
    Renders the HTML preview page. 
    The browser will then call /api/files/<id>/preview (if implemented)
    """
    # Security: ensure student belongs to this college
    f = UploadedFile.query.filter_by(id=file_id, college_id=current_user.college_id).first_or_404()
    
    return render_template('academic/file_preview.html', file_id=file_id)