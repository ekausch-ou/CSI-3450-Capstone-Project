# ============================================================
#                   PROJECT CONSTANTS
# ============================================================ 

# ------------------------------
# DB Connection
# ------------------------------
DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "dbname": "college_scorecard",
    "user": "postgres",
    "password": "CSI-3450",
}

# ------------------------------
# Data Import
# ------------------------------
SOURCE_COLS = [
    "UNITID",
    "INSTNM",
    "STABBR",
    "CONTROL",
    "UGDS",
    "TUITIONFEE_IN",
    "TUITIONFEE_OUT",
    "C150_4",
    "C150_L4",
    "MD_EARN_WNE_P6",
    "MD_EARN_WNE_P7",
    "MD_EARN_WNE_P8",
    "MD_EARN_WNE_P9",
    "MD_EARN_WNE_P10",
    "MD_EARN_WNE_P11",
    "DEBT_MDN",
    "GRAD_DEBT_MDN",
]

NA_VALUES = [
    "NULL",
    "PrivacySuppressed",
    "PS",
    "NA",
    ""
]

CONTROL_MAP = {
    1: "Public",
    2: "Private nonprofit",
    3: "Private for-profit",
}

EARNINGS_PERIODS = {
    "MD_EARN_WNE_P6": 6,
    "MD_EARN_WNE_P7": 7,
    "MD_EARN_WNE_P8": 8,
    "MD_EARN_WNE_P9": 9,
    "MD_EARN_WNE_P10": 10,
    "MD_EARN_WNE_P11": 11,
}

DEBT_COLUMNS = {
    "DEBT_MDN": "Median original loan principal upon entering repayment",
    "GRAD_DEBT_MDN": "Median debt for students who have completed",
}

COMPLETION_DEFS = {
    "C150_4": "150% completion rate for four-year institutions",
    "C150_L4": "150% completion rate for less-than-four-year institutions",
}

COHORT_DEFINITION = (
    "Institution-level entry cohort used for earnings reporting"
)

TABLES = [
    "state",
    "academic_year",
    "institution",
    "enrollment",
    "tuition_record",
    "completion_record",
    "student_cohort",
    "earnings_outcome",
    "debt_outcome",
]

STATES = [
    ("Alabama","AL"),
    ("Alaska","AK"),
    ("Arizona","AZ"),
    ("Arkansas","AR"),
    ("California","CA"),
    ("Colorado","CO"),
    ("Connecticut","CT"),
    ("Delaware","DE"),
    ("District of Columbia","DC"),
    ("Florida","FL"),
    ("Georgia","GA"),
    ("Hawaii","HI"),
    ("Idaho","ID"),
    ("Illinois","IL"),
    ("Indiana","IN"),
    ("Iowa","IA"),
    ("Kansas","KS"),
    ("Kentucky","KY"),
    ("Louisiana","LA"),
    ("Maine","ME"),
    ("Maryland","MD"),
    ("Massachusetts","MA"),
    ("Michigan","MI"),
    ("Minnesota","MN"),
    ("Mississippi","MS"),
    ("Missouri","MO"),
    ("Montana","MT"),
    ("Nebraska","NE"),
    ("Nevada","NV"),
    ("New Hampshire","NH"),
    ("New Jersey","NJ"),
    ("New Mexico","NM"),
    ("New York","NY"),
    ("North Carolina","NC"),
    ("North Dakota","ND"),
    ("Ohio","OH"),
    ("Oklahoma","OK"),
    ("Oregon","OR"),
    ("Pennsylvania","PA"),
    ("Rhode Island","RI"),
    ("South Carolina","SC"),
    ("South Dakota","SD"),
    ("Tennessee","TN"),
    ("Texas","TX"),
    ("Utah","UT"),
    ("Vermont","VT"),
    ("Virginia","VA"),
    ("Washington","WA"),
    ("West Virginia","WV"),
    ("Wisconsin","WI"),("Wyoming","WY"),
    ("American Samoa","AS"),
    ("Federated States of Micronesia","FM"),("Guam","GU"),
    ("Marshall Islands","MH"),
    ("Northern Mariana Islands","MP"),("Palau","PW"),
    ("Puerto Rico","PR"),
    ("U.S. Virgin Islands","VI"),
]