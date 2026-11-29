-- ============================================================
--                      DATABASE SCHEMA
--
-- STATE:              StateID (PK), StateName, StateCode
-- INSTITUTION:        InstitutionID (PK), Name, ControlType, StateID (FK)
-- ACADEMIC_YEAR:      YearID (PK), StartYear, EndYear
-- ENROLLMENT:         InstitutionID (PK, FK), YearID (PK, FK), EnrollmentCount
-- TUITION_RECORD:     InstitutionID (PK, FK), YearID (PK, FK), ResidencyCategory (PK), TuitionAmount
-- COMPLETION_RECORD:  InstitutionID (PK, FK), YearID (PK, FK), CohortDefinition (PK), CompletionRate
-- STUDENT_COHORT:     CohortID (PK), InstitutionID (FK), ReportingYearID (FK), CohortDefinition
-- EARNINGS_OUTCOME:   CohortID (PK, FK), MeasurementPeriod (PK), MedianEarnings
-- DEBT_OUTCOME:       InstitutionID (PK, FK), YearID (PK, FK), MedianDebt
--
-- ============================================================


-- STATE
CREATE TABLE state (
    state_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    state_name VARCHAR(50) NOT NULL UNIQUE,
    state_code CHAR(2) NOT NULL UNIQUE
);

-- INSTITUTION
CREATE TABLE institution (
    institution_id INTEGER PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    control_type VARCHAR(30) NOT NULL,
    state_id INTEGER NOT NULL REFERENCES state(state_id),

    CONSTRAINT chk_control_type
        CHECK (control_type IN (
            'Public',
            'Private nonprofit',
            'Private for-profit'
        ))
);

-- ACADEMIC_YEAR
CREATE TABLE academic_year (
    year_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    start_year INTEGER NOT NULL,
    end_year INTEGER NOT NULL,

    CONSTRAINT uq_academic_year
        UNIQUE (start_year, end_year),

    CONSTRAINT chk_academic_year
        CHECK (end_year = start_year + 1)
);

-- ENROLLMENT
CREATE TABLE enrollment (
    institution_id INTEGER NOT NULL REFERENCES institution(institution_id),
    year_id INTEGER NOT NULL REFERENCES academic_year(year_id),
    enrollment_count INTEGER,

    PRIMARY KEY (institution_id, year_id),

    CONSTRAINT chk_enrollment_count
        CHECK (enrollment_count >= 0)
);

-- TUITION_RECORD
CREATE TABLE tuition_record (
    institution_id INTEGER NOT NULL REFERENCES institution(institution_id),
    year_id INTEGER NOT NULL REFERENCES academic_year(year_id),
    residency_category VARCHAR(30) NOT NULL,

    tuition_amount NUMERIC(12,2),

    PRIMARY KEY (
        institution_id,
        year_id,
        residency_category
    ),

    CONSTRAINT chk_residency
        CHECK (residency_category IN (
            'In-state',
            'Out-of-state',
            'Private'
        )),

    CONSTRAINT chk_tuition
        CHECK (tuition_amount IS NULL OR tuition_amount >= 0)
);

-- COMPLETION_RECORD
CREATE TABLE completion_record (
    institution_id INTEGER NOT NULL REFERENCES institution(institution_id),
    year_id INTEGER NOT NULL REFERENCES academic_year(year_id),
    cohort_definition VARCHAR(255) NOT NULL,

    completion_rate NUMERIC(5,4) NOT NULL,

    PRIMARY KEY (
        institution_id,
        year_id,
        cohort_definition
    ),

    CONSTRAINT chk_completion_rate
        CHECK (completion_rate BETWEEN 0 AND 1)
);

-- STUDENT_COHORT
CREATE TABLE student_cohort (
    cohort_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    
    institution_id INTEGER NOT NULL REFERENCES institution(institution_id),
    reporting_year_id INTEGER NOT NULL REFERENCES academic_year(year_id),
    cohort_definition VARCHAR(255) NOT NULL,

    CONSTRAINT uq_student_cohort
        UNIQUE (
            institution_id,
            reporting_year_id,
            cohort_definition
        )
);

-- EARNINGS_OUTCOME
CREATE TABLE earnings_outcome (
    cohort_id INTEGER NOT NULL REFERENCES student_cohort(cohort_id),
    measurement_period SMALLINT NOT NULL,

    median_earnings NUMERIC(12,2) NOT NULL,

    PRIMARY KEY (
        cohort_id,
        measurement_period
    ),

    CONSTRAINT chk_earnings_period
        CHECK (measurement_period IN (6, 7, 8, 9, 10, 11)),

    CONSTRAINT chk_median_earnings
        CHECK (median_earnings >= 0)
);

-- DEBT_OUTCOME
CREATE TABLE debt_outcome (
    institution_id INTEGER NOT NULL REFERENCES institution(institution_id),
    year_id INTEGER NOT NULL REFERENCES academic_year(year_id),

    median_debt NUMERIC(12,2) NOT NULL,

    PRIMARY KEY (
        institution_id,
        year_id
    ),

    CONSTRAINT chk_median_debt
        CHECK (median_debt >= 0)
);