# routes/upload_routes.py
import os
from flask import Blueprint, request, jsonify, current_app
from werkzeug.utils import secure_filename
from flask_login import login_required, current_user
from models import db
from models.unified_models import UploadedFile

upload_bp = Blueprint("upload_api", __name__, url_prefix="/api/upload")

@upload_bp.route("", methods=["POST"])
@login_required
def upload_file():
    """Handle file upload and store it on disk + DB (College Isolated)"""
    try:
        if "file" not in request.files:
            return jsonify({"error": "No file part"}), 400

        file = request.files["file"]
        if file.filename == "":
            return jsonify({"error": "No selected file"}), 400

        # Unified Upload Directory
        uploads_dir = current_app.config['UPLOAD_FOLDER']
        os.makedirs(uploads_dir, exist_ok=True)

        filename = secure_filename(file.filename)
        cid = current_user.college_id

        # 1. Create DB record first
        new_upload = UploadedFile(
            file_name=filename, # Temp name
            original_file_name=filename,
            exam_type=request.form.get("exam_type"),
            uploaded_by=current_user.id,
            college_id=cid # <--- Critical for Multi-College
        )
        db.session.add(new_upload)
        db.session.flush() # Get ID

        # 2. Save file with unique prefix (CollegeID + FileID)
        saved_name = f"col{cid}_{new_upload.id}_{filename}"
        save_path = os.path.join(uploads_dir, saved_name)
        file.save(save_path)

        # 3. Update DB with real filename
        new_upload.file_name = saved_name
        db.session.commit()

        return jsonify({
            "success": True,
            "id": new_upload.id,
            "file_name": saved_name,
            "saved_path": save_path
        })

    except Exception as e:
        current_app.logger.exception("upload_file failed")
        return jsonify({"error": "upload failed", "detail": str(e)}), 500