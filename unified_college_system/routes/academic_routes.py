# routes/academic_routes.py
import os
import io
from datetime import datetime
from flask import Blueprint, render_template, jsonify, request, redirect, url_for
from flask_login import login_required, current_user
from models import db, Student, Mark
from utils.excel_parser import parse_uploaded_workbook
from utils.grades import compute_subject_score, compute_flags, map_risk
from utils.grades import compute_subject_score, compute_flags, map_risk, parse_breakdown_cell
from flask import render_template
from flask_login import login_required

academic_bp = Blueprint("academic", __name__)

def _to_f(v):
    """Converts Excel strings/None to safe floats."""
    if not v or str(v).lower() in ['nan', 'ab', 'abs']: return 0.0
    try:
        return float(str(v).replace(' ', ''))
    except:
        return 0.0

@academic_bp.route('/dashboard')
@login_required
def dashboard():
    if current_user.role == 'staff': return redirect(url_for('staff.dashboard'))
    return redirect(url_for('admin.dashboard'))

@academic_bp.route('/upload', methods=['GET'])
@login_required
def upload():
    return redirect(url_for('staff.dashboard'))

@academic_bp.route("/student-results")
@login_required
def student_results_page():
    return render_template("academic/student_results.html")

@academic_bp.route("/uploaded-files")
@login_required
def uploaded_files_page():
    return render_template("academic/uploaded_files.html")

# routes/academic_routes.py (only modified preview endpoint shown)


@academic_bp.route('/api/uploads/preview', methods=['POST'])
@login_required
def api_uploads_preview():
    f = request.files.get('file')
    if not f: return jsonify({"error": "No file uploaded"}), 400

    try:
        data = parse_uploaded_workbook(io.BytesIO(f.read()), filename_hint=f.filename)
        import json, pprint
        print("PARSED DATA:", json.dumps(data, indent=2)[:4000])  # print first 4k chars
      
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    preview_rows = []
    cid = current_user.college_id

    for r in data['rows']:
        student = Student.query.filter_by(roll_no=r['pin'], college_id=cid).first()

        subjects_preview = []
        for s in r['subjects']:
            raw_str = s['raw_mark'] or ''
            # Use a robust parser to extract components
            comps = parse_breakdown_cell(raw_str) or {'mid1': 0.0, 'mid2': 0.0, 'internal': 0.0, 'end_sem': 0.0}

            # Ensure numeric fields exist
            mid1 = float(comps.get('mid1') or 0.0)
            mid2 = float(comps.get('mid2') or 0.0)
            internal = float(comps.get('internal') or 0.0)
            end_sem = float(comps.get('end_sem') or 0.0)

            score = compute_subject_score({
                'mid1': mid1, 'mid2': mid2, 'internal': internal, 'end_sem': end_sem
            })
            flags = compute_flags({'mid1': mid1, 'mid2': mid2, 'internal': internal, 'end_sem': end_sem})

            subjects_preview.append({
                "sub_code": s['sub_code'],
                "column_name": s['column_name'],
                "display": raw_str if raw_str else f"{mid1}/{mid2}/{internal}/{end_sem}",
                "score": score,
                "mid_fail": "true" if flags['mid_fail'] else "false",
                "backlog": "true" if flags['backlog'] else "false",
                "m1": mid1, "m2": mid2, "int": internal, "end": end_sem
            })

        preview_rows.append({
            "pin": r['pin'],
            "name": r['name'],
            "attendance": r.get('attendance', ''),
            "subjects": subjects_preview,
            "meta": r['meta'],
            "row_errors": [] if student else [f"PIN {r['pin']} not registered"]
        })

    return jsonify({
        "preview_rows": preview_rows,
        "subject_cols": data['subject_cols'],
        "meta_cols": data['meta_cols']
    })

@academic_bp.route('/api/uploads/commit', methods=['POST'])
@login_required
def api_uploads_commit():
    data = request.get_json()
    cid = current_user.college_id
    rows = data.get('preview_rows', [])
    semester = data.get('semester', 1)

    committed_count = 0
    for r in rows:
        student = Student.query.filter_by(roll_no=r['pin'], college_id=cid).first()
        if not student: continue

        for s in r['subjects']:
            mark = Mark.query.filter_by(student_id=student.student_id, sub_code=s['sub_code']).first()
            if not mark:
                mark = Mark(student_id=student.student_id, sub_code=s['sub_code'])
                db.session.add(mark)

            mark.mid1 = int(s['m1'])
            mark.mid2 = int(s['m2'])
            mark.internal = int(s['int'])
            mark.end_sem = int(s['end'])
            mark.total = int(s['m1'] + s['m2'] + s['int'] + s['end'])
            mark.subject_score = float(s['score'])
            mark.semester = semester
            mark.year = student.exam_year
            mark.mid_fail = True if s['mid_fail'] == "true" else False
            mark.backlog = True if s['backlog'] == "true" else False
            mark.risk = map_risk(mark.subject_score)
            mark.updated_on = datetime.utcnow()
            committed_count += 1

    db.session.commit()
    return jsonify({"success": True, "committed": committed_count})

from flask import send_from_directory, current_app

    


# Serve React SPA for ALL subpaths
@academic_bp.route("/app/results", defaults={"path": ""})
@academic_bp.route("/app/results/<path:path>")
@login_required
def results_spa(path):
    return send_from_directory(
        current_app.static_folder + "/spa",
        "index.html"
    )