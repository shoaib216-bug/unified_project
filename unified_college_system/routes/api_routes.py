# routes/api_routes.py
import os
import csv
from typing import Optional, List
from flask import Blueprint, request, jsonify, current_app, send_file, render_template
from flask_login import login_required, current_user
from models import db
from models.unified_models import UploadedFile
from sqlalchemy import text, or_

# Optional Excel support
try:
    import openpyxl
    HAVE_OPENPYXL = True
except ImportError:
    HAVE_OPENPYXL = False

files_bp = Blueprint("files_api", __name__, url_prefix="/api/files")

def get_uploads_dir() -> str:
    """Return absolute path to uploads directory from config."""
    cfg = current_app.config.get("UPLOAD_FOLDER")
    if cfg:
        return os.path.abspath(cfg)
    return os.path.join(current_app.root_path, 'static', 'uploads')

def _normalize_name(name: str) -> str:
    return name.replace(" ", "_").lower()

def find_file_on_disk(uploaded: UploadedFile) -> Optional[str]:
    """Find the actual file on disk."""
    uploads_dir = get_uploads_dir()
    if not os.path.isdir(uploads_dir):
        return None

    # Search candidates: ID_filename, filename, etc.
    candidates = []
    if uploaded.file_name: candidates.append(uploaded.file_name)
    if uploaded.file_name: candidates.append(f"{uploaded.id}_{uploaded.file_name}")
    
    for cand in candidates:
        p = os.path.join(uploads_dir, cand)
        if os.path.exists(p):
            return p
            
    # Fallback scan
    try:
        for fname in os.listdir(uploads_dir):
            if fname.startswith(str(uploaded.id)) or fname == uploaded.file_name:
                return os.path.join(uploads_dir, fname)
    except Exception:
        pass
    return None

@files_bp.route("", methods=["GET"])
@login_required
def list_files():
    """List uploaded files for the current college."""
    try:
        q = (request.args.get("q") or "").strip()
        et = (request.args.get("exam_type") or "").strip()
        cid = current_user.college_id

        # FILTER BY COLLEGE ID
        query = UploadedFile.query.filter_by(college_id=cid)
        
        if et:
            query = query.filter_by(exam_type=et)
        if q:
            like = f"%{q}%"
            query = query.filter(
                or_(
                    UploadedFile.file_name.ilike(like),
                    UploadedFile.original_file_name.ilike(like)
                )
            )

        items = []
        for f in query.order_by(UploadedFile.uploaded_on.desc()).all():
            items.append({
                "id": f.id,
                "file_name": f.file_name,
                "original_file_name": f.original_file_name,
                "exam_type": f.exam_type,
                "uploaded_on": f.uploaded_on.strftime('%Y-%m-%d %H:%M') if f.uploaded_on else None,
                "uploaded_by": f.uploader.full_name if f.uploader else "Unknown"
            })
        return jsonify({"total": len(items), "items": items})
    except Exception as e:
        current_app.logger.exception("list_files error")
        return jsonify({"error": "internal error", "detail": str(e)}), 500

@files_bp.route("/<int:file_id>/download", methods=["GET"])
@login_required
def download_file(file_id):
    # Ensure file belongs to current college
    f = UploadedFile.query.filter_by(id=file_id, college_id=current_user.college_id).first()
    if not f:
        return jsonify({"error": "not found"}), 404

    path = find_file_on_disk(f)
    if not path:
        return jsonify({"error": "file missing on disk"}), 404

    try:
        download_name = f.original_file_name or f.file_name
        return send_file(path, as_attachment=True, download_name=download_name)
    except Exception as e:
        return jsonify({"error": "download failed", "detail": str(e)}), 500

@files_bp.route("/<int:file_id>", methods=["DELETE"])
@login_required
def delete_file(file_id):
    # Ensure file belongs to current college
    f = UploadedFile.query.filter_by(id=file_id, college_id=current_user.college_id).first()
    if not f:
        return jsonify({"error": "not found"}), 404

    remove_file = str(request.args.get("remove_file", "false")).lower() in ("1", "true", "yes")

    try:
        # 1. Physical delete
        if remove_file:
            path = find_file_on_disk(f)
            if path and os.path.exists(path):
                os.remove(path)

        # 2. DB delete
        db.session.delete(f)
        db.session.commit()
        return jsonify({"success": True, "deleted_id": file_id})
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "delete failed", "detail": str(e)}), 500