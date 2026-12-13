import hashlib


def compute_content_hash(content: str) -> str:
    """Compute a SHA256 hash of content."""
    return hashlib.sha256(content.encode()).hexdigest()
