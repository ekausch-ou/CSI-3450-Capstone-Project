
import io
import re
from pathlib import Path
from contextlib import closing

import pandas as pd
import psycopg2

from const import (
    DB_CONFIG,
    SOURCE_COLS,
    NA_VALUES,
    CONTROL_MAP,
    EARNINGS_PERIODS,
    DEBT_COLUMNS,
    COMPLETION_DEFS,
    COHORT_DEFINITION,
    TABLES,
)

FILE_PATTERN = r"MERGED(\d{4})_(\d{2})_PP\.csv"
FILE_RE = re.compile(FILE_PATTERN, re.IGNORECASE)

class ImportProblem(Exception):
    """Something the user can fix (bad file name, empty state table, ...)."""


def connect():
    return psycopg2.connect(**DB_CONFIG)


def copy(cur, table, df):
    """Bulk-load a DataFrame with COPY. Column order = DataFrame column order."""
    if df.empty:
        return
    buf = io.StringIO()
    df.to_csv(buf, index=False, header=False)   # NA -> empty -> NULL
    buf.seek(0)
    cur.copy_expert(f"COPY {table} ({', '.join(df.columns)}) FROM STDIN WITH (FORMAT csv)", buf)


# ======================================================================
# READING CSV FILES
# ======================================================================
def read_source(files):
    frames = []
    for p in files:
        df = pd.read_csv(p, dtype=str, na_values=NA_VALUES, keep_default_na=False,
                usecols=lambda c: c.strip().upper() in SOURCE_COLS, encoding="utf-8-sig",
            )
        df.columns = [c.strip().upper() for c in df.columns]
        df = df.reindex(columns=SOURCE_COLS)   # missing in old years -> NaN
        df.insert(0, "start_year", int(FILE_RE.search(p.name).group(1)))
        frames.append(df)
    raw = pd.concat(frames, ignore_index=True)

    int_cols = ["UNITID", "CONTROL", "UGDS"]
    num_cols = [
        "TUITIONFEE_IN",
        "TUITIONFEE_OUT",
        "C150_4",
        "C150_L4",
        "MD_EARN_WNE_P6",
        "MD_EARN_WNE_P8",
        "MD_EARN_WNE_P10",
        "DEBT_MDN",
        "GRAD_DEBT_MDN",
    ]
    print("Raw earnings values before conversion:")
    print(df[["MD_EARN_WNE_P6", "MD_EARN_WNE_P8", "MD_EARN_WNE_P10"]].head(10))
    for c in int_cols:
        raw[c] = pd.to_numeric(raw[c], errors="coerce").round().astype("Int64")
    for c in num_cols:
        raw[c] = pd.to_numeric(raw[c], errors="coerce")
    raw["INSTNM"] = raw["INSTNM"].str.strip()
    raw["STABBR"] = raw["STABBR"].str.strip().str.upper()
    return raw[raw["UNITID"].notna()].copy()


# ======================================================================
# STATE  (one-time load, then lookup)
# ======================================================================

def _state_ids(cur):
    cur.execute("SELECT state_id, state_code FROM state")
    rows = cur.fetchall()

    state_ids = {}
    for id, code in rows:
        state_ids[code] = id

    return state_ids

# ======================================================================
# ACADEMIC_YEAR
# ======================================================================
def _load_academic_year(cur, raw):
    years = sorted(int(y) for y in raw["start_year"].unique())
    df = pd.DataFrame({"start_year": years, "end_year": [y + 1 for y in years]})
    copy(cur, "academic_year", df)
    cur.execute("SELECT year_id, start_year FROM academic_year")
    return {sy: yid for yid, sy in cur.fetchall()}


# ======================================================================
# INSTITUTION  (most recent year's name/state/control wins)
# ======================================================================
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
    copy(cur, "institution", out)
    return set(out["institution_id"])


# ======================================================================
# ENROLLMENT  (UGDS)
# ======================================================================
def _load_enrollment(cur, raw, valid_inst, year_ids):
    df = raw[raw["UNITID"].isin(valid_inst) & raw["UGDS"].notna() & (raw["UGDS"] >= 0)]
    out = pd.DataFrame({
        "institution_id": df["UNITID"],
        "year_id": df["start_year"].map(year_ids),
        "enrollment_count": df["UGDS"],
    })
    copy(cur, "enrollment", out)


# ======================================================================
# TUITION_RECORD
#   Public: In-state + Out-of-state.  Private (nonprofit/for-profit): one 'Private' price.
# ======================================================================
def _load_tuition(cur, raw, valid_inst, year_ids):
    df = raw[raw["UNITID"].isin(valid_inst)]
    pub = df[df["CONTROL"] == 1]
    priv = df[df["CONTROL"].isin([2, 3])]

    private_tuition = priv["TUITIONFEE_IN"].copy()
    missing_tuition = private_tuition.isna()
    private_tuition[missing_tuition] = priv.loc[missing_tuition, "TUITIONFEE_OUT"]

    parts = [
        ("In-state",     pub["UNITID"],  pub["start_year"],  pub["TUITIONFEE_IN"]),
        ("Out-of-state", pub["UNITID"],  pub["start_year"],  pub["TUITIONFEE_OUT"]),
        ("Private",      priv["UNITID"], priv["start_year"], private_tuition),
    ]
    frames = [pd.DataFrame({
        "institution_id": inst,
        "year_id": yr.map(year_ids),
        "residency_category": cat,
        "tuition_amount": amt,
    }) for cat, inst, yr, amt in parts]
    out = pd.concat(frames, ignore_index=True)
    out = out[out["tuition_amount"].notna() & (out["tuition_amount"] >= 0)]
    copy(cur, "tuition_record", out)


# ======================================================================
# COMPLETION_RECORD  (C150_4 and C150_L4)
# ======================================================================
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

    valid_rates = (
        (out["completion_rate"] >= 0) &
        (out["completion_rate"] <= 1)
    )
    out = out[valid_rates]
    copy(cur, "completion_record", out)


# ======================================================================
# STUDENT_COHORT  (one institution-level cohort per institution per year with outcome data)
#   cohort_id is an identity column, so the generated IDs are read back afterwards.
# ======================================================================
def _load_student_cohort(cur, raw, valid_inst, year_ids):
    df = raw[
        raw["UNITID"].isin(valid_inst)
        & raw[list(EARNINGS_PERIODS)].notna().any(axis=1)
    ].copy()

    out = pd.DataFrame({
        "institution_id": df["UNITID"],
        "reporting_year_id": df["start_year"].map(year_ids),
        "cohort_definition": COHORT_DEFINITION,
    })

    out = out.drop_duplicates()

    copy(cur, "student_cohort", out)

    cur.execute(
        """
        SELECT institution_id, reporting_year_id, cohort_id
        FROM student_cohort
        WHERE cohort_definition = %s
        """,
        (COHORT_DEFINITION,)
    )

    cohort_ids = {}

    for institution_id, year_id, cohort_id in cur.fetchall():
        cohort_ids[(institution_id, year_id)] = cohort_id

    return cohort_ids

def _attach_cohort_id(df, year_ids, cohort_ids):
    keys = list(zip(
        df["UNITID"],
        df["start_year"].map(year_ids)
    ))

    return pd.Series(
        [cohort_ids.get(key) for key in keys],
        index=df.index,
        dtype="Int64"
    )


# ======================================================================
# EARNINGS_OUTCOME  (6, 8, 10 years after entry)
# ======================================================================
def _load_earnings(cur, raw, valid_inst, year_ids, cohort_ids):
    df = raw[
        raw["UNITID"].isin(valid_inst)
    ].copy()

    df["cohort_id"] = _attach_cohort_id(
        df, year_ids, cohort_ids
    )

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

    out = out[
        out["median_earnings"].notna()
        & (out["median_earnings"] >= 0)
    ]

    copy(cur, "earnings_outcome", out)


# ======================================================================
# DEBT_OUTCOME
# ======================================================================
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

    valid_debt = (
        out["median_debt"].notna()
        & (out["median_debt"] >= 0)
    )

    out = out[valid_debt]

    copy(cur, "debt_outcome", out)


# ======================================================================
# PUBLIC ENTRY POINTS
# ======================================================================
def _truncate(cur): #Clear Tables
    cur.execute("""TRUNCATE debt_outcome, earnings_outcome, student_cohort, completion_record,
                tuition_record, enrollment, institution, academic_year
                RESTART IDENTITY CASCADE""")


def import_scorecard(paths, truncate=False):
    """Load one or more MERGED files in a single transaction."""

    files = [Path(path) for path in paths]

    for file in files:
        if not file.is_file():
            raise ImportProblem(f"File not found: {file}")
        if not FILE_RE.fullmatch(file.name):
            raise ImportProblem(f"Invalid Scorecard file: {file.name}")

    raw = read_source(files)
    earnings_cols = list(EARNINGS_PERIODS)

    print("Earnings columns expected:", earnings_cols)
    print("Earnings columns in SOURCE_COLS:", [c for c in earnings_cols if c in SOURCE_COLS])
    print("Earnings non-null counts:")
    print(raw[earnings_cols].notna().sum())
    print("Sample earnings values:")
    print(raw[earnings_cols].head(10))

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


def table_counts():
    conn = connect()
    try:
        with conn.cursor() as cur:
            counts = {}
            for t in TABLES:                      # fixed list, safe to interpolate
                cur.execute(f"SELECT count(*) FROM {t}")
                counts[t] = cur.fetchone()[0]
            return counts
    finally:
        conn.close()
