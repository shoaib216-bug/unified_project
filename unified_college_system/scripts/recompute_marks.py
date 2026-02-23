# scripts/recompute_marks.py
import sys
import os

# Add the project root to the python path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import create_app
from models import db, Mark
from utils import grades as grades_utils  # Logic for scores and flags
from datetime import datetime

app = create_app()

def recompute_all_marks():
    """
    Globally recalculates Score, Risk, and Fail flags for every Mark entry.
    """
    with app.app_context():
        BATCH_SIZE = 500
        query = Mark.query.order_by(Mark.id)
        total_rows = query.count()
        
        print(f"--- Starting Global Marks Recalculation ---")
        print(f"Found {total_rows} records to process.")
        
        updated_count = 0
        
        # Use yield_per to process large data without crashing memory
        for i, mark in enumerate(query.yield_per(BATCH_SIZE), 1):
            # 1. Gather components
            comps = {
                "mid1": mark.mid1,
                "mid2": mark.mid2,
                "internal": mark.internal,
                "end_sem": mark.end_sem,
            }
            
            # 2. Identify absences (0.0 in DB indicates explicit absence)
            absent_flags = {
                "mid1": (mark.mid1 == 0.0),
                "mid2": (mark.mid2 == 0.0),
                "internal": (mark.internal == 0.0),
                "end_sem": (mark.end_sem == 0.0),
            }

            # 3. Compute Normalized Subject Score (0-100)
            try:
                score = grades_utils.compute_subject_score(comps, absent_flags)
                mark.total = score
                mark.subject_score = score # Legacy column sync
            except Exception as e:
                print(f"Error calculating score for Mark ID {mark.id}: {e}")
                continue

            # 4. Compute Failure Flags (Mid Fail / Backlog)
            try:
                flags = grades_utils.compute_flags(comps, absent_flags)
                mark.mid_fail = bool(flags.get("mid_fail", False))
                mark.backlog = bool(flags.get("backlog", False))
            except Exception as e:
                print(f"Error calculating flags for Mark ID {mark.id}: {e}")

            # 5. Map Academic Risk
            mark.risk = grades_utils.map_risk(mark.total)
            
            # 6. Update Timestamp
            mark.updated_on = datetime.utcnow()
            
            updated_count += 1

            # Commit in batches of 500 for performance and safety
            if i % BATCH_SIZE == 0:
                db.session.commit()
                print(f"Progress: Processed {i}/{total_rows} rows...")

        # Final commit for remaining rows
        try:
            db.session.commit()
            print(f"--- Success! Recalculated {updated_count} records ---")
        except Exception as e:
            db.session.rollback()
            print(f"--- Failed to save changes to database: {e} ---")

if __name__ == '__main__':
    recompute_all_marks()