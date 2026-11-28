
-- ==========================================

-- Project 5 — College Performance and Student Outcomes Database

-- INSTITUTION:        InstitutionID (PK), Name, ControlType, StateID (FK)
-- STATE:              StateID (PK), StateName, StateCode
-- ACADEMIC_YEAR:      YearID (PK), StartYear, EndYear
-- ENROLLMENT:         InstitutionID (FK), YearID (FK), EnrollmentCount
-- TUITION_RECORD:     InstitutionID (FK), YearID (FK), TuitionAmount, ResidencyCategory
-- COMPLETION_RECORD:  InstitutionID (FK), YearID (FK), CompletionRate, CohortDefinition
-- EARNINGS_OUTCOME:   InstitutionID (FK), CohortID (FK), MeasurementPeriod, MedianEarnings
-- DEBT_OUTCOME:       InstitutionID (FK), CohortID (FK), MedianDebt
-- STUDENT_COHORT:     CohortID (PK), InstitutionID (FK), CohortDefinition, EntryYear

-- ==========================================

-- Database Schema

-- ==========================================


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
    institution_id INTEGER REFERENCES institution(institution_id),
    year_id INTEGER REFERENCES academic_year(year_id),
    enrollment_count INTEGER,

    PRIMARY KEY (institution_id, year_id),

    CONSTRAINT chk_enrollment_count
        CHECK (enrollment_count >= 0)
);

-- TUITION_RECORD
CREATE TABLE tuition_record (
    institution_id INTEGER REFERENCES institution(institution_id),
    year_id INTEGER REFERENCES academic_year(year_id),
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
    institution_id INTEGER REFERENCES institution(institution_id),
    year_id INTEGER REFERENCES academic_year(year_id),
    cohort_definition VARCHAR(255) NOT NULL,

    completion_rate NUMERIC(5,4),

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

    institution_id INTEGER NOT NULL
        REFERENCES institution(institution_id),

    cohort_definition VARCHAR(255) NOT NULL,
    entry_year INTEGER NOT NULL,

    CONSTRAINT uq_cohort_institution
        UNIQUE (institution_id, cohort_id)
);

-- EARNINGS_OUTCOME
CREATE TABLE earnings_outcome (
    institution_id INTEGER NOT NULL,
    cohort_id INTEGER NOT NULL,

    measurement_period INTEGER NOT NULL,
    median_earnings NUMERIC(12,2),

    PRIMARY KEY (
        institution_id,
        cohort_id,
        measurement_period
    ),

    FOREIGN KEY (institution_id, cohort_id)
        REFERENCES student_cohort(institution_id, cohort_id),

    CONSTRAINT chk_earnings_period
        CHECK (measurement_period > 0),

    CONSTRAINT chk_median_earnings
        CHECK (median_earnings IS NULL OR median_earnings >= 0)
);

-- DEBT_OUTCOME
CREATE TABLE debt_outcome (
    institution_id INTEGER NOT NULL,
    cohort_id INTEGER NOT NULL,
    median_debt NUMERIC(12,2),

    PRIMARY KEY (institution_id, cohort_id),

    FOREIGN KEY (institution_id, cohort_id)
        REFERENCES student_cohort(institution_id, cohort_id),

    CONSTRAINT chk_median_debt
        CHECK (median_debt IS NULL OR median_debt >= 0)
);
