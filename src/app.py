"""Flask application entry point for Backboard Marketplace."""

import os

from dotenv import load_dotenv
from flask import Flask, render_template, send_from_directory, jsonify, request

from src.api.apps import apps_bp
from src.backboard_client import init_assistant


load_dotenv()


def create_app() -> Flask:
    """Create and configure Flask application."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    template_dir = os.path.join(base_dir, "templates")
    static_dir = os.path.join(base_dir, "static")
    upload_dir = os.path.join(base_dir, "static", "uploads")
    
    app = Flask(__name__, template_folder=template_dir, static_folder=static_dir)
    
    app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024  # 50MB
    app.config["UPLOAD_FOLDER"] = upload_dir
    
    # Ensure upload directory exists
    os.makedirs(upload_dir, exist_ok=True)
    
    app.register_blueprint(apps_bp)
    
    # Initialize assistant on app startup (Flask 2.2+)
    with app.app_context():
        try:
            init_assistant()
        except Exception as e:
            print(f"Warning: Failed to initialize assistant: {e}")
    
    @app.route("/uploads/<path:filename>")
    def serve_upload(filename):
        """Serve uploaded media files."""
        return send_from_directory(app.config["UPLOAD_FOLDER"], filename)
    
    @app.route("/")
    def index():
        """Render marketplace homepage."""
        return render_template("index.html")
    
    @app.route("/app/<app_id>")
    def app_detail(app_id):
        """Render app detail page."""
        return render_template("app_detail.html", app_id=app_id)
    
    @app.route("/submit")
    def submit():
        """Render app submission form."""
        return render_template("submit.html")
    
    @app.route("/admin")
    def admin():
        """Render admin page."""
        return render_template("admin.html")
    
    @app.errorhandler(413)
    def request_entity_too_large(error):
        """Handle file too large error."""
        if request.path.startswith("/api/"):
            return jsonify({"error": "File too large. Maximum size is 50MB."}), 413
        return "File too large", 413
    
    @app.errorhandler(400)
    def bad_request(error):
        """Handle bad request error."""
        if request.path.startswith("/api/"):
            return jsonify({"error": "Bad request"}), 400
        return "Bad request", 400
    
    @app.errorhandler(500)
    def internal_error(error):
        """Handle internal server error."""
        if request.path.startswith("/api/"):
            return jsonify({"error": "Internal server error"}), 500
        return "Internal server error", 500
    
    return app


app = create_app()

# Initialize assistant immediately when module is imported (fallback)
try:
    init_assistant()
except Exception as e:
    print(f"Warning: Failed to initialize assistant on import: {e}")


if __name__ == "__main__":
    init_assistant()
    
    host = os.environ.get("FLASK_HOST", "0.0.0.0")
    port = int(os.environ.get("FLASK_PORT", 5001))
    debug = os.environ.get("FLASK_DEBUG", "true").lower() == "true"
    
    app.run(host=host, port=port, debug=debug)
