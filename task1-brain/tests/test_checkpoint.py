import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from crawler.checkpoint import CrawlCheckpoint, CheckpointManager


def test_checkpoint_save_and_load():
    """Test saving and loading a checkpoint."""
    with tempfile.TemporaryDirectory() as tmpdir:
        manager = CheckpointManager(Path(tmpdir))

        checkpoint = CrawlCheckpoint(
            sitemap_url="https://example.com/sitemap.xml",
            total_urls=100,
            crawled_urls=["url1", "url2"],
            failed_urls=["url3"],
            started_at="2024-01-01T00:00:00",
            last_updated="2024-01-01T01:00:00",
        )

        manager.save(checkpoint)

        loaded = manager.load("https://example.com/sitemap.xml")

        assert loaded is not None
        assert loaded.sitemap_url == checkpoint.sitemap_url
        assert loaded.total_urls == checkpoint.total_urls
        assert loaded.crawled_urls == checkpoint.crawled_urls
        assert loaded.failed_urls == checkpoint.failed_urls


def test_checkpoint_load_nonexistent():
    """Test loading a non-existent checkpoint returns None."""
    with tempfile.TemporaryDirectory() as tmpdir:
        manager = CheckpointManager(Path(tmpdir))
        loaded = manager.load("https://example.com/nonexistent.xml")
        assert loaded is None


def test_checkpoint_delete():
    """Test deleting a checkpoint."""
    with tempfile.TemporaryDirectory() as tmpdir:
        manager = CheckpointManager(Path(tmpdir))

        checkpoint = CrawlCheckpoint(
            sitemap_url="https://example.com/sitemap.xml",
            total_urls=100,
            crawled_urls=[],
            failed_urls=[],
            started_at="2024-01-01T00:00:00",
            last_updated="2024-01-01T01:00:00",
        )

        manager.save(checkpoint)
        assert manager.load("https://example.com/sitemap.xml") is not None

        manager.delete("https://example.com/sitemap.xml")
        assert manager.load("https://example.com/sitemap.xml") is None


def test_checkpoint_clear_all():
    """Test clearing all checkpoints."""
    with tempfile.TemporaryDirectory() as tmpdir:
        manager = CheckpointManager(Path(tmpdir))

        checkpoint1 = CrawlCheckpoint(
            sitemap_url="https://example.com/sitemap1.xml",
            total_urls=100,
            crawled_urls=[],
            failed_urls=[],
            started_at="2024-01-01T00:00:00",
            last_updated="2024-01-01T01:00:00",
        )

        checkpoint2 = CrawlCheckpoint(
            sitemap_url="https://example.com/sitemap2.xml",
            total_urls=200,
            crawled_urls=[],
            failed_urls=[],
            started_at="2024-01-01T00:00:00",
            last_updated="2024-01-01T01:00:00",
        )

        manager.save(checkpoint1)
        manager.save(checkpoint2)

        manager.clear_all()

        assert manager.load("https://example.com/sitemap1.xml") is None
        assert manager.load("https://example.com/sitemap2.xml") is None
