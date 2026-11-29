"""
College Scorecard -> PostgreSQL loader (single script, no staging tables).

Requires:  pip install pandas psycopg2-binary
Connection settings live in DB_CONFIG below.

Input can be one file, several files, a folder, or any mix. Each file must be named
like MERGED2013_14_PP.csv (the start year is taken from the filename). Folders are
scanned for matching MERGED*_PP.csv files; anything else in them is ignored.

Usage:
    python load_scorecard.py "C:/data/MERGED2013_14_PP.csv"
    python load_scorecard.py "C:/data/scorecard_folder"
    python load_scorecard.py file1.csv file2.csv folderA
    python load_scorecard.py "C:/data/scorecard_folder" --truncate   # wipe tables first

Everything runs in ONE transaction: if any section fails, nothing is written.
"""
import argparse
import io
import re
import sys
import pandas as pd

from pathlib import Path
from web.const import DB_CONFIG, STATES, SOURCE_COLS, EARNINGS_PERIODS, COMPLETION_DEFS 


# ======================================================================
# CONFIG
# ======================================================================

NA_VALUES = ["NULL", "PrivacySuppressed", "PS", "NA", ""]
FILE_RE = re.compile(r"MERGED(\d{4})_(\d{2})_PP\.csv$", re.IGNORECASE)

CONTROL_MAP = {1: "Public", 2: "Private nonprofit", 3: "Private for-profit"}
COHORT_DEFINITION = "Institution-level Scorecard cohort"



# ======================================================================
# DB HELPER
# ======================================================================
class DB:
    def __init__(self, config):
        import psycopg2
        self.conn = psycopg2.connect(**config)

    def truncate_all(self):
        print("Truncating all tables ...")
        with self.conn.cursor() as cur:
            cur.execute("""TRUNCATE debt_outcome, earnings_outcome, student_cohort,
                           completion_record, tuition_record, enrollment, institution,
                           academic_year, state RESTART IDENTITY CASCADE""")

    def copy(self, table, df):
        """Bulk-load a DataFrame with COPY. Column order = DataFrame column order."""
        print(f"  {table:<18} {len(df):>9,} rows")
        if df.empty:
            return
        buf = io.StringIO()
        df.to_csv(buf, index=False, header=False)   # NA -> empty -> NULL
        buf.seek(0)
        cols = ", ".join(df.columns)
        with self.conn.cursor() as cur:
            cur.copy_expert(f"COPY {table} ({cols}) FROM STDIN WITH (FORMAT csv)", buf)

    def query(self, sql):
        with self.conn.cursor() as cur:
            cur.execute(sql)
            return cur.fetchall()

    def commit(self):
        self.conn.commit()

    def rollback(self):
        self.conn.rollback()


# ======================================================================
# SECTION 0: READ SOURCE FILES
# ======================================================================
def read_one(path):
    for enc in ("utf-8-sig", "cp1252"):                 # old files are often cp1252
        try:
            return pd.read_csv(
                path, dtype=str, na_values=NA_VALUES, keep_default_na=False,
                usecols=lambda c: c.strip().upper() in SOURCE_COLS, encoding=enc,
            )
        except UnicodeDecodeError:
            continue
    raise RuntimeError(f"Could not decode {path}")


def collect_files(paths):
    """Expand a mix of files and folders into a sorted, de-duplicated list of MERGED files."""
    found = {}
    for raw_path in paths:
        p = Path(raw_path)
        if p.is_dir():
            matches = [f for f in p.glob("*.csv") if FILE_RE.search(f.name)]
            if not matches:
                print(f"  warning: no MERGED*_PP.csv files in {p}", file=sys.stderr)
        elif p.is_file():
            if not FILE_RE.search(p.name):
                sys.exit(f"File name must look like MERGED2013_14_PP.csv: {p.name}")
            matches = [p]
        else:
            sys.exit(f"Path not found: {p}")
        for f in matches:
            found[f.resolve()] = f
    if not found:
        sys.exit("No MERGED*_PP.csv files to load.")
    return sorted(found.values(), key=lambda f: f.name)


def read_source(paths):
    files = collect_files(paths)
    frames = []
    for p in files:
        df = read_one(p)
        df.columns = [c.strip().upper() for c in df.columns]
        df = df.reindex(columns=SOURCE_COLS)   # missing in old years -> NaN
        df.insert(0, "start_year", int(FILE_RE.search(p.name).group(1)))
        frames.append(df)
        print(f"  read {p.name}: {len(df):,} rows")
    raw = pd.concat(frames, ignore_index=True)

    # type conversion (anything unparseable becomes NA)
    int_cols = ["UNITID", "CONTROL", "UGDS"]
    num_cols = ["TUITIONFEE_IN", "TUITIONFEE_OUT", "C150_4", "C150_L4",
                "MD_EARN_WNE_P6", "MD_EARN_WNE_P8", "MD_EARN_WNE_P10", "DEBT_MDN"]
    for c in int_cols:
        raw[c] = pd.to_numeric(raw[c], errors="coerce").round().astype("Int64")
    for c in num_cols:
        raw[c] = pd.to_numeric(raw[c], errors="coerce")
    raw["INSTNM"] = raw["INSTNM"].str.strip()
    raw["STABBR"] = raw["STABBR"].str.strip().str.upper()
    return raw[raw["UNITID"].notna()].copy()


# ======================================================================
# SECTION 1: STATE
# ======================================================================
def load_state(db):
    df = pd.DataFrame(STATES, columns=["state_name", "state_code"])
    db.copy("state", df)
    return {code: sid for sid, code in db.query("SELECT state_id, state_code FROM state")}


# ======================================================================
# SECTION 2: ACADEMIC_YEAR
# ======================================================================
def load_academic_year(db, raw):
    years = sorted(raw["start_year"].unique())
    df = pd.DataFrame({"start_year": years, "end_year": [y + 1 for y in years]})
    db.copy("academic_year", df)
    return {sy: yid for yid, sy in db.query("SELECT year_id, start_year FROM academic_year")}


# ======================================================================
# SECTION 3: INSTITUTION  (most recent year's name/state/control wins)
# ======================================================================
def load_institution(db, raw, state_ids):
    df = raw[raw["CONTROL"].isin(CONTROL_MAP) & raw["INSTNM"].notna()
             & raw["STABBR"].isin(state_ids)].copy()
    df = df.sort_values("start_year", ascending=False).drop_duplicates("UNITID")
    out = pd.DataFrame({
        "institution_id": df["UNITID"],
        "name": df["INSTNM"],
        "control_type": df["CONTROL"].map(CONTROL_MAP),
        "state_id": df["STABBR"].map(state_ids),
    }).sort_values("institution_id")
    db.copy("institution", out)
    return set(out["institution_id"])


# ======================================================================
# SECTION 4: ENROLLMENT  (UGDS)
# ======================================================================
def load_enrollment(db, raw, valid_inst, year_ids):
    df = raw[raw["UNITID"].isin(valid_inst) & raw["UGDS"].notna() & (raw["UGDS"] >= 0)]
    out = pd.DataFrame({
        "institution_id": df["UNITID"],
        "year_id": df["start_year"].map(year_ids),
        "enrollment_count": df["UGDS"],
    })
    db.copy("enrollment", out)


# ======================================================================
# SECTION 5: TUITION_RECORD
#   Public: In-state + Out-of-state.  Private (nonprofit/for-profit): one 'Private' price.
# ======================================================================
def load_tuition(db, raw, valid_inst, year_ids):
    df = raw[raw["UNITID"].isin(valid_inst)]
    pub = df[df["CONTROL"] == 1]
    priv = df[df["CONTROL"].isin([2, 3])]

    parts = [
        ("In-state",     pub["UNITID"],  pub["start_year"],  pub["TUITIONFEE_IN"]),
        ("Out-of-state", pub["UNITID"],  pub["start_year"],  pub["TUITIONFEE_OUT"]),
        ("Private",      priv["UNITID"], priv["start_year"], priv["TUITIONFEE_IN"].fillna(priv["TUITIONFEE_OUT"])),
    ]
    frames = [pd.DataFrame({
        "institution_id": inst,
        "year_id": yr.map(year_ids),
        "residency_category": cat,
        "tuition_amount": amt,
    }) for cat, inst, yr, amt in parts]

    out = pd.concat(frames, ignore_index=True)
    out = out[out["tuition_amount"].notna() & (out["tuition_amount"] >= 0)]
    db.copy("tuition_record", out)


# ======================================================================
# SECTION 6: COMPLETION_RECORD  (C150_4 and C150_L4)
# ======================================================================
def load_completion(db, raw, valid_inst, year_ids):
    df = raw[raw["UNITID"].isin(valid_inst)]
    frames = [pd.DataFrame({
        "institution_id": df["UNITID"],
        "year_id": df["start_year"].map(year_ids),
        "cohort_definition": label,
        "completion_rate": df[col],
    }) for col, label in COMPLETION_DEFS.items()]

    out = pd.concat(frames, ignore_index=True)
    out = out[out["completion_rate"].between(0, 1)]
    db.copy("completion_record", out)


# ======================================================================
# SECTION 7: STUDENT_COHORT
#   One institution-level cohort per institution per file year that has earnings/debt data.
#   cohort_id is an identity column, so we read the generated IDs back afterwards.
# ======================================================================
def load_student_cohort(db, raw, valid_inst, year_ids):
    df = raw[raw["UNITID"].isin(valid_inst)]
    has_outcome = df[list(EARNINGS_PERIODS) + ["DEBT_MDN"]].notna().any(axis=1)
    df = df[has_outcome]

    out = pd.DataFrame({
        "institution_id": df["UNITID"],
        "cohort_definition": COHORT_DEFINITION,
        "entry_year_id": df["start_year"].map(year_ids),
    })
    db.copy("student_cohort", out)

    # (institution_id, entry_year_id) -> cohort_id
    rows = db.query(f"""SELECT institution_id, entry_year_id, cohort_id FROM student_cohort
                        WHERE cohort_definition = '{COHORT_DEFINITION}'""")
    return {(i, y): c for i, y, c in rows}


def attach_cohort_id(df, year_ids, cohort_ids):
    keys = list(zip(df["UNITID"], df["start_year"].map(year_ids)))
    return pd.Series([cohort_ids.get(k) for k in keys], index=df.index, dtype="Int64")


# ======================================================================
# SECTION 8: EARNINGS_OUTCOME  (6, 8, 10 years after entry)
# ======================================================================
def load_earnings(db, raw, valid_inst, year_ids, cohort_ids):
    df = raw[raw["UNITID"].isin(valid_inst)].copy()
    df["cohort_id"] = attach_cohort_id(df, year_ids, cohort_ids)
    df = df[df["cohort_id"].notna()]

    frames = [pd.DataFrame({
        "cohort_id": df["cohort_id"],
        "measurement_period": period,
        "median_earnings": df[col],
    }) for col, period in EARNINGS_PERIODS.items()]

    out = pd.concat(frames, ignore_index=True)
    out = out[out["median_earnings"].notna() & (out["median_earnings"] >= 0)]
    db.copy("earnings_outcome", out)


# ======================================================================
# SECTION 9: DEBT_OUTCOME
# ======================================================================
def load_debt(db, raw, valid_inst, year_ids, cohort_ids):
    df = raw[raw["UNITID"].isin(valid_inst)].copy()
    df["cohort_id"] = attach_cohort_id(df, year_ids, cohort_ids)
    df = df[df["cohort_id"].notna() & df["DEBT_MDN"].notna() & (df["DEBT_MDN"] >= 0)]

    out = pd.DataFrame({"cohort_id": df["cohort_id"], "median_debt": df["DEBT_MDN"]})
    db.copy("debt_outcome", out)


# ======================================================================
# MAIN
# ======================================================================
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+", help="MERGED*_PP.csv file(s) and/or folder(s)")
    ap.add_argument("--truncate", action="store_true", help="Empty all tables before loading")
    args = ap.parse_args()

    print("Section 0: reading source files")
    raw = read_source(args.paths)
    print(f"  total: {len(raw):,} rows\n")

    db = DB(DB_CONFIG)
    try:
        if args.truncate:
            db.truncate_all()

        print("Loading tables")
        state_ids  = load_state(db)                                      # 1
        year_ids   = load_academic_year(db, raw)                         # 2
        valid_inst = load_institution(db, raw, state_ids)                # 3
        load_enrollment(db, raw, valid_inst, year_ids)                   # 4
        load_tuition(db, raw, valid_inst, year_ids)                      # 5
        load_completion(db, raw, valid_inst, year_ids)                   # 6
        cohort_ids = load_student_cohort(db, raw, valid_inst, year_ids)  # 7
        load_earnings(db, raw, valid_inst, year_ids, cohort_ids)         # 8
        load_debt(db, raw, valid_inst, year_ids, cohort_ids)             # 9

        db.commit()
        print("\nDone.")
    except Exception:
        db.rollback()
        print("\nERROR: transaction rolled back, nothing was written.", file=sys.stderr)
        raise


if __name__ == "__main__":
    main()