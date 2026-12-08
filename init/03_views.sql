-- ============================================================
--                        VIEWS
-- ============================================================

CREATE OR REPLACE VIEW compare_institutions AS
SELECT
    i.institution_id,
    i.name,
    i.control_type,
    s.state_name,

    (SELECT SUM(e.enrollment_count)
     FROM enrollment e
     WHERE e.institution_id = i.institution_id
    ) AS total_enrollment,

    (SELECT SUM(t.tuition_amount)
     FROM tuition_record t
     WHERE t.institution_id = i.institution_id
    ) AS total_tuition,

    (SELECT AVG(cr.completion_rate)
     FROM completion_record cr
     WHERE cr.institution_id = i.institution_id
    ) AS average_completion_rate,

    (SELECT COUNT(*)
     FROM student_cohort sc
     WHERE sc.institution_id = i.institution_id
    ) AS total_student_cohorts,

    (SELECT AVG(eo.median_earnings)
     FROM earnings_outcome eo
     JOIN student_cohort sc
       ON eo.cohort_id = sc.cohort_id
     WHERE sc.institution_id = i.institution_id
    ) AS average_median_earnings,

    (SELECT AVG(d.median_debt)
     FROM debt_outcome d
     WHERE d.institution_id = i.institution_id
    ) AS average_median_debt

FROM institution i
JOIN state s
    ON i.state_id = s.state_id;
