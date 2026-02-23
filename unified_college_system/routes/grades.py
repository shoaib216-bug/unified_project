# utils/grades.py
"""
Academic Logic Engine: Handles GPA, Subject Scores, and Risk Mapping.
"""

from typing import Optional, Dict, List

# Standard Max Marks and Weights for calculation
_MAX_MARKS = {"mid1": 20.0, "mid2": 20.0, "internal": 20.0, "end_sem": 40.0}
_BASE_WEIGHTS = {"mid1": 0.2, "mid2": 0.2, "internal": 0.2, "end_sem": 0.4}

def compute_subject_score(components: Dict[str, Optional[float]], 
                          absent_flags: Optional[Dict[str, bool]] = None) -> float:
    """
    Computes a weighted score (0-100).
    If a component is missing (None), it rescales the remaining weights proportionally.
    If a component is marked as Absent (True), it treats it as 0.0 without rescaling.
    """
    if absent_flags is None:
        absent_flags = {}

    total_weighted_pct = 0.0
    total_used_weight = 0.0

    for comp, base_w in _BASE_WEIGHTS.items():
        val = components.get(comp)
        is_absent = absent_flags.get(comp, False)

        if val is None:
            if is_absent:
                # Student was absent: give 0% but keep the weight assigned
                total_weighted_pct += 0.0
                total_used_weight += base_w
            else:
                # Exam not held/data missing: exclude from calculation (rescale)
                continue
        else:
            # Normal calculation
            max_val = _MAX_MARKS.get(comp, 1.0)
            percentage = (float(val) / max_val) * 100.0
            total_weighted_pct += percentage * base_w
            total_used_weight += base_w

    if total_used_weight == 0:
        return 0.0

    # Rescale to 100% scale
    return round(total_weighted_pct / total_used_weight, 2)

def compute_flags(components: Dict[str, Optional[float]],
                  absent_flags: Optional[Dict[str, bool]] = None) -> Dict[str, bool]:
    """
    Determines if the student failed a mid-term or has a backlog based on end-sem marks.
    Rules: Mid < 7.0 (Fail), End-Sem < 14.0 (Backlog).
    """
    if absent_flags is None:
        absent_flags = {}

    def get_val(key):
        v = components.get(key)
        if v is None and absent_flags.get(key, False):
            return 0.0
        return v

    # Mid Exam Failure Check
    mid_fail = False
    m1 = get_val("mid1")
    m2 = get_val("mid2")
    if (m1 is not None and m1 < 7.0) or (m2 is not None and m2 < 7.0):
        mid_fail = True

    # End Sem Backlog Check
    backlog = False
    end_v = get_val("end_sem")
    if (end_v is not None and end_v < 14.0) or absent_flags.get("end_sem", False):
        backlog = True

    return {"mid_fail": mid_fail, "backlog": backlog}

def compute_eligibility(attendance: Optional[float]) -> Optional[str]:
    """Determines exam eligibility based on attendance percentage."""
    if attendance is None:
        return None
    
    val = float(attendance)
    if val >= 75.0:
        return "Eligible"
    if 65.0 <= val < 75.0:
        return "Condonation"
    return "Ineligible"

def map_risk(overall_score: Optional[float]) -> str:
    """
    Categorizes student risk based on their overall percentage.
    < 40: High Risk
    < 60: Medium Risk
    >= 60: Low Risk
    """
    if overall_score is None:
        return "unknown"
        
    score = float(overall_score)
    if score < 40.0:
        return "high"
    if score < 60.0:
        return "medium"
    return "low"

def compute_overall_score(subject_scores: List[float]) -> float:
    """Calculates the average across all subjects."""
    if not subject_scores:
        return 0.0
    return round(sum(subject_scores) / len(subject_scores), 2)