# College Performance and Student Outcomes Database

PostgreSQL database for storing and analyzing college enrollment, tuition, completion rates, student debt, and graduate earnings.

## Getting Started

### Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/)

### 1. Clone the repository

```bash
git clone https://github.com/ekausch-ou/CSI-3450-Capstone-Project.git
cd CSI-3450-Capstone-Project
```

### 2. Start Docker containers

```bash
docker compose up -d
```

### 3. Access pgAdmin

Open [http://localhost:5050](http://localhost:5050).

Login credentials:

- **Email:** ekausch@oakland.edu
- **Password:** CSI-3450

The PostgreSQL server is automatically registered as **College Scorecard**, password is the same.

### 4. Access the Flask app

Open [http://localhost:5000](http://localhost:5000).

## Database Overview

The database consists of the following relational tables:

| Table | Description |
|---|---|
| `state` | U.S. state information |
| `institution` | College and University information |
| `academic_year` | Academic reporting periods |
| `enrollment` | Historical enrollment counts |
| `tuition_record` | Tuition by institution, year, and residency |
| `completion_record` | Institutional completion rates |
| `student_cohort` | Student cohorts associated with institutions |
| `earnings_outcome` | Post-graduation median earnings |
| `debt_outcome` | Median student debt |
