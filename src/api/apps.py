"""API endpoints for app submission and retrieval."""

import uuid

from flask import Blueprint, request, jsonify

from src.memory_service import get_memory_service
from src.storage import get_storage
from src.tag_generator import generate_tags
from src.validators import validate_and_fetch_metadata, validate_media_url, ValidationError


apps_bp = Blueprint("apps", __name__, url_prefix="/api/apps")

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}
ALLOWED_VIDEO_TYPES = {"video/mp4", "video/webm", "video/quicktime"}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB


def get_app_media_url(app, storage):
    """Get the appropriate media URL for an app (external or storage)."""
    if app.media_url_external:
        return app.media_url_external
    elif app.media_filename:
        return storage.get_url(app.media_filename)
    return None


@apps_bp.route("", methods=["POST"])
def submit_app():
    """Submit a new app to the marketplace."""
    source_url = request.form.get("source_url")
    description = request.form.get("description")
    author_name = request.form.get("author_name")
    author_email = request.form.get("author_email")
    media_file = request.files.get("media")
    media_url_input = request.form.get("media_url")

    if not source_url:
        return jsonify({"error": "source_url is required"}), 400
    if not description:
        return jsonify({"error": "description is required"}), 400
    if not media_file and not media_url_input:
        return jsonify({"error": "Either media file or media_url is required"}), 400

    try:
        source_type, source_metadata = validate_and_fetch_metadata(source_url)
    except ValidationError as e:
        return jsonify({"error": str(e)}), 400

    # Handle media - either file upload or URL
    media_type = None
    media_filename = None
    media_url_external = None
    media_provider = None
    storage = get_storage()

    if media_url_input:
        # Validate and process external media URL
        try:
            media_info = validate_media_url(media_url_input)
            media_type = media_info.media_type
            media_url_external = media_info.embed_url
            media_provider = media_info.provider
        except ValidationError as e:
            return jsonify({"error": str(e)}), 400
    elif media_file:
        # Process uploaded file
        content_type = media_file.content_type
        if content_type in ALLOWED_IMAGE_TYPES:
            media_type = "image"
        elif content_type in ALLOWED_VIDEO_TYPES:
            media_type = "video"
        else:
            return jsonify({"error": f"Unsupported media type: {content_type}"}), 400

        temp_app_id = uuid.uuid4().hex
        file_data = media_file.read()
        media_filename = storage.save(file_data, media_file.filename, temp_app_id)

    title = source_metadata.get("name") or source_metadata.get("full_name", "Untitled")

    tags = generate_tags(
        title=title,
        description=description,
        source_type=source_type,
        source_metadata=source_metadata,
    )

    memory_service = get_memory_service()

    try:
        app = memory_service.create_app(
            title=title,
            description=description,
            source_type=source_type,
            source_url=source_url,
            source_metadata=source_metadata,
            media_type=media_type,
            media_filename=media_filename,
            media_url_external=media_url_external,
            media_provider=media_provider,
            tags=tags,
            author_name=author_name,
            author_email=author_email,
        )
    except Exception as e:
        if media_filename:
            storage.delete(media_filename)
        return jsonify({"error": f"Failed to create app: {str(e)}"}), 500

    return jsonify({
        "id": app.id,
        "title": app.title,
        "source_type": app.source_type,
        "tags": app.tags,
        "media_url": get_app_media_url(app, storage),
        "media_provider": app.media_provider,
    }), 201


@apps_bp.route("", methods=["GET"])
def list_apps():
    """List apps with optional filtering and search."""
    q = request.args.get("q")
    source_type = request.args.get("source_type")
    tags_param = request.args.get("tags")
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)

    tags = tags_param.split(",") if tags_param else None
    skip = (page - 1) * per_page

    memory_service = get_memory_service()
    storage = get_storage()

    apps = memory_service.list_apps(
        search=q,
        source_type=source_type,
        tags=tags,
        skip=skip,
        limit=per_page,
    )

    return jsonify({
        "apps": [
            {
                "id": app.id,
                "title": app.title,
                "description": app.description[:200] + "..." if len(app.description) > 200 else app.description,
                "source_type": app.source_type,
                "source_url": app.source_url,
                "tags": app.tags[:4],
                "media_url": get_app_media_url(app, storage),
                "media_type": app.media_type,
                "media_provider": app.media_provider,
                "author_name": app.author_name,
                "created_at": app.created_at,
            }
            for app in apps
        ],
        "page": page,
        "per_page": per_page,
    })


@apps_bp.route("/<app_id>", methods=["GET"])
def get_app(app_id: str):
    """Get app details by ID."""
    memory_service = get_memory_service()
    storage = get_storage()

    app = memory_service.get_app(app_id)
    if app is None:
        return jsonify({"error": "App not found"}), 404

    return jsonify({
        "id": app.id,
        "title": app.title,
        "description": app.description,
        "source_type": app.source_type,
        "source_url": app.source_url,
        "source_metadata": app.source_metadata,
        "tags": app.tags,
        "media_url": get_app_media_url(app, storage),
        "media_type": app.media_type,
        "media_provider": app.media_provider,
        "author_name": app.author_name,
        "author_email": app.author_email,
        "created_at": app.created_at,
        "updated_at": app.updated_at,
    })


@apps_bp.route("/tags", methods=["GET"])
def get_tags():
    """Get all available tags with counts."""
    memory_service = get_memory_service()
    tag_counts = memory_service.get_all_tags()
    
    sorted_tags = sorted(tag_counts.items(), key=lambda x: x[1], reverse=True)
    
    return jsonify({
        "tags": [{"name": name, "count": count} for name, count in sorted_tags]
    })


@apps_bp.route("/<app_id>", methods=["PUT"])
def update_app(app_id: str):
    """Update app by ID (admin endpoint)."""
    memory_service = get_memory_service()
    storage = get_storage()

    app = memory_service.get_app(app_id)
    if app is None:
        return jsonify({"error": "App not found"}), 404

    # Handle both JSON and form data
    if request.content_type and 'application/json' in request.content_type:
        data = request.get_json()
        if not data:
            return jsonify({"error": "No data provided"}), 400
    else:
        # Form data
        data = {
            "title": request.form.get("title"),
            "description": request.form.get("description"),
            "source_url": request.form.get("source_url"),
            "tags": request.form.get("tags"),
            "author_name": request.form.get("author_name"),
            "author_email": request.form.get("author_email"),
        }
        # Remove None values
        data = {k: v for k, v in data.items() if v is not None}

    allowed_fields = ["title", "description", "source_url", "tags", "author_name", "author_email"]
    updates = {k: v for k, v in data.items() if k in allowed_fields}

    if "tags" in updates and isinstance(updates["tags"], str):
        updates["tags"] = [t.strip() for t in updates["tags"].split(",") if t.strip()]

    # Handle media - either file upload or URL
    media_file = request.files.get("media")
    media_url_input = request.form.get("media_url") if not request.content_type or 'application/json' not in request.content_type else None

    if media_file or media_url_input:
        media_type = None
        media_filename = None
        media_url_external = None
        media_provider = None

        if media_url_input:
            # Validate and process external media URL
            try:
                media_info = validate_media_url(media_url_input)
                media_type = media_info.media_type
                media_url_external = media_info.embed_url
                media_provider = media_info.provider
                # Clear filename if switching to URL
                media_filename = None
            except ValidationError as e:
                return jsonify({"error": str(e)}), 400
        elif media_file:
            # Process uploaded file
            content_type = media_file.content_type
            if content_type in ALLOWED_IMAGE_TYPES:
                media_type = "image"
            elif content_type in ALLOWED_VIDEO_TYPES:
                media_type = "video"
            else:
                return jsonify({"error": f"Unsupported media type: {content_type}"}), 400

            # Delete old media file if it exists
            if app.media_filename:
                try:
                    storage.delete(app.media_filename)
                except Exception:
                    pass

            file_data = media_file.read()
            media_filename = storage.save(file_data, media_file.filename, app_id)
            # Clear external URL if switching to file upload
            media_url_external = None
            media_provider = None

        updates["media_type"] = media_type
        updates["media_filename"] = media_filename
        updates["media_url_external"] = media_url_external
        updates["media_provider"] = media_provider

    try:
        updated_app = memory_service.update_app(app_id, **updates)
        if updated_app is None:
            return jsonify({"error": "Failed to update app"}), 500
    except Exception as e:
        return jsonify({"error": f"Failed to update app: {str(e)}"}), 500

    return jsonify({
        "id": updated_app.id,
        "title": updated_app.title,
        "description": updated_app.description,
        "source_url": updated_app.source_url,
        "tags": updated_app.tags,
        "author_name": updated_app.author_name,
        "author_email": updated_app.author_email,
        "media_url": get_app_media_url(updated_app, storage),
        "media_provider": updated_app.media_provider,
        "updated_at": updated_app.updated_at,
    })


@apps_bp.route("/<app_id>", methods=["DELETE"])
def delete_app(app_id: str):
    """Delete app by ID (admin endpoint)."""
    memory_service = get_memory_service()
    storage = get_storage()

    app = memory_service.get_app(app_id)
    if app is None:
        return jsonify({"error": "App not found"}), 404

    # Only delete local files, not external URLs
    if app.media_filename:
        try:
            storage.delete(app.media_filename)
        except Exception:
            pass

    success = memory_service.delete_app(app_id)
    if not success:
        return jsonify({"error": "Failed to delete app"}), 500

    return jsonify({"success": True, "message": f"App {app_id} deleted"})
