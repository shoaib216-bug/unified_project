# utils/excel_parser.py
import re
import io
import pandas as pd
from typing import Dict, Any, List

# Regex to extract codes like SC-401 from within brackets
CODE_RE = re.compile(r'\((.*?)\)')
PIN_RE = re.compile(r'\d{2,}-[A-Za-z0-9]+-\d{1,}')

# Keywords that identify non-subject columns
META_KEYWORDS = [
    'attendance', 'rubrics', 'total', 'credits',
    'sgpa', 'cgpa', 'result', 'remarks', 'grade', 'points'
]

# helpers -------------------------------------------------------------------

def _is_code_like(value: str) -> bool:
    if not value: return False
    v = str(value).strip()
    if CODE_RE.search(v): return True
    if re.search(r'[A-Za-z]{1,4}-\d{2,3}', v): return True
    return False

def _combine_headers(top_row, bot_row) -> List[str]:
    """Combine two header rows into 'Name (CODE)' when possible."""
    combined = []
    for a, b in zip(top_row, bot_row):
        a_s = "" if pd.isna(a) else str(a).strip()
        b_s = "" if pd.isna(b) else str(b).strip()
        if b_s and _is_code_like(b_s):
            if a_s:
                combined.append(f"{a_s} ({b_s})")
            else:
                combined.append(b_s)
        else:
            combined.append(a_s or b_s)
    return combined

def _find_header_row(df_raw: pd.DataFrame) -> int:
    """
    Heuristic header finder:
      - looks for a row containing both PIN-ish and NAME-ish tokens,
      - ensures subject-like columns exist either on that row or the next row.
    """
    max_scan = min(25, len(df_raw))
    for i in range(max_scan):
        row_values = ["" if pd.isna(x) else str(x).lower() for x in df_raw.iloc[i].values]
        row_str = " ".join(row_values)

        has_pin = any(k in row_str for k in ['pin', 'roll', 'usn'])
        has_name = 'name' in row_str

        # quick skip
        if not (has_pin and has_name):
            continue

        # check if many columns look like subject codes on this row or the next
        subject_like_current = sum(1 for v in row_values if '-' in v or '(' in v or re.search(r'[a-z]{2,}\d', v))
        subject_like_next = 0
        if i + 1 < len(df_raw):
            next_values = ["" if pd.isna(x) else str(x).lower() for x in df_raw.iloc[i+1].values]
            subject_like_next = sum(1 for v in next_values if '-' in v or '(' in v or re.search(r'[a-z]{2,}\d', v))

        # require at least some subject-like columns
        if max(subject_like_current, subject_like_next) >= 2:
            return i

    return 0

def _looks_like_marks(cell_value: Any) -> bool:
    """Return True if cell contains digits or typical separators for marks."""
    if cell_value is None: return False
    s = str(cell_value).strip()
    if s == "": return False
    # contains digits or slashes or plus or parentheses
    if re.search(r'\d', s): return True
    return False

def _normalize_marks_string(s: Any) -> str:
    """
    Normalize marks text into 'm1/m2/internal/end' where possible.
    Converts '+' and whitespace and commas into '/' and strips parentheses.
    If the string already contains '/', keeps as-is (but trims).
    """
    if s is None: return ""
    raw = str(s).strip()

    # remove surrounding parentheses
    raw = raw.strip()
    if raw.startswith('(') and raw.endswith(')'):
        raw = raw[1:-1].strip()

    # if contains '/', normalize spaces around it
    if '/' in raw:
        parts = [p.strip() for p in re.split(r'[/]', raw) if p.strip()]
        return "/".join(parts)

    # replace + , ; whitespace sequences with '/'
    tmp = re.sub(r'[+\-,;]+', '/', raw)
    tmp = re.sub(r'\s+/\s+|\s+/', '/', tmp)
    tmp = tmp.replace(' ', '/')
    # collapse multiple slashes
    tmp = re.sub(r'/+', '/', tmp).strip('/')
    return tmp

# main parser ---------------------------------------------------------------

def parse_uploaded_workbook(file_stream: io.BytesIO, filename_hint: str = None) -> Dict[str, Any]:
    file_stream.seek(0)
    try:
        # read raw with no header to inspect mixed header rows
        df_raw = pd.read_excel(file_stream, header=None, dtype=str)
    except Exception as e:
        raise ValueError(f"Failed to read Excel file: {str(e)}")

    header_idx = _find_header_row(df_raw)

    # decide one-row or two-row header
    use_two_row = False
    if header_idx + 1 < len(df_raw):
        below = df_raw.iloc[header_idx + 1].astype(str).tolist()
        code_like_count = sum(1 for v in below if _is_code_like(v))
        if code_like_count >= max(2, len(below) // 4):
            use_two_row = True

    if use_two_row:
        top = df_raw.iloc[header_idx].astype(object).tolist()
        bot = df_raw.iloc[header_idx + 1].astype(object).tolist()
        col_names = _combine_headers(top, bot)
        data_df = df_raw.iloc[header_idx + 2:].reset_index(drop=True)
    else:
        top = df_raw.iloc[header_idx].astype(object).tolist()
        col_names = ["" if pd.isna(x) else str(x).strip() for x in top]
        data_df = df_raw.iloc[header_idx + 1:].reset_index(drop=True)

    # assign column names
    data_df.columns = [str(c).strip() for c in col_names]
    cols = data_df.columns.tolist()

    # identify pin and name columns
    pin_col = next((c for c in cols if any(k in str(c).lower() for k in ['pin', 'roll', 'usn'])), cols[0] if cols else None)
    name_col = next((c for c in cols if 'name' in str(c).lower()), None)

    # classify subject vs meta columns
    subject_cols = []
    meta_cols = []
    for c in cols:
        if c is None: continue
        c_low = str(c).lower()
        if any(k in c_low for k in META_KEYWORDS):
            if not any(k in c_low for k in ['pin', 'name', 'roll', 'usn']):
                meta_cols.append(c)
        elif c_low not in ['pin', 'name', 'roll', 'usn', 's.no', 'sl.no'] and str(c).strip() != "":
            subject_cols.append(c)

    normalized_rows = []

    i = 0
    # iterate rows; support pair-of-rows where second row contains marks breakdown
    while i < len(data_df):
        row = data_df.iloc[i]
        pin = str(row.get(pin_col, '')).strip() if pin_col else ''

        if not pin or pin.lower() == 'nan' or not PIN_RE.search(pin):
            # move to next row if current row doesn't contain a valid PIN
            i += 1
            continue

        next_row = data_df.iloc[i + 1] if (i + 1) < len(data_df) else None

        subjects_data = []
        for sc in subject_cols:
            # Get candidate from next_row if it looks like marks
            candidate = ""
            if next_row is not None:
                cand_val = next_row.get(sc, '')
                if _looks_like_marks(cand_val):
                    candidate = str(cand_val).strip()

            # fallback to current row
            if not candidate:
                candidate = str(row.get(sc, '')).strip()

            # normalize to slash-separated format so front-end splitting works
            normalized = _normalize_marks_string(candidate)

            # if normalized empty but original is grade-like (A+, B) keep grade as-is
            raw_mark = normalized if normalized else (candidate or "")

            match = CODE_RE.search(str(sc))
            actual_sub_code = match.group(1) if match else str(sc).strip()

            subjects_data.append({
                'sub_code': actual_sub_code,
                'column_name': sc,
                'raw_mark': raw_mark
            })

        # capture meta columns from the primary row (grades row) — usually contains totals, sgpa etc.
        row_meta = {c: str(row.get(c, '-')).strip() for c in meta_cols}

        normalized_rows.append({
            'pin': pin,
            'name': str(row.get(name_col) if name_col else 'Unknown').strip(),
            'subjects': subjects_data,
            'meta': row_meta,
            'attendance': str(row.get('Attendance', '')).strip()
        })

        # if we used the next row as marks row, skip it as well
        i += 2

    return {
        'subject_cols': subject_cols,
        'meta_cols': meta_cols,
        'rows': normalized_rows
    }