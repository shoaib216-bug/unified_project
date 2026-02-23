# routes/results_routes.py
import re
import csv
from io import StringIO
from datetime import datetime
from flask import Blueprint, request, jsonify, Response, current_app
from flask_login import login_required, current_user
from models import db, User, Student, Mark, Subject, UploadedFile, StudentSemesterStat, Institution
from utils.grades import compute_subject_score, compute_overall_score, map_risk, generate_feedback
from sqlalchemy import or_, func, distinct, case

results_bp = Blueprint("results_bp", __name__, url_prefix="/api/results")

# =========================================================
# === HELPERS & SYNC LOGIC ===
# =========================================================

def sync_batch_stats(student_ids, semester, cid):
    """
    REAL-TIME SYNC: Calculates overall SGPA and Risk for the trend graphs.
    This ensures that when data is uploaded, the graphs reflect it immediately.
    """
    for sid in student_ids:
        marks = Mark.query.filter_by(student_id=sid, semester=semester).all()
        if not marks: continue
        
        scores = [float(m.total) for m in marks if m.total is not None]
        if scores:
            avg = sum(scores) / len(scores)
            stat = StudentSemesterStat.query.filter_by(
                student_id=sid, semester=semester, college_id=cid
            ).first()
            if not stat:
                stat = StudentSemesterStat(student_id=sid, semester=semester, college_id=cid)
                db.session.add(stat)
            
            stat.overall_score = round(avg, 2)
            stat.risk = map_risk(avg)
    db.session.commit()

def compute_grade_and_result(score):
    """Simple grade/result mapping used in single-student breakdown."""
    if score is None:
        return "N/A", "❌ Fail"
    if score >= 90: grade = "A+"
    elif score >= 80: grade = "A"
    elif score >= 70: grade = "B"
    elif score >= 60: grade = "C"
    elif score >= 50: grade = "D"
    else: grade = "F"
    result = "✅ Pass" if score >= 40 else "❌ Fail"
    return grade, result

# =========================================================
# === 1. INSTITUTION & USER CONTEXT ===
# =========================================================

@results_bp.route("/institution")
@login_required
def get_institution():
    cid = current_user.college_id
    inst = Institution.query.filter_by(college_id=cid).first()
    return jsonify({"name": inst.name if inst else "Unified College System"})

@results_bp.route("/me")
@login_required
def get_current_user():
    return jsonify({
        "username": current_user.username,
        "name": current_user.full_name,
        "role": current_user.role,
        "college_id": current_user.college_id
    })

@results_bp.route("/filters")
@login_required
def get_dynamic_filters():
    """Fetches branches and years that actually exist in the database for dropdowns."""
    cid = current_user.college_id
    branches = db.session.query(distinct(Student.branch)).filter_by(college_id=cid).all()
    years = db.session.query(distinct(Student.exam_year)).filter_by(college_id=cid).all()
    return jsonify({
        "branches": [b[0] for b in branches if b[0]],
        "years": sorted([y[0] for y in years if y[0]], reverse=True)
    })

# =========================================================
# === 2. ADVANCED SEARCH & BATCH LISTING ===
# =========================================================

@results_bp.route("/search")
@login_required
def search_student():
    cid = current_user.college_id
    pin = (request.args.get("pin") or "").strip()
    q = (request.args.get("q") or "").strip()
    branch = (request.args.get("branch") or "").strip()
    semester_arg = request.args.get("semester")
    
    sort_by = request.args.get("sort", "pin")
    order = request.args.get("order", "asc")

    # CASE A: SINGLE STUDENT BREAKDOWN
    if pin:
        student = Student.query.filter_by(roll_no=pin, college_id=cid).first()
        if not student: return jsonify({"error": "Student not found"}), 404

        marks = Mark.query.filter_by(student_id=student.student_id).all()
        sem_map = {}
        for m in marks:
            sem_key = m.semester or 0
            if sem_key not in sem_map:
                sem_map[sem_key] = {"semester": sem_key, "subjects": [], "overall_score": 0}

            sub = Subject.query.filter_by(sub_code=m.sub_code, college_id=cid).first()
            grade, res_str = compute_grade_and_result(m.total)
            sem_map[sem_key]["subjects"].append({
                "sub_code": m.sub_code,
                "sub_name": sub.sub_name if sub else m.sub_code,
                "mid1": m.mid1, "mid2": m.mid2, "internal": m.internal, "end_sem": m.end_sem,
                "subject_score": m.total, "grade": grade, "result": res_str, "risk": m.risk
            })

        final_sems = []
        for s_num, data in sem_map.items():
            scores = [s["subject_score"] for s in data["subjects"] if s["subject_score"] is not None]
            avg = round(sum(scores)/len(scores), 2) if scores else 0
            data["overall_score"] = avg
            data["feedback"] = generate_feedback(student.user_account.full_name, avg, [], None)
            final_sems.append(data)

        return jsonify({
            "student": {"pin": student.roll_no, "name": student.user_account.full_name, "branch": student.branch},
            "semesters": sorted(final_sems, key=lambda x: x['semester'])
        })

    # CASE B: BATCH LISTING
    query = Student.query.filter_by(college_id=cid)
    if branch: query = query.filter_by(branch=branch)
    if q: query = query.join(User).filter(or_(Student.roll_no.ilike(f"%{q}%"), User.full_name.ilike(f"%{q}%")))

    students = query.all()
    items = []
    for s in students:
        target_sem = int(semester_arg) if semester_arg and semester_arg.isdigit() else s.semester
        marks = Mark.query.filter_by(student_id=s.student_id, semester=target_sem).all()
        
        scores = [float(m.total) for m in marks if m.total is not None]
        overall = round(sum(scores)/len(scores), 2) if scores else 0
        
        items.append({
            "pin": s.roll_no, "name": s.user_account.full_name, "branch": s.branch,
            "semester": target_sem, "overall_score": overall, "risk": map_risk(overall)
        })

    # Sorting logic
    reverse_sort = (order == "desc")
    if sort_by == "name": items.sort(key=lambda x: x["name"], reverse=reverse_sort)
    elif sort_by == "risk":
        rank = {"high": 3, "medium": 2, "low": 1, "unknown": 0}
        items.sort(key=lambda x: rank.get(x["risk"], 0), reverse=reverse_sort)
    else: items.sort(key=lambda x: x["pin"], reverse=reverse_sort)

    return jsonify({"total": len(items), "items": items})

# =========================================================
# === 3. GRAPH & ANALYTICS API (Real-Time) ===
# =========================================================

@results_bp.route("/graphs/subject_averages")
@login_required
def subject_averages_graph():
    cid = current_user.college_id
    branch = request.args.get("branch")
    year = request.args.get("year")
    semester = request.args.get("semester")

    # Real-time calculation from Marks table joined with Students
    query = db.session.query(
        Mark.sub_code,
        func.avg(Mark.total).label('avg_score'),
        func.count(Mark.student_id).label('student_count'),
        func.sum(case((Mark.total >= 40, 1), else_=0)).label('pass_count')
    ).join(Student, Mark.student_id == Student.student_id)\
     .filter(Student.college_id == cid, Student.branch == branch, 
             Student.exam_year == year, Mark.semester == semester)\
     .group_by(Mark.sub_code).all()

    cards = []
    for row in query:
        subj = Subject.query.filter_by(sub_code=row.sub_code, college_id=cid).first()
        cards.append({
            "sub_code": row.sub_code,
            "sub_name": subj.sub_name if subj else row.sub_code,
            "average": round(float(row.avg_score), 2),
            "pass_rate": round((row.pass_count / row.student_count) * 100, 2),
            "count": row.student_count
        })
    return jsonify({"cards": cards})

@results_bp.route("/graphs/risk_distribution")
@login_required
def risk_distribution_graph():
    cid = current_user.college_id
    branch = request.args.get("branch")
    year = request.args.get("year")
    semester = request.args.get("semester")

    # Uses the sync-updated student_semester_stats table
    stats = db.session.query(StudentSemesterStat.risk, func.count(StudentSemesterStat.id))\
        .join(Student, StudentSemesterStat.student_id == Student.student_id)\
        .filter(StudentSemesterStat.college_id == cid, Student.branch == branch, 
                Student.exam_year == year, StudentSemesterStat.semester == semester)\
        .group_by(StudentSemesterStat.risk).all()

    counts = {"low": 0, "medium": 0, "high": 0, "unknown": 0}
    total = 0
    for r_type, count in stats:
        r_low = str(r_type).lower()
        if r_low in counts:
            counts[r_low] = count
            total += count

    return jsonify({"counts": counts, "total_students": total})

@results_bp.route("/graphs/sgpa_trend")
@login_required
def sgpa_trend_graph():
    cid = current_user.college_id
    pin = request.args.get("pin")
    student = Student.query.filter_by(roll_no=pin, college_id=cid).first()
    if not student: return jsonify({"error": "Not found"}), 404

    stats = StudentSemesterStat.query.filter_by(student_id=student.student_id, college_id=cid)\
        .order_by(StudentSemesterStat.semester).all()
    return jsonify({"trend": [{"semester": s.semester, "overall_score": s.overall_score} for s in stats]})

# =========================================================
# === 4. EXPORT & OVERVIEW ===
# =========================================================

@results_bp.route("/overview")
@login_required
def batch_overview():
    cid = current_user.college_id
    branch = request.args.get("branch")
    semester = request.args.get("semester")

    avg_score = db.session.query(func.avg(StudentSemesterStat.overall_score))\
        .join(Student, StudentSemesterStat.student_id == Student.student_id)\
        .filter(StudentSemesterStat.college_id == cid, Student.branch == branch, 
                StudentSemesterStat.semester == semester).scalar() or 0

    return jsonify({
        "class_average": round(float(avg_score), 2),
        "total_students": Student.query.filter_by(college_id=cid, branch=branch).count()
    })

@results_bp.route("/export")
@login_required
def export_csv():
    cid = current_user.college_id
    branch = request.args.get("branch")
    students = Student.query.filter_by(college_id=cid, branch=branch).all()
    
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["Roll No", "Name", "Branch", "Semester", "Parent Contact"])
    for s in students:
        writer.writerow([s.roll_no, s.user_account.full_name, s.branch, s.semester, s.parent_contact])

    return Response(output.getvalue(), mimetype="text/csv", 
                    headers={"Content-disposition": f"attachment; filename=export_{branch}.csv"})