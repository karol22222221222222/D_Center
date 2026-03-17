import os
import uuid
import psycopg2
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from datetime import datetime

UPLOAD_FOLDER = "/app/uploads"

app = Flask(__name__)
CORS(app)

DB_CONFIG = {
    "host": os.getenv("POSTGRES_HOST"),
    "database": os.getenv("POSTGRES_DB"),
    "user": os.getenv("POSTGRES_USER"),
    "password": os.getenv("POSTGRES_PASSWORD"),
}

def get_db_connection():
    return psycopg2.connect(**DB_CONFIG)

@app.route("/health")
def health():
    return jsonify({"status": "ok"})

@app.route("/api/files", methods=["GET"])
def list_files():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, original_filename, file_size, file_type, upload_date, description FROM files")
    rows = cur.fetchall()
    cur.close()
    conn.close()

    files = []
    for r in rows:
        files.append({
            "id": r[0],
            "filename": r[1],
            "size": r[2],
            "type": r[3],
            "date": r[4],
            "description": r[5],
        })
    return jsonify(files)

@app.route("/api/upload", methods=["POST"])
def upload_file():
    file = request.files.get("file")
    description = request.form.get("description", "")

    if not file:
        return jsonify({"error": "No file provided"}), 400

    ext = os.path.splitext(file.filename)[1]
    new_name = f"{uuid.uuid4()}{ext}"
    path = os.path.join(UPLOAD_FOLDER, new_name)
    file.save(path)

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO files (filename, original_filename, file_size, file_type, upload_date, description)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (
            new_name,
            file.filename,
            os.path.getsize(path),
            file.mimetype,
            datetime.now(),
            description,
        ),
    )
    conn.commit()
    cur.close()
    conn.close()

    return jsonify({"message": "File uploaded successfully"})

@app.route("/api/download/<id>")
def download_file(id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT filename, original_filename FROM files WHERE id=%s", (id,))
    row = cur.fetchone()
    cur.close()
    conn.close()

    if not row:
        return jsonify({"error": "File not found"}), 404

    return send_from_directory(UPLOAD_FOLDER, row[0], as_attachment=True, download_name=row[1])

@app.route("/api/files/<id>", methods=["DELETE"])
def delete_file(id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT filename FROM files WHERE id=%s", (id,))
    row = cur.fetchone()

    if not row:
        return jsonify({"error": "File not found"}), 404

    os.remove(os.path.join(UPLOAD_FOLDER, row[0]))
    cur.execute("DELETE FROM files WHERE id=%s", (id,))
    conn.commit()
    cur.close()
    conn.close()

    return jsonify({"message": "File deleted"})
