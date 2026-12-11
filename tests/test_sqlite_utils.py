import math
import sqlite3

import pytest

from core.sqlite_utils import enable_wal


def test_enable_wal_establishes_and_reports_persistent_wal_mode(tmp_path):
    path = tmp_path / "shared.sqlite3"
    db = sqlite3.connect(path, timeout=1, isolation_level=None)
    try:
        enable_wal(db)
        row = db.execute("PRAGMA journal_mode").fetchone()
        assert row == ("wal",)
    finally:
        db.close()

    reopened = sqlite3.connect(path, timeout=1, isolation_level=None)
    try:
        assert reopened.execute("PRAGMA journal_mode").fetchone() == ("wal",)
    finally:
        reopened.close()


@pytest.mark.parametrize("timeout", [0, -1, True, "1", None, math.nan, math.inf])
def test_enable_wal_rejects_invalid_timeout(tmp_path, timeout):
    db = sqlite3.connect(tmp_path / "invalid-timeout.sqlite3")
    try:
        with pytest.raises(ValueError, match="sqlite_wal_timeout_must_be_positive"):
            enable_wal(db, timeout_seconds=timeout)
    finally:
        db.close()


def test_enable_wal_rejects_non_connection():
    with pytest.raises(TypeError, match="sqlite_connection_required"):
        enable_wal(object())


def test_enable_wal_rejects_timeout_integer_that_overflows_float(tmp_path):
    db = sqlite3.connect(tmp_path / "overflow-timeout.sqlite3")
    try:
        with pytest.raises(ValueError, match="sqlite_wal_timeout_must_be_positive"):
            enable_wal(db, timeout_seconds=1 << 20000)
    finally:
        db.close()
