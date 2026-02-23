# scripts/build_stats.py
import sys
import os

# Add the project root to the python path so it can find 'app' and 'models'
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import create_app
from models import db, Student, Mark, StudentSemesterStat
from utils.grades import compute_subject_score, compute_overall_score, map_risk
from datetime import datetime

app = create_app()

def rebuild_all_stats():
    with app.app_context():
        print("--- Starting Global Statistics Rebuild ---")
        
        # 1. Fetch all students across all colleges
        students = Student.query.all()
        print(f"Processing {len(students)} students...")
        
        updated_count = 0
        
        for st in students:
            # 2. Find all unique semesters this student has marks in
            marks_query = Mark.query.filter_by(student_id=st.student_id, college_id=st.college_id).all()
            sems = sorted({m.semester for m in marks_query})
            
            for sem in sems:
                # 3. Get all marks for this specific semester
                semester_marks = Mark.query.filter_by(
                    student_id=st.student_id, 
                    semester=sem, 
                    college_id=st.college_id
                ).all()
                
                scores = []
                for m in semester_marks:
                    # Prepare components for the grade engine
                    comps = {
                        "mid1": m.mid1,
                        "mid2": m.mid2,
                        "internal": m.internal,
                        "end_sem": m.end_sem,
                    }
                    
                    # Logic to detect absence (0.0 in DB usually means absent in Project 1)
                    absent_map = {
                        "mid1": (m.mid1 == 0.0),
                        "mid2": (m.mid2 == 0.0),
                        "internal": (m.internal == 0.0),
                        "end_sem": (m.end_sem == 0.0),
                    }
                    
                    try:
                        # Calculate the normalized subject score (0-100)
                        ss = compute_subject_score(comps, absent_map)
                        if ss is not None:
                            scores.append(float(ss))
                    except Exception as e:
                        print(f"Error calculating score for Student {st.roll_no}, Sub {m.sub_code}: {e}")

                # 4. Calculate Overall Semester Score
                overall = compute_overall_score(scores) if scores else 0.0
                risk_level = map_risk(overall)

                # 5. Upsert into StudentSemesterStat (College Isolated)
                stat = StudentSemesterStat.query.filter_by(
                    student_id=st.student_id, 
                    semester=sem, 
                    college_id=st.college_id
                ).first()
                
                if stat:
                    stat.overall_score = overall
                    stat.risk = risk_level
                    stat.computed_on = datetime.utcnow()
                else:
                    stat = StudentSemesterStat(
                        student_id=st.student_id,
                        semester=sem,
                        college_id=st.college_id,
                        overall_score=overall,
                        risk=risk_level,
                        computed_on=datetime.utcnow()
                    )
                    db.session.add(stat)
                
                updated_count += 1

        # 6. Commit all changes to MySQL
        try:
            db.session.commit()
            print(f"--- Success! Created/Updated {updated_count} semester stat records ---")
        except Exception as e:
            db.session.rollback()
            print(f"--- Failed to commit to database: {e} ---")

if __name__ == '__main__':
    rebuild_all_stats()