# College Performance and Student Outcomes Database
PostgreSQL database for storing and analyzing college enrollment, tuition, completion rates, student debt, and graduate earnings.

The data source is the [U.S. Department of Education College Scorecard](https://catalog.data.gov/dataset/college-scorecard).

## Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/)

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/ekausch-ou/CSI-3450-Capstone-Project.git
cd CSI-3450-Capstone-Project
```

### 2. Start the application

```bash
docker compose up --build -d
```

Docker starts PostgreSQL, pgAdmin, and the Flask application. On startup, the database initialization scripts create the schema and the application inserts the U.S. states and territories.

### 3. Open the applications

| Application | URL |
|---|---|
| Web Application | <http://localhost:5000> |
| pgAdmin | <http://localhost:5050> |

## Credentials

### pgAdmin

- Email: `admin@example.com`
- Password: `CSI-3450`

### PostgreSQL

The PostgreSQL server is automatically registered in pgAdmin as **College Scorecard**.

- Database: `college_scorecard`
- User: `postgres`
- Password: `CSI-3450`

## Team

**Group B**

- Eric Kausch
- Renee Murray
- Nicholas Perron
