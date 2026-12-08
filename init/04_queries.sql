-- ============================================================
--                        QUERIES
-- ============================================================

-- Q1 Student cohorts for the 2020 school year
SELECT
    i.institution_id,
    i.name,
    sc.cohort_id
FROM institution i
JOIN student_cohort sc
    ON i.institution_id = sc.institution_id
JOIN academic_year ay
    ON sc.reporting_year_id = ay.year_id
WHERE ay.start_year = 2020;


-- Q2 Total enrollment by state
SELECT
    s.state_name,
    SUM(e.enrollment_count) AS total_enrollment
FROM state s
JOIN institution i
    ON s.state_id = i.state_id
JOIN enrollment e
    ON i.institution_id = e.institution_id
GROUP BY s.state_id, s.state_name;


-- Q3 Institutions with median debt below $30,000 in 2016
SELECT
    i.name,
    s.state_name,
    d.median_debt
FROM institution i
JOIN state s
    ON i.state_id = s.state_id
JOIN debt_outcome d
    ON i.institution_id = d.institution_id
JOIN academic_year ay
    ON d.year_id = ay.year_id
WHERE ay.start_year = 2016
  AND d.median_debt < 30000;


-- Q4 Institutions that held classes in 2000
SELECT DISTINCT
    i.name
FROM institution i
JOIN enrollment e
    ON i.institution_id = e.institution_id
JOIN academic_year ay
    ON e.year_id = ay.year_id
WHERE ay.start_year = 2000
   OR ay.end_year = 2000;


-- Q5 Institutions with the highest enrollment
SELECT
    i.name,
    s.state_name,
    SUM(e.enrollment_count) AS total_enrollment
FROM institution i
JOIN state s
    ON i.state_id = s.state_id
JOIN enrollment e
    ON i.institution_id = e.institution_id
GROUP BY
    i.institution_id,
    i.name,
    s.state_name
ORDER BY total_enrollment DESC
LIMIT 10;


-- Q6 Average completion rate of Michigan institutions
SELECT
    i.name,
    ci.average_completion_rate
FROM compare_institutions ci
JOIN institution i
    ON ci.institution_id = i.institution_id
JOIN state s
    ON i.state_id = s.state_id
WHERE s.state_code = 'MI';


-- Q7 Average tuition by state
SELECT
    s.state_name,
    AVG(t.tuition_amount) AS average_tuition
FROM state s
JOIN institution i
    ON s.state_id = i.state_id
JOIN tuition_record t
    ON i.institution_id = t.institution_id
GROUP BY
    s.state_id,
    s.state_name
ORDER BY average_tuition DESC;


-- Q8 Average completion rate by academic year
SELECT
    ay.start_year,
    ay.end_year,
    AVG(cr.completion_rate) AS average_completion_rate
FROM academic_year ay
JOIN completion_record cr
    ON ay.year_id = cr.year_id
GROUP BY ay.year_id, ay.start_year, ay.end_year
ORDER BY ay.start_year;


-- Q9 States with enrollment greater than 10,000 in 2001 
SELECT
    s.state_name,
    SUM(e.enrollment_count) AS total_enrollment
FROM state s
JOIN institution i
    ON s.state_id = i.state_id
JOIN enrollment e
    ON i.institution_id = e.institution_id
JOIN academic_year ay
    ON e.year_id = ay.year_id
WHERE ay.start_year = 2001
GROUP BY s.state_id, s.state_name
HAVING SUM(e.enrollment_count) > 10000;


-- Q10 States with above-average completion rates
SELECT
    s.state_name,
    cr.completion_rate
FROM state s
JOIN institution i
    ON s.state_id = i.state_id
JOIN completion_record cr
    ON i.institution_id = cr.institution_id
WHERE cr.completion_rate > (
    SELECT AVG(completion_rate)
    FROM completion_record
);
