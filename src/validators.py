"""URL validation and metadata fetching for GitHub and PyPI projects."""

import re
from typing import Tuple, Optional

import requests
from pydantic import BaseModel


class GitHubMetadata(BaseModel):
    """Metadata fetched from GitHub API."""
    name: str
    full_name: str
    description: str | None
    stars: int
    forks: int
    language: str | None
    url: str
    owner: str


class PyPIMetadata(BaseModel):
    """Metadata fetched from PyPI API."""
    name: str
    version: str
    description: str | None
    author: str | None
    url: str
    project_url: str


class MediaUrlInfo(BaseModel):
    """Validated media URL information."""
    original_url: str
    embed_url: str
    media_type: str  # "video" or "image"
    provider: str  # "youtube", "google_drive", "direct"


class ValidationError(Exception):
    """Raised when URL validation fails."""
    pass


GITHUB_PATTERN = re.compile(
    r"^https?://github\.com/([a-zA-Z0-9_-]+)/([a-zA-Z0-9_.-]+)/?$"
)
PYPI_PATTERN = re.compile(
    r"^https?://pypi\.org/project/([a-zA-Z0-9_-]+)/?$"
)

# YouTube URL patterns
YOUTUBE_PATTERNS = [
    re.compile(r"(?:https?://)?(?:www\.)?youtube\.com/watch\?v=([a-zA-Z0-9_-]{11})"),
    re.compile(r"(?:https?://)?(?:www\.)?youtube\.com/embed/([a-zA-Z0-9_-]{11})"),
    re.compile(r"(?:https?://)?youtu\.be/([a-zA-Z0-9_-]{11})"),
    re.compile(r"(?:https?://)?(?:www\.)?youtube\.com/shorts/([a-zA-Z0-9_-]{11})"),
]

# Google Drive URL pattern
GOOGLE_DRIVE_PATTERN = re.compile(
    r"(?:https?://)?drive\.google\.com/file/d/([a-zA-Z0-9_-]+)"
)


def detect_source_type(url: str) -> str:
    """Detect if URL is GitHub or PyPI."""
    if GITHUB_PATTERN.match(url):
        return "github"
    if PYPI_PATTERN.match(url):
        return "pypi"
    raise ValidationError(f"URL must be a valid GitHub or PyPI project URL: {url}")


def validate_github_url(url: str) -> Tuple[str, str]:
    """Validate GitHub URL and extract owner/repo."""
    match = GITHUB_PATTERN.match(url)
    if not match:
        raise ValidationError(f"Invalid GitHub URL format: {url}")
    return match.group(1), match.group(2)


def validate_pypi_url(url: str) -> str:
    """Validate PyPI URL and extract package name."""
    match = PYPI_PATTERN.match(url)
    if not match:
        raise ValidationError(f"Invalid PyPI URL format: {url}")
    return match.group(1)


def fetch_github_metadata(url: str) -> GitHubMetadata:
    """Fetch repository metadata from GitHub API."""
    owner, repo = validate_github_url(url)
    api_url = f"https://api.github.com/repos/{owner}/{repo}"
    
    response = requests.get(api_url, timeout=10)
    if response.status_code == 404:
        raise ValidationError(f"GitHub repository not found: {owner}/{repo}")
    response.raise_for_status()
    
    data = response.json()
    return GitHubMetadata(
        name=data["name"],
        full_name=data["full_name"],
        description=data.get("description"),
        stars=data["stargazers_count"],
        forks=data["forks_count"],
        language=data.get("language"),
        url=data["html_url"],
        owner=data["owner"]["login"],
    )


def fetch_pypi_metadata(url: str) -> PyPIMetadata:
    """Fetch package metadata from PyPI API."""
    package_name = validate_pypi_url(url)
    api_url = f"https://pypi.org/pypi/{package_name}/json"
    
    response = requests.get(api_url, timeout=10)
    if response.status_code == 404:
        raise ValidationError(f"PyPI package not found: {package_name}")
    response.raise_for_status()
    
    data = response.json()
    info = data["info"]
    return PyPIMetadata(
        name=info["name"],
        version=info["version"],
        description=info.get("summary"),
        author=info.get("author"),
        url=url,
        project_url=info.get("project_url") or info.get("home_page") or url,
    )


def validate_and_fetch_metadata(url: str) -> Tuple[str, dict]:
    """Validate URL and fetch metadata, returns (source_type, metadata_dict)."""
    source_type = detect_source_type(url)
    
    if source_type == "github":
        metadata = fetch_github_metadata(url)
    else:
        metadata = fetch_pypi_metadata(url)
    
    return source_type, metadata.model_dump()


def extract_youtube_id(url: str) -> Optional[str]:
    """Extract YouTube video ID from various URL formats."""
    for pattern in YOUTUBE_PATTERNS:
        match = pattern.search(url)
        if match:
            return match.group(1)
    return None


def extract_google_drive_id(url: str) -> Optional[str]:
    """Extract Google Drive file ID from URL."""
    match = GOOGLE_DRIVE_PATTERN.search(url)
    if match:
        return match.group(1)
    return None


def validate_media_url(url: str) -> MediaUrlInfo:
    """
    Validate and transform a media URL for embedding.
    
    Supports:
    - YouTube videos (various URL formats)
    - Google Drive files (videos/images)
    - Direct media URLs (images/videos with valid extensions)
    
    Returns MediaUrlInfo with embed URL and media type.
    Raises ValidationError if URL is invalid or unsupported.
    """
    url = url.strip()
    
    if not url:
        raise ValidationError("Media URL is required")
    
    # Check YouTube
    youtube_id = extract_youtube_id(url)
    if youtube_id:
        embed_url = f"https://www.youtube.com/embed/{youtube_id}"
        # Verify the video exists by checking oembed API
        try:
            response = requests.get(
                f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={youtube_id}&format=json",
                timeout=10
            )
            if response.status_code != 200:
                raise ValidationError(f"YouTube video not found or not accessible: {youtube_id}")
        except requests.RequestException as e:
            raise ValidationError(f"Failed to validate YouTube video: {str(e)}")
        
        return MediaUrlInfo(
            original_url=url,
            embed_url=embed_url,
            media_type="video",
            provider="youtube"
        )
    
    # Check Google Drive
    drive_id = extract_google_drive_id(url)
    if drive_id:
        # Google Drive preview URL for embedding
        embed_url = f"https://drive.google.com/file/d/{drive_id}/preview"
        
        # We can't easily validate Google Drive files without OAuth,
        # but we return the embed URL which will show an error if invalid
        return MediaUrlInfo(
            original_url=url,
            embed_url=embed_url,
            media_type="video",  # Assume video for Google Drive, could be detected
            provider="google_drive"
        )
    
    # Check direct media URL
    direct_video_extensions = {'.mp4', '.webm', '.mov', '.avi', '.mkv'}
    direct_image_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg'}
    
    url_lower = url.lower()
    # Remove query params for extension check
    url_path = url_lower.split('?')[0]
    
    for ext in direct_video_extensions:
        if url_path.endswith(ext):
            # Try to validate the URL is accessible
            try:
                response = requests.head(url, timeout=10, allow_redirects=True)
                if response.status_code >= 400:
                    raise ValidationError(f"Media URL is not accessible: {response.status_code}")
            except requests.RequestException as e:
                raise ValidationError(f"Failed to validate media URL: {str(e)}")
            
            return MediaUrlInfo(
                original_url=url,
                embed_url=url,
                media_type="video",
                provider="direct"
            )
    
    for ext in direct_image_extensions:
        if url_path.endswith(ext):
            try:
                response = requests.head(url, timeout=10, allow_redirects=True)
                if response.status_code >= 400:
                    raise ValidationError(f"Media URL is not accessible: {response.status_code}")
            except requests.RequestException as e:
                raise ValidationError(f"Failed to validate media URL: {str(e)}")
            
            return MediaUrlInfo(
                original_url=url,
                embed_url=url,
                media_type="image",
                provider="direct"
            )
    
    raise ValidationError(
        "Unsupported media URL. Supported formats: YouTube links, Google Drive links, "
        "or direct URLs to images (jpg, png, gif, webp) or videos (mp4, webm, mov)"
    )
