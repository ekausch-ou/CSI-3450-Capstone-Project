
import tempfile
import import_states
import importer

from pathlib import Path
from flask import Flask, render_template, request
from werkzeug.utils import secure_filename

from const import DB_CONFIG

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 4 * 1024**3

# --------------------------------------------------
# PAGE ROUTES
# --------------------------------------------------
def render_home(result=None):
    counts = importer.table_counts()

    db_label = (
        f"{DB_CONFIG.get('host')}:{DB_CONFIG.get('port')} "
        f"/ {DB_CONFIG.get('dbname')}"
    )

    return render_template(
        "index.html",
        counts=counts,
        result=result,
        db_label=db_label
    )

@app.get("/")
def index():
    return render_home()

@app.get("/dashboard")
def dashboard():
    return render_template("dashboard.html")


@app.get("/schema")
def schema():
    path = Path(__file__).resolve().parent.parent / "init" / "tables.sql"
    sql = path.read_text(encoding="utf-8")

    return render_template("schema.html", sql=sql)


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

    return render_template("code.html", code_files=code_files)


# --------------------------------------------------
# IMPORT ROUTE
# --------------------------------------------------

@app.post("/import")
def import_data():
    files = [f for f in request.files.getlist("files") if f.filename]
    truncate = request.form.get("truncate") == "on"

    if not files:
        raise importer.ImportProblem("Select at least one file.")

    with tempfile.TemporaryDirectory() as temp_folder:
        paths = []

        for file in files:
            filename = secure_filename(file.filename)

            path = Path(temp_folder) / filename
            file.save(path)
            paths.append(path)

        importer.import_scorecard(paths=paths, truncate=truncate)

    return render_home({
        "ok": True,
        "title": "Import complete."
    })


# --------------------------------------------------
# START APPLICATION
# --------------------------------------------------

if __name__ == "__main__":
    import_states.import_states() #run the initial import of the states
    app.run(host="127.0.0.1", port=5000, debug=False)
