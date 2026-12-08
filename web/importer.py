import re
import pandas as pd
import psycopg2

from pathlib import Path

from const import (
    DB_CONFIG, SOURCE_COLS, NA_VALUES, CONTROL_MAP, EARNINGS_PERIODS,
    DEBT_COLUMNS, COMPLETION_DEFS, COHORT_DEFINITION, TABLES,
)

FILE_PATTERN = r"MERGED(\d{4})_(\d{2})_PP\.csv"
FILE_RE = re.compile(FILE_PATTERN, re.IGNORECASE)

def connect():
    return psycopg2.connect(**DB_CONFIG)


def _rows(df):
    """Convert DataFrame rows to psycopg2 values."""
    for row in df.itertuples(index=False, name=None):
        yield tuple(
            None if pd.isna(value) else value.item() if hasattr(value, "item") else value
            for value in row
        )


# ======================================================================
# READING CSV FILES
# ======================================================================
def read_source(files):
    frames = []

    for p in files:
        df = pd.read_csv(p, dtype=str, na_values=NA_VALUES, keep_default_na=False, usecols=lambda c: c.strip().upper() in SOURCE_COLS, encoding="utf-8-sig")
        df.columns = [c.strip().upper() for c in df.columns]
        df = df.reindex(columns=SOURCE_COLS)
        df.insert(0, "start_year", int(FILE_RE.search(p.name).group(1)))
        frames.append(df)

    raw = pd.concat(frames, ignore_index=True)

    int_cols = ["UNITID", "CONTROL", "UGDS"]
    num_cols = [
        "TUITIONFEE_IN", "TUITIONFEE_OUT", "C150_4", "C150_L4",
        "MD_EARN_WNE_P6", "MD_EARN_WNE_P7", "MD_EARN_WNE_P8",
        "MD_EARN_WNE_P9", "MD_EARN_WNE_P10", "MD_EARN_WNE_P11",
        "DEBT_MDN", "GRAD_DEBT_MDN",
    ]
    
    for c in int_cols:
        raw[c] = pd.to_numeric(raw[c], errors="coerce").round().astype("Int64")
    for c in num_cols:
        raw[c] = pd.to_numeric(raw[c], errors="coerce")

    raw["INSTNM"] = raw["INSTNM"].str.strip()
    raw["STABBR"] = raw["STABBR"].str.strip().str.upper()
    return raw[raw["UNITID"].notna()].copy()


# ======================================================================
# STATE
# ======================================================================
# SELECT state_id, state_code FROM state;

def _state_ids(cur):
    cur.execute("SELECT state_id, state_code FROM state")
    rows = cur.fetchall()

    state_ids = {}
    for state_id, code in rows:
        state_ids[code] = state_id

    return state_ids


# ======================================================================
# ACADEMIC_YEAR
# ======================================================================
# INSERT academic years into the database the SELECT to return the required IDs
#
# INSERT INTO academic_year (start_year, end_year) VALUES (%s, %s)
# ON CONFLICT DO NOTHING;
#
# SELECT year_id, start_year FROM academic_year;

def _load_academic_year(cur, raw):
    years = sorted(int(y) for y in raw["start_year"].unique())
    df = pd.DataFrame({"start_year": years, "end_year": [y + 1 for y in years]})

    cur.executemany(
        "INSERT INTO academic_year (start_year, end_year) VALUES (%s, %s) "
        "ON CONFLICT DO NOTHING",
        _rows(df[["start_year", "end_year"]]),
    )
    cur.execute("SELECT year_id, start_year FROM academic_year")

    year_ids = {}
    for yid, sy in cur.fetchall():
        year_ids[sy] = yid

    return year_ids


# ======================================================================
# INSTITUTION
# ======================================================================
# INSERT INTO institution (institution_id, name, control_type, state_id) VALUES (%s, %s, %s, %s)
# ON CONFLICT (institution_id) DO NOTHING;

def _load_institution(cur, raw, state_ids):
    valid_control = raw["CONTROL"].isin(CONTROL_MAP)
    valid_name = raw["INSTNM"].notna()
    valid_state = raw["STABBR"].isin(state_ids)

    df = raw[valid_control & valid_name & valid_state].copy()
    df = df.sort_values("start_year", ascending=False).drop_duplicates("UNITID")

    out = pd.DataFrame({
        "institution_id": df["UNITID"],
        "name": df["INSTNM"],
        "control_type": df["CONTROL"].map(CONTROL_MAP),
        "state_id": df["STABBR"].map(state_ids),
    }).sort_values("institution_id")

    cur.executemany(
        "INSERT INTO institution (institution_id, name, control_type, state_id) VALUES (%s, %s, %s, %s) "
        "ON CONFLICT (institution_id) DO NOTHING",
        _rows(out[["institution_id", "name", "control_type", "state_id"]]),
    )
    return set(out["institution_id"])


# ======================================================================
# ENROLLMENT
# ======================================================================
# INSERT INTO enrollment (institution_id, year_id, enrollment_count) VALUES (%s, %s, %s)
# ON CONFLICT DO NOTHING;

def _load_enrollment(cur, raw, valid_inst, year_ids):
    df = raw[raw["UNITID"].isin(valid_inst) & raw["UGDS"].notna() & (raw["UGDS"] >= 0)]

    out = pd.DataFrame({
        "institution_id": df["UNITID"],
        "year_id": df["start_year"].map(year_ids),
        "enrollment_count": df["UGDS"],
    })

    cur.executemany(
        "INSERT INTO enrollment (institution_id, year_id, enrollment_count) VALUES (%s, %s, %s) "
        "ON CONFLICT DO NOTHING",
        _rows(out[["institution_id", "year_id", "enrollment_count"]]),
    )


# ======================================================================
# TUITION_RECORD
# ======================================================================
# INSERT INTO tuition_record (institution_id, year_id, residency_category, tuition_amount) 
# VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING;

def _load_tuition(cur, raw, valid_inst, year_ids):
    df = raw[raw["UNITID"].isin(valid_inst)]
    pub = df[df["CONTROL"] == 1]
    priv = df[df["CONTROL"].isin([2, 3])]

    private_tuition = priv["TUITIONFEE_IN"].copy()
    missing_tuition = private_tuition.isna()
    private_tuition[missing_tuition] = priv.loc[missing_tuition, "TUITIONFEE_OUT"]

    parts = [
        ("In-state", pub["UNITID"], pub["start_year"], pub["TUITIONFEE_IN"]),
        ("Out-of-state", pub["UNITID"], pub["start_year"], pub["TUITIONFEE_OUT"]),
        ("Private", priv["UNITID"], priv["start_year"], private_tuition),
    ]

    frames = [
        pd.DataFrame({
            "institution_id": inst,
            "year_id": yr.map(year_ids),
            "residency_category": cat,
            "tuition_amount": amt,
        })
        for cat, inst, yr, amt in parts
    ]

    out = pd.concat(frames, ignore_index=True)
    out = out[out["tuition_amount"].notna() & (out["tuition_amount"] >= 0)]

    cur.executemany(
        "INSERT INTO tuition_record (institution_id, year_id, residency_category, tuition_amount) "
        "VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING",
        _rows(out[["institution_id", "year_id", "residency_category", "tuition_amount"]]),
    )


# ======================================================================
# COMPLETION_RECORD
# ======================================================================
# INSERT INTO completion_record (institution_id, year_id, cohort_definition, completion_rate)
# VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING;

def _load_completion(cur, raw, valid_inst, year_ids):
    df = raw[raw["UNITID"].isin(valid_inst)]
    frames = []

    for col, label in COMPLETION_DEFS.items():
        completion_data = pd.DataFrame({
            "institution_id": df["UNITID"],
            "year_id": df["start_year"].map(year_ids),
            "cohort_definition": label,
            "completion_rate": df[col],
        })
        frames.append(completion_data)

    out = pd.concat(frames, ignore_index=True)
    valid_rates = (out["completion_rate"] >= 0) & (out["completion_rate"] <= 1)
    out = out[valid_rates]

    cur.executemany(
        "INSERT INTO completion_record (institution_id, year_id, cohort_definition, completion_rate) "
        "VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING",
        _rows(out[["institution_id", "year_id", "cohort_definition", "completion_rate"]]),
    )


# ======================================================================
# STUDENT_COHORT
# ======================================================================
# INSERT student cohort then SELECT the cohorts and return their IDs
#
# INSERT INTO student_cohort (institution_id, reporting_year_id, cohort_definition)
# VALUES (%s, %s, %s) ON CONFLICT DO NOTHING;
#
# SELECT institution_id, reporting_year_id, cohort_id
# FROM student_cohort
# WHERE cohort_definition = %s;

def _load_student_cohort(cur, raw, valid_inst, year_ids):
    df = raw[
        raw["UNITID"].isin(valid_inst) & raw[list(EARNINGS_PERIODS)].notna().any(axis=1)
    ].copy()

    out = pd.DataFrame({
        "institution_id": df["UNITID"],
        "reporting_year_id": df["start_year"].map(year_ids),
        "cohort_definition": COHORT_DEFINITION,
    }).drop_duplicates()

    cur.executemany(
        "INSERT INTO student_cohort (institution_id, reporting_year_id, cohort_definition) "
        "VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
        _rows(out[["institution_id", "reporting_year_id", "cohort_definition"]]),
    )

    cur.execute(
        "SELECT institution_id, reporting_year_id, cohort_id "
        "FROM student_cohort "
        "WHERE cohort_definition = %s",
        (COHORT_DEFINITION,),
    )

    cohort_ids = {}
    for institution_id, year_id, cohort_id in cur.fetchall():
        cohort_ids[(institution_id, year_id)] = cohort_id

    return cohort_ids


def _attach_cohort_id(df, year_ids, cohort_ids):
    keys = list(zip(df["UNITID"], df["start_year"].map(year_ids)))
    return pd.Series([cohort_ids.get(key) for key in keys], index=df.index, dtype="Int64")


# ======================================================================
# EARNINGS_OUTCOME
# ======================================================================
# INSERT INTO earnings_outcome (cohort_id, measurement_period, median_earnings)
# VALUES (%s, %s, %s) ON CONFLICT DO NOTHING;

def _load_earnings(cur, raw, valid_inst, year_ids, cohort_ids):
    df = raw[raw["UNITID"].isin(valid_inst)].copy()
    df["cohort_id"] = _attach_cohort_id(df, year_ids, cohort_ids)
    df = df[df["cohort_id"].notna()]

    frames = []

    for col, period in EARNINGS_PERIODS.items():
        earnings_data = pd.DataFrame({
            "cohort_id": df["cohort_id"],
            "measurement_period": period,
            "median_earnings": df[col],
        })
        frames.append(earnings_data)

    out = pd.concat(frames, ignore_index=True)
    out = out[out["median_earnings"].notna() & (out["median_earnings"] >= 0)]

    cur.executemany(
        "INSERT INTO earnings_outcome (cohort_id, measurement_period, median_earnings) "
        "VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
        _rows(out[["cohort_id", "measurement_period", "median_earnings"]]),
    )


# ======================================================================
# DEBT_OUTCOME
# ======================================================================
# INSERT INTO debt_outcome (institution_id, year_id, median_debt) VALUES (%s, %s, %s) 
# ON CONFLICT DO NOTHING;

def _load_debt(cur, raw, valid_inst, year_ids):
    df = raw[raw["UNITID"].isin(valid_inst)].copy()
    frames = []

    for col, definition in DEBT_COLUMNS.items():
        debt_data = pd.DataFrame({
            "institution_id": df["UNITID"],
            "year_id": df["start_year"].map(year_ids),
            "median_debt": df[col],
        })
        frames.append(debt_data)

    out = pd.concat(frames, ignore_index=True)
    valid_debt = out["median_debt"].notna() & (out["median_debt"] >= 0)
    out = out[valid_debt]

    cur.executemany(
        "INSERT INTO debt_outcome (institution_id, year_id, median_debt) VALUES (%s, %s, %s) "
        "ON CONFLICT DO NOTHING",
        _rows(out[["institution_id", "year_id", "median_debt"]]),
    )


# ======================================================================
# WEB APP FUNCTIONS
# ======================================================================
# TRUNCATE debt_outcome, earnings_outcome, student_cohort, completion_record, tuition_record, enrollment, institution, academic_year
# RESTART IDENTITY CASCADE;
def _truncate(cur):
    cur.execute(
        "TRUNCATE debt_outcome, earnings_outcome, student_cohort, completion_record, tuition_record, enrollment, institution, academic_year "
        "RESTART IDENTITY CASCADE"
        )

def import_scorecard(paths, truncate=False):
    files = [Path(path) for path in paths]

    for file in files:
        if not file.is_file():
            raise FileNotFoundError(f"File not found: {file}")
        if not FILE_RE.fullmatch(file.name):
            raise ValueError(f"Invalid Scorecard file: {file.name}")

    raw = read_source(files)
    conn = connect()

    try:
        with conn, conn.cursor() as cur:
            if truncate:
                _truncate(cur)

            state_ids = _state_ids(cur)
            year_ids = _load_academic_year(cur, raw)
            valid_inst = _load_institution(cur, raw, state_ids)

            _load_enrollment(cur, raw, valid_inst, year_ids)
            _load_tuition(cur, raw, valid_inst, year_ids)
            _load_completion(cur, raw, valid_inst, year_ids)

            cohort_ids = _load_student_cohort(cur, raw, valid_inst, year_ids)
            _load_earnings(cur, raw, valid_inst, year_ids, cohort_ids)
            _load_debt(cur, raw, valid_inst, year_ids)
    finally:
        conn.close()

    return table_counts()

# Get all table counts in DB
# SELECT count(*) FROM {t}; 
def table_counts():
    conn = connect()

    try:
        with conn.cursor() as cur:
            counts = {}
            for t in TABLES:
                cur.execute(f"SELECT count(*) FROM {t}")
                counts[t] = cur.fetchone()[0]
            return counts
    finally:
        conn.close()