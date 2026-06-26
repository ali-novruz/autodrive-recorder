"""Tests for StateStore — no Google credentials required."""
import tempfile
from pathlib import Path

import pytest

from src.core.state_store import StateStore


@pytest.fixture
def store(tmp_path):
    return StateStore(tmp_path / "test.db")


def test_add_and_get_pending(store):
    store.add_upload("/fake/video.mp4", 1024)
    pending = store.get_pending()
    assert len(pending) == 1
    assert pending[0]["file_path"] == "/fake/video.mp4"
    assert pending[0]["status"] == "PENDING"


def test_duplicate_add_is_ignored(store):
    store.add_upload("/fake/video.mp4", 1024)
    store.add_upload("/fake/video.mp4", 1024)
    assert len(store.get_pending()) == 1


def test_update_status_to_uploaded(store):
    store.add_upload("/fake/video.mp4", 1024)
    store.update_status("/fake/video.mp4", "UPLOADED", drive_id="abc123")
    assert len(store.get_pending()) == 0
    history = store.get_history()
    assert history[0]["status"] == "UPLOADED"
    assert history[0]["drive_file_id"] == "abc123"


def test_reset_uploading_to_pending(store):
    store.add_upload("/fake/a.mp4", 100)
    store.update_status("/fake/a.mp4", "UPLOADING")
    assert len(store.get_pending()) == 0  # UPLOADING not in get_pending

    store.reset_uploading_to_pending()
    assert len(store.get_pending()) == 1


def test_resumable_uri_round_trip(store):
    store.add_upload("/fake/big.mp4", 9_000_000)
    store.update_status("/fake/big.mp4", "UPLOADING", resumable_uri="https://example.com/upload/session123")
    uri = store.get_resumable_uri("/fake/big.mp4")
    assert uri == "https://example.com/upload/session123"

    store.clear_resumable_uri("/fake/big.mp4")
    assert store.get_resumable_uri("/fake/big.mp4") is None


def test_increment_attempts(store):
    store.add_upload("/fake/video.mp4", 512)
    store.increment_attempts("/fake/video.mp4")
    store.increment_attempts("/fake/video.mp4")
    history = store.get_history()
    assert history[0]["attempts"] == 2
