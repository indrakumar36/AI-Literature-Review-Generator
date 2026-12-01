"""Flask Web Application for AI Literature Review Generator (AI-PR-010)."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from flask import Flask, jsonify, render_template, request, send_from_directory
from werkzeug.utils import secure_filename

from config import Config
from modules.pipeline import (
    clear_workspace_state,
    export_current_review,
    get_progress,
    get_public_state,
    process_uploaded_pdfs,
    regenerate_review_only,
    remove_paper_from_workspace,
)


def create_app() -> Flask:
    """Application factory creating and configuring the Flask instance."""
    Config.ensure_directories()
    app = Flask(__name__)
    app.config.from_object(Config)

    def _allowed_file(filename: str) -> bool:
        return "." in filename and filename.rsplit(".", 1)[1].lower() in Config.ALLOWED_EXTENSIONS

    @app.context_processor
    def inject_globals():
        return {
            "app_name": Config.APP_NAME,
            "task_id": Config.TASK_ID,
            "organization": Config.ORGANIZATION,
            "version": Config.VERSION,
        }

    # -------------------- Page Routes (9 Required Pages) --------------------

    @app.route("/")
    def dashboard_page():
        return render_template("dashboard.html", active_page="dashboard")

    @app.route("/upload")
    def upload_page():
        return render_template("upload.html", active_page="upload")

    @app.route("/papers")
    def papers_page():
        return render_template("papers.html", active_page="papers")

    @app.route("/themes")
    def themes_page():
        return render_template("themes.html", active_page="themes")

    @app.route("/citations")
    def citations_page():
        return render_template("citations.html", active_page="citations")

    @app.route("/gaps")
    def gaps_page():
        return render_template("gaps.html", active_page="gaps")

    @app.route("/review")
    def review_page():
        return render_template("review.html", active_page="review")

    @app.route("/reports")
    def reports_page():
        return render_template("reports.html", active_page="reports")

    @app.route("/about")
    def about_page():
        return render_template("about.html", active_page="about")

    # -------------------- REST API Endpoints --------------------

    @app.route("/api/state", methods=["GET"])
    def api_state():
        return jsonify(get_public_state())

    @app.route("/api/progress", methods=["GET"])
    def api_progress():
        return jsonify(get_progress())

    @app.route("/api/upload", methods=["POST"])
    def api_upload():
        files = request.files.getlist("files")
        if not files or all(not f.filename for f in files):
            return jsonify({"error": "No PDF files were provided in the upload request."}), 400

        if len(files) > Config.MAX_FILES_PER_UPLOAD:
            return jsonify({"error": f"Maximum {Config.MAX_FILES_PER_UPLOAD} files allowed per batch."}), 400

        custom_title = request.form.get("custom_title", "")
        research_focus = request.form.get("research_focus", "")
        citation_style = request.form.get("citation_style", "APA")
        use_external_llm = request.form.get("use_external_llm", "false").lower() == "true"

        saved_entries: list[tuple[Path, str]] = []
        rejected: list[dict[str, str]] = []

        for f in files:
            orig_name = f.filename or "unnamed.pdf"
            if not _allowed_file(orig_name):
                rejected.append({"filename": orig_name, "error": "Invalid file extension. Only .pdf files are accepted."})
                continue
            safe_name = secure_filename(orig_name) or "paper.pdf"
            unique_name = f"{uuid4().hex[:8]}_{safe_name}"
            dest_path = Config.UPLOAD_FOLDER / unique_name
            f.save(str(dest_path))
            saved_entries.append((dest_path, orig_name))

        if not saved_entries:
            return jsonify({"error": "All uploaded files were rejected.", "failed": rejected}), 400

        result = process_uploaded_pdfs(
            saved_entries,
            custom_title=custom_title,
            research_focus=research_focus,
            citation_style=citation_style,
            use_external_llm=use_external_llm,
        )
        result["failed"] = rejected + result.get("failed", [])
        return jsonify(result), 200

    @app.route("/api/papers/<paper_id>", methods=["DELETE"])
    def api_delete_paper(paper_id: str):
        res = remove_paper_from_workspace(paper_id)
        if not res.get("deleted"):
            return jsonify(res), 404
        return jsonify(res), 200

    @app.route("/api/clear", methods=["POST"])
    def api_clear():
        state = clear_workspace_state()
        return jsonify({"status": "cleared", "state": state}), 200

    @app.route("/api/review/generate", methods=["POST"])
    def api_generate_review():
        payload = request.get_json(silent=True) or {}
        res = regenerate_review_only(
            custom_title=payload.get("custom_title", ""),
            research_focus=payload.get("research_focus", ""),
            citation_style=payload.get("citation_style", "APA"),
            use_external_llm=bool(payload.get("use_external_llm", False)),
        )
        status_code = 200 if res.get("status") == "success" else 400
        return jsonify(res), status_code

    @app.route("/api/export", methods=["POST"])
    def api_export():
        res = export_current_review()
        status_code = 200 if res.get("status") == "success" else 400
        return jsonify(res), status_code

    @app.route("/api/download/<path:filename>", methods=["GET"])
    def api_download(filename: str):
        safe = Path(filename).name
        target = Config.OUTPUT_FOLDER / safe
        if not target.exists() or not target.is_file():
            return jsonify({"error": "Requested report file was not found."}), 404
        return send_from_directory(str(Config.OUTPUT_FOLDER), safe, as_attachment=True)

    @app.errorhandler(413)
    def handle_too_large(_err):
        return jsonify({"error": "Upload exceeds maximum allowed payload size (50 MB)."}), 413

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
