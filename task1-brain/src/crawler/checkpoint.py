import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path


@dataclass
class CrawlCheckpoint:
    sitemap_url: str
    total_urls: int
    crawled_urls: list[str]
    failed_urls: list[str]
    started_at: str
    last_updated: str

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "CrawlCheckpoint":
        return cls(**data)


class CheckpointManager:
    def __init__(self, checkpoint_dir: Path) -> None:
        self.checkpoint_dir = checkpoint_dir
        self.checkpoint_dir.mkdir(parents=True, exist_ok=True)

    def _get_checkpoint_path(self, sitemap_url: str) -> Path:
        """Get checkpoint file path for a sitemap URL."""
        import hashlib

        # Use hash of sitemap URL as filename
        url_hash = hashlib.md5(sitemap_url.encode()).hexdigest()
        return self.checkpoint_dir / f"crawl_{url_hash}.json"

    def save(self, checkpoint: CrawlCheckpoint) -> None:
        """Save checkpoint to disk."""
        checkpoint.last_updated = datetime.now(timezone.utc).isoformat()
        path = self._get_checkpoint_path(checkpoint.sitemap_url)
        with open(path, "w") as f:
            json.dump(checkpoint.to_dict(), f, indent=2)

    def load(self, sitemap_url: str) -> CrawlCheckpoint | None:
        """Load checkpoint from disk if it exists."""
        path = self._get_checkpoint_path(sitemap_url)
        if not path.exists():
            return None

        with open(path) as f:
            data = json.load(f)
            return CrawlCheckpoint.from_dict(data)

    def delete(self, sitemap_url: str) -> None:
        """Delete checkpoint for a sitemap URL."""
        path = self._get_checkpoint_path(sitemap_url)
        if path.exists():
            path.unlink()

    def clear_all(self) -> None:
        """Clear all checkpoints."""
        for path in self.checkpoint_dir.glob("crawl_*.json"):
            path.unlink()
