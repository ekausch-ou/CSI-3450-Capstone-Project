-- ============================================================
--                      INDEXES
-- ============================================================

-- INSTITUTION
CREATE INDEX idx_institution_state
    ON institution(state_id);

CREATE INDEX idx_institution_name
    ON institution(name);

-- ENROLLMENT
CREATE INDEX idx_enrollment_year
    ON enrollment(year_id);

-- TUITION_RECORD
CREATE INDEX idx_tuition_year
    ON tuition_record(year_id);

-- COMPLETION_RECORD
CREATE INDEX idx_completion_year
    ON completion_record(year_id);

-- STUDENT_COHORT
CREATE INDEX idx_student_cohort_year
    ON student_cohort(reporting_year_id);

-- DEBT_OUTCOME
CREATE INDEX idx_debt_year
    ON debt_outcome(year_id);