# utils/grades.py
import re
from typing import Optional, Dict, List, Any

# Standard Weights for calculation (Multi-college compatible)
# 10% Attendance, 30% Mids, 20% Internal, 40% End-Sem
DEFAULT_WEIGHTS = {
    'attendance': 0.10,
    'mid1': 0.15,
    'mid2': 0.15,
    'internal': 0.20,
    'end_sem': 0.40
}

_MAX_MARKS = {
    'attendance': 100.0, 
    'mid1': 20.0, 
    'mid2': 20.0, 
    'internal': 20.0, 
    'end_sem': 40.0
}

# =========================================================
# === 1. SCORE COMPUTATION (Weight-Aware) ===
# =========================================================



def compute_subject_score(components: Dict[str, Optional[float]]) -> float:
    """Calculates the Score as a simple sum of provided components."""
    # We sum Mid1 + Mid2 + Internal + End-Sem
    m1 = components.get('mid1') or 0.0
    m2 = components.get('mid2') or 0.0
    internal = components.get('internal') or 0.0
    end_sem = components.get('end_sem') or 0.0
    
    return round(m1 + m2 + internal + end_sem, 2)

def compute_flags(components: Dict[str, Optional[float]]) -> Dict[str, bool]:
    """Determines pass/fail based on specific component marks."""
    m1 = components.get('mid1') or 0.0
    m2 = components.get('mid2') or 0.0
    end = components.get('end_sem') or 0.0
    total = m1 + m2 + (components.get('internal') or 0.0) + end
    
    # Logic: mid_fail if either mid < 7. Backlog if end < 14 or total < 40
    return {
        "mid_fail": m1 < 7.0 or m2 < 7.0,
        "backlog": total < 40.0 or end < 14.0
    }

def map_risk(score: Optional[float]) -> str:
    if score is None: return "unknown"
    if score < 40.0: return 'high'
    if score < 60.0: return 'medium'
    return 'low'
def compute_eligibility(attendance: Optional[float]) -> Optional[str]:
    """Determines exam eligibility based on attendance percentage."""
    if attendance is None: return None
    try:
        val = float(attendance)
        if val >= 75.0: return "Eligible"
        if 65.0 <= val < 75.0: return "Condonation"
        return "Ineligible"
    except (ValueError, TypeError):
        return None

# =========================================================
# === 2. RISK MAPPING & FEEDBACK ===
# =========================================================



def generate_feedback(student_name: str, overall_score: Optional[float], risk_subjects: List[str], attendance: Optional[float]) -> str:
    """Generates automated counseling feedback for students."""
    parts = []
    if overall_score is None:
        parts.append("No sufficient exam data for evaluation.")
    elif overall_score >= 75:
        parts.append(f"Excellent academic record for {student_name}.")
    elif overall_score >= 50:
        parts.append(f"{student_name} has average performance.")
    else:
        parts.append(f"Critical: {student_name} is at academic risk.")

    if risk_subjects: parts.append(f"Focus areas: {', '.join(risk_subjects)}.")
    if attendance is not None and attendance < 75:
        parts.append("Low attendance; must improve class participation.")
        
    return " ".join(parts) if parts else "Data insufficient for feedback."

# =========================================================
# === 3. BREAKDOWN PARSING (Excel Helper) ===
# =========================================================

_NUM_EXTRACTOR = re.compile(r'([0-9]+(?:\.[0-9]+)?)')

def parse_breakdown_cell(cell_value: Any) -> Optional[Dict[str, Optional[float]]]:
    """Parses complex strings like '15/15/10/40'."""
    if cell_value is None: return None
    s = str(cell_value).strip().replace('(', '').replace(')', '').replace(' ', '')
    
    parts = re.split(r'[+/]', s)
    try:
        nums = [float(p) for p in parts if p.strip()]
        if len(nums) == 4:
            return {'mid1': nums[0], 'mid2': nums[1], 'internal': nums[2], 'end_sem': nums[3]}
    except:
        pass
    
    all_nums = [float(n) for n in _NUM_EXTRACTOR.findall(str(cell_value))]
    if len(all_nums) >= 4:
        return {'mid1': all_nums[0], 'mid2': all_nums[1], 'internal': all_nums[2], 'end_sem': all_nums[3]}
    
    if all_nums:
        return {'total': all_nums[0]}
        
    return None

def compute_overall_score(subject_scores: List[float]) -> float:
    if not subject_scores: return 0.0
    return round(sum(subject_scores) / len(subject_scores), 2)


# Standard Weights
DEFAULT_WEIGHTS = {'attendance': 0.10, 'mid1': 0.15, 'mid2': 0.15, 'internal': 0.20, 'end_sem': 0.40}
_MAX_MARKS = {'attendance': 100.0, 'mid1': 20.0, 'mid2': 20.0, 'internal': 20.0, 'end_sem': 40.0}

def compute_subject_score(components: Dict[str, Optional[float]], weights: Dict[str, float] = None) -> float:
    # Use simple sum to match user's requirement (15+15+18+38.5 = 86.5)
    total = 0.0
    for key in ['mid1', 'mid2', 'internal', 'end_sem']:
        total += components.get(key) or 0.0
    return round(total, 2)

def compute_flags(components: Dict[str, Optional[float]]) -> Dict[str, bool]:
    m1 = components.get('mid1') or 0.0
    m2 = components.get('mid2') or 0.0
    end = components.get('end_sem') or 0.0
    total = m1 + m2 + (components.get('internal') or 0.0) + end
    
    # Logic: Fail if mid < 7 or total < 40
    return {
        "mid_fail": m1 < 7.0 or m2 < 7.0,
        "backlog": total < 40.0 or end < 14.0
    }

def map_risk(score: Optional[float]) -> str:
    if score is None: return "unknown"
    if score < 40.0: return 'high'
    if score < 60.0: return 'medium'
    return 'low'