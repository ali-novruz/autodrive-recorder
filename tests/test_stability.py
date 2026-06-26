"""Tests for StabilityWorker logic — no file I/O or Qt event loop required."""
import time
from unittest.mock import MagicMock, patch


def _make_config(stability_window: int = 2):
    cfg = MagicMock()
    cfg.get.return_value = stability_window
    return cfg


def test_add_candidate_is_thread_safe():
    """add_candidate from multiple threads must not corrupt the dict."""
    import threading
    from src.core.stability import StabilityWorker

    worker = StabilityWorker(_make_config())
    errors = []

    def add(path):
        try:
            worker.add_candidate(path)
        except Exception as e:
            errors.append(e)

    threads = [threading.Thread(target=add, args=(f"/fake/{i}.mp4",)) for i in range(50)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors
    assert len(worker._candidates) == 50


def test_is_file_free_returns_false_for_missing_file():
    from src.core.stability import StabilityWorker

    assert StabilityWorker._is_file_free("/definitely/does/not/exist/file.mp4") is False


def test_candidate_removed_when_file_disappears(tmp_path):
    from src.core.stability import StabilityWorker

    ghost = str(tmp_path / "ghost.mp4")
    worker = StabilityWorker(_make_config())
    worker.add_candidate(ghost)
    assert ghost in worker._candidates

    # _check should remove it because the file doesn't exist
    worker._check(ghost, stability_window=2)
    assert ghost not in worker._candidates
