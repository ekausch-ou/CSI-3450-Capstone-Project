import os
import tempfile
import importer

from pathlib import Path
from flask import Flask, flash, redirect, render_template, request, url_for
from werkzeug.utils import secure_filename

from const import DB_CONFIG


app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 4 * 1024**3
app.config["SECRET_KEY"] = 'os.environ["SECRET_KEY"]'

PGADMIN_HOST = os.getenv("PGADMIN_HOST", "https://pgadmin.erickausch.com")

@app.context_processor
def inject_db_label():
    return {
        "db_label": (
            f"{DB_CONFIG.get('host')}:{DB_CONFIG.get('port')} "
            f"/ {DB_CONFIG.get('dbname')}"
        )
    }

# --------------------------------------------------
# PAGE ROUTES
# --------------------------------------------------

@app.get("/database")
def database():
    return render_template(
        "database.html",
        pgadmin_host= PGADMIN_HOST,
        pgadmin_email="admin@example.com",
        pgadmin_password=DB_CONFIG["password"],
        postgres_user=DB_CONFIG["user"],
        postgres_password=DB_CONFIG["password"]
    )

@app.get("/importer")
def importer_page():
    counts = importer.table_counts()

    db_label = (
        f"{DB_CONFIG.get('host')}:{DB_CONFIG.get('port')} "
        f"/ {DB_CONFIG.get('dbname')}"
    )

    return render_template(
        "importer.html",
        counts=counts
        )


@app.get("/")
@app.get("/dashboard")
def dashboard():
    return render_template("dashboard.html")


@app.get("/schema")
def schema():
    init_directory = Path(__file__).resolve().parent.parent / "init"
    filenames = ["01_tables.sql", "02_indexes.sql", "03_views.sql", "04_queries.sql"]
    sql_files = []

    for filename in filenames:
        path = init_directory / filename
        if path.is_file():
            sql_files.append({
                "name": filename,
                "content": path.read_text(encoding="utf-8")
            })

    selected_file = request.args.get("s", "")
    if selected_file not in {file["name"] for file in sql_files}:
        selected_file = ""

    return render_template("schema.html", sql_files=sql_files, selected_file=selected_file)


@app.get("/code")
def code():
    filenames = [
        "import_states.py",
        "importer.py",
        "const.py"
    ]

    code_files = []

    for filename in filenames:
        path = Path(__file__).resolve().parent / filename

        code_files.append({
            "name": filename,
            "content": path.read_text(encoding="utf-8")
        })

    selected_file = request.args.get("s", "")
    if selected_file not in {file["name"] for file in code_files}:
        selected_file = ""

    return render_template("code.html", code_files=code_files, selected_file=selected_file)


# --------------------------------------------------
# IMPORT ROUTE
# --------------------------------------------------

@app.post("/import")
def import_data():
    files = [f for f in request.files.getlist("files") if f.filename]
    truncate = request.form.get("truncate") == "on"

    if not files:
        flash("Select at least one file.", "warning")
        return redirect(url_for("importer_page"))

    with tempfile.TemporaryDirectory() as temp_folder:
        paths = []

        for file in files:
            filename = secure_filename(file.filename)

            path = Path(temp_folder) / filename
            file.save(path)
            paths.append(path)

        importer.import_scorecard(paths=paths, truncate=truncate)

    flash("Import complete.", "success")
    return redirect(url_for("importer_page"), code=303)


# --------------------------------------------------
# START APPLICATION
# --------------------------------------------------

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
