import sqlite3

import pytest

from core.key_lifecycle import KeyLifecycle, KeyState


def test_key_rotation_and_revocation_are_monotonic():
    lifecycle = KeyLifecycle()
    assert lifecycle.register("prod") == lifecycle.snapshot()[0]
    assert lifecycle.rotate("prod") == lifecycle.snapshot()[0]
    assert lifecycle.require_active("prod").version == 2
    assert lifecycle.retire("prod").state is KeyState.RETIRING
    with pytest.raises(PermissionError, match="key_not_active"):
        lifecycle.require_active("prod")
    lifecycle.revoke("prod")
    with pytest.raises(PermissionError, match="revoked_key_cannot_rotate"):
        lifecycle.rotate("prod")


def test_rotation_preserves_prior_key_version_as_retiring():
    lifecycle = KeyLifecycle()
    first = lifecycle.register("storage")
    second = lifecycle.rotate("storage")
    assert first.version == 1 and second.version == 2
    assert lifecycle.get_version("storage", 1).state is KeyState.RETIRING
    assert lifecycle.get_version("storage", 2).state is KeyState.ACTIVE
    assert lifecycle.snapshot() == (second,)
    assert len(lifecycle.history()) == 2


def test_revocation_updates_current_version_history_without_erasing_older_versions():
    lifecycle = KeyLifecycle()
    lifecycle.register("journal")
    lifecycle.rotate("journal")
    revoked = lifecycle.revoke("journal")
    assert revoked.version == 2
    assert lifecycle.get_version("journal", 1).state is KeyState.RETIRING
    assert lifecycle.get_version("journal", 2).state is KeyState.REVOKED
    with pytest.raises(PermissionError, match="key_not_active"):
        lifecycle.require_active("journal")


@pytest.mark.parametrize("operation", ["register", "rotate", "retire", "revoke", "require_active", "get_version"])
def test_key_lifecycle_rejects_hostile_key_id_subclasses(operation):
    class HostileString(str):
        def strip(self, *args, **kwargs):
            raise AssertionError("untrusted_string_method_called")

    lifecycle = KeyLifecycle()
    if operation != "register":
        lifecycle.register("prod")
    with pytest.raises(ValueError, match="invalid_key_id"):
        if operation == "register":
            lifecycle.register(HostileString("prod"))
        elif operation == "get_version":
            lifecycle.get_version(HostileString("prod"), 1)
        else:
            getattr(lifecycle, operation)(HostileString("prod"))


@pytest.mark.parametrize("version", [True, 1.0, 0, -1])
def test_key_lifecycle_register_requires_positive_exact_integer_version(version):
    lifecycle = KeyLifecycle()
    with pytest.raises(ValueError, match="invalid_key_version"):
        lifecycle.register("prod", version=version)



def test_sqlite_key_lifecycle_persists_rotation_history_across_restart(tmp_path):
    path = str(tmp_path / "key-lifecycle.sqlite3")
    first = KeyLifecycle(sqlite_path=path)
    first.register("storage")
    rotated = first.rotate("storage")
    assert rotated.version == 2
    first.close()

    reopened = KeyLifecycle(sqlite_path=path)
    assert reopened.require_active("storage") == rotated
    assert reopened.get_version("storage", 1).state is KeyState.RETIRING
    assert reopened.get_version("storage", 2).state is KeyState.ACTIVE
    assert len(reopened.history()) == 2
    reopened.close()


def test_sqlite_key_lifecycle_revocation_is_visible_across_instances(tmp_path):
    path = str(tmp_path / "key-lifecycle.sqlite3")
    first = KeyLifecycle(sqlite_path=path)
    first.register("journal")
    second = KeyLifecycle(sqlite_path=path)
    revoked = second.revoke("journal")
    assert revoked.state is KeyState.REVOKED
    with pytest.raises(PermissionError, match="key_not_active"):
        first.require_active("journal")
    assert first.snapshot()[0].state is KeyState.REVOKED
    first.close()
    second.close()



def test_active_key_guard_serializes_cross_instance_retirement(tmp_path):
    from concurrent.futures import ThreadPoolExecutor, TimeoutError
    from threading import Event

    path = str(tmp_path / "key-write-fence.sqlite3")
    writer = KeyLifecycle(sqlite_path=path)
    writer.register("memory")
    revoker = KeyLifecycle(sqlite_path=path)
    started = Event()

    def retire():
        started.set()
        return revoker.retire("memory")

    with ThreadPoolExecutor(max_workers=1) as pool:
        with writer.active_key_guard("memory") as record:
            assert record.state is KeyState.ACTIVE
            future = pool.submit(retire)
            assert started.wait(timeout=2)
            with pytest.raises(TimeoutError):
                future.result(timeout=0.1)
        retired = future.result(timeout=2)

    assert retired.state is KeyState.RETIRING
    with pytest.raises(PermissionError, match="key_not_active"):
        writer.require_active("memory")
    writer.close()
    revoker.close()


def test_sqlite_key_lifecycle_serializes_concurrent_rotation(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    path = str(tmp_path / "key-lifecycle.sqlite3")
    first = KeyLifecycle(sqlite_path=path)
    first.register("provider")
    second = KeyLifecycle(sqlite_path=path)

    with ThreadPoolExecutor(max_workers=2) as pool:
        records = list(pool.map(lambda lifecycle: lifecycle.rotate("provider"), (first, second)))

    assert sorted(record.version for record in records) == [2, 3]
    assert first.require_active("provider").version == 3
    assert [record.version for record in first.history()] == [1, 2, 3]
    first.close()
    second.close()


def test_sqlite_key_revoke_wins_over_concurrent_rotation_across_instances(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    path = str(tmp_path / "key-revoke-rotate-race.sqlite3")
    first = KeyLifecycle(sqlite_path=path)
    first.register("signing")
    second = KeyLifecycle(sqlite_path=path)

    def rotate():
        try:
            return first.rotate("signing")
        except PermissionError as exc:
            return exc

    def revoke():
        return second.revoke("signing")

    with ThreadPoolExecutor(max_workers=2) as pool:
        rotated, revoked = list(pool.map(lambda fn: fn(), (rotate, revoke)))

    assert revoked.state is KeyState.REVOKED
    current = first.snapshot()[0]
    assert current.state is KeyState.REVOKED
    assert current.version in {1, 2}
    if current.version == 2:
        assert first.get_version("signing", 1).state is KeyState.RETIRING
        assert isinstance(rotated, object) and not isinstance(rotated, PermissionError)
    else:
        assert isinstance(rotated, PermissionError)
    with pytest.raises(PermissionError, match="key_not_active"):
        first.require_active("signing")
    first.close()
    second.close()


@pytest.mark.parametrize("reader", ["get_version", "snapshot", "history"])
def test_key_lifecycle_revalidates_all_persisted_read_paths(tmp_path, reader):
    path = str(tmp_path / f"malformed-{reader}.sqlite3")
    lifecycle = KeyLifecycle(sqlite_path=path)
    lifecycle.register("storage")

    with sqlite3.connect(path) as db:
        db.execute(
            "UPDATE key_lifecycle_records SET state=? WHERE key_id=? AND version=?",
            ("unexpected", "storage", 1),
        )

    with pytest.raises(RuntimeError, match="persisted_key_lifecycle_malformed"):
        if reader == "get_version":
            lifecycle.get_version("storage", 1)
        elif reader == "snapshot":
            lifecycle.snapshot()
        else:
            lifecycle.history()
    lifecycle.close()



def test_key_lifecycle_rejects_non_durable_or_closed_registry(tmp_path):
    with pytest.raises(ValueError, match="durable_key_lifecycle_path_required"):
        KeyLifecycle(sqlite_path=":memory:")
    lifecycle = KeyLifecycle(sqlite_path=str(tmp_path / "closed.sqlite3"))
    lifecycle.close()
    with pytest.raises(RuntimeError, match="key_lifecycle_closed"):
        lifecycle.snapshot()


@pytest.mark.parametrize("key_id", ["bad" + chr(0xD800), "x" * 257])
def test_key_lifecycle_rejects_invalid_or_oversized_utf8_identifiers(key_id):
    lifecycle = KeyLifecycle()
    with pytest.raises(ValueError, match="invalid_key_id"):
        lifecycle.register(key_id)
    assert lifecycle.snapshot() == ()

@pytest.mark.parametrize("corruption", ["invalid_state", "orphan_current"])
def test_key_lifecycle_rejects_corrupted_persisted_records(tmp_path, corruption):
    path = str(tmp_path / "corrupted-key-lifecycle.sqlite3")
    initial = KeyLifecycle(sqlite_path=path)
    initial.register("storage")
    initial.close()

    db = sqlite3.connect(path)
    if corruption == "invalid_state":
        db.execute(
            "UPDATE key_lifecycle_records SET state='unknown' WHERE key_id='storage'"
        )
    else:
        db.execute(
            "DELETE FROM key_lifecycle_records WHERE key_id='storage'"
        )
    db.commit()
    db.close()

    with pytest.raises(RuntimeError, match="persisted_key_lifecycle_malformed"):
        KeyLifecycle(sqlite_path=path)



def test_key_lifecycle_revalidates_current_row_before_rotation(tmp_path):
    path = str(tmp_path / "live-corruption.sqlite3")
    lifecycle = KeyLifecycle(sqlite_path=path)
    lifecycle.register("storage")
    with sqlite3.connect(path) as db:
        db.execute(
            "UPDATE key_lifecycle_records SET state=? WHERE key_id=? AND version=?",
            ("unexpected", "storage", 1),
        )
    with pytest.raises(RuntimeError, match="persisted_key_lifecycle_malformed"):
        lifecycle.rotate("storage")
    lifecycle.close()


def test_sqlite_key_lifecycle_audit_chain_tracks_rotation_and_revocation(tmp_path):
    path = str(tmp_path / "key-lifecycle-audit.sqlite3")
    lifecycle = KeyLifecycle(sqlite_path=path)
    lifecycle.register("signing")
    lifecycle.rotate("signing")
    lifecycle.revoke("signing")
    events = lifecycle._db.execute(
        "SELECT key_id, version, state, action, previous_digest, event_digest "
        "FROM key_lifecycle_events ORDER BY sequence"
    ).fetchall()
    assert [(row[1], row[2], row[3]) for row in events] == [
        (1, "active", "register"),
        (1, "retiring", "rotate_retire"),
        (2, "active", "rotate_activate"),
        (2, "revoked", "revoke"),
    ]
    assert events[0][4] == ""
    assert all(events[i][4] == events[i - 1][5] for i in range(1, len(events)))
    lifecycle.close()

    reopened = KeyLifecycle(sqlite_path=path)
    assert reopened.get_version("signing", 2).state is KeyState.REVOKED
    assert reopened.get_version("signing", 1).state is KeyState.RETIRING
    reopened.close()


def test_sqlite_key_lifecycle_rejects_tampered_audit_event(tmp_path):
    path = str(tmp_path / "tampered-key-lifecycle-audit.sqlite3")
    lifecycle = KeyLifecycle(sqlite_path=path)
    lifecycle.register("signing")
    lifecycle.close()
    with sqlite3.connect(path) as db:
        db.execute(
            "UPDATE key_lifecycle_events SET action=? WHERE sequence=1",
            ("revoke",),
        )
    with pytest.raises(RuntimeError, match="persisted_key_lifecycle_audit_invalid"):
        KeyLifecycle(sqlite_path=path)


def test_sqlite_key_lifecycle_rolls_back_state_when_audit_write_fails(tmp_path):
    path = str(tmp_path / "key-lifecycle-audit-rollback.sqlite3")
    lifecycle = KeyLifecycle(sqlite_path=path)
    lifecycle._db.execute(
        "CREATE TRIGGER reject_key_audit BEFORE INSERT ON key_lifecycle_events "
        "BEGIN SELECT RAISE(ABORT, 'audit_write_rejected'); END"
    )
    with pytest.raises(sqlite3.IntegrityError, match="audit_write_rejected"):
        lifecycle.register("signing")
    assert lifecycle.snapshot() == ()
    assert lifecycle._db.execute("SELECT COUNT(*) FROM key_lifecycle_records").fetchone()[0] == 0
    assert lifecycle._db.execute("SELECT COUNT(*) FROM key_lifecycle_events").fetchone()[0] == 0
    lifecycle.close()

def test_key_lifecycle_detects_live_audit_tampering_before_read_or_mutation(tmp_path):
    path = str(tmp_path / "live-key-audit-tamper.sqlite3")
    lifecycle = KeyLifecycle(sqlite_path=path)
    lifecycle.register("signing")
    with sqlite3.connect(path) as db:
        db.execute(
            "UPDATE key_lifecycle_events SET action=? WHERE sequence=1",
            ("revoke",),
        )
    with pytest.raises(RuntimeError, match="persisted_key_lifecycle_audit_invalid"):
        lifecycle.require_active("signing")
    with pytest.raises(RuntimeError, match="persisted_key_lifecycle_audit_invalid"):
        lifecycle.rotate("signing")
    lifecycle.close()


def test_key_lifecycle_refreshes_audit_snapshot_across_live_instances(tmp_path):
    path = str(tmp_path / "key-lifecycle-live-instances.sqlite3")
    first = KeyLifecycle(sqlite_path=path)
    first.register("signing")
    second = KeyLifecycle(sqlite_path=path)
    rotated = second.rotate("signing")
    assert first.require_active("signing") == rotated
    assert [record.version for record in first.history()] == [1, 2]
    first.close()
    second.close()


def test_key_lifecycle_rejects_noncontiguous_audit_sequence(tmp_path):
    path = str(tmp_path / "key-audit-sequence-gap.sqlite3")
    lifecycle = KeyLifecycle(sqlite_path=path)
    lifecycle.register("signing")
    lifecycle.rotate("signing")
    with sqlite3.connect(path) as db:
        db.execute(
            "UPDATE key_lifecycle_events SET sequence=9 WHERE sequence=2"
        )
    with pytest.raises(RuntimeError, match="persisted_key_lifecycle_audit_invalid"):
        lifecycle.history()
    with pytest.raises(RuntimeError, match="persisted_key_lifecycle_audit_invalid"):
        lifecycle.require_active("signing")
    lifecycle.close()



def test_key_lifecycle_rejects_malformed_unicode_database_path():
    with pytest.raises(ValueError, match="durable_key_lifecycle_path_invalid_unicode"):
        KeyLifecycle(sqlite_path="bad-" + chr(0xD800) + ".sqlite")


def test_key_lifecycle_rejects_oversized_database_path():
    with pytest.raises(ValueError, match="durable_key_lifecycle_path_invalid"):
        KeyLifecycle(sqlite_path="x" * 4097)




def test_require_active_validates_audit_and_current_key_in_one_snapshot(tmp_path):
    lifecycle = KeyLifecycle(sqlite_path=str(tmp_path / "key-read-snapshot.sqlite"))
    expected = lifecycle.register("snapshot-key")
    original = lifecycle._db_current

    def assert_snapshot(key_id):
        assert lifecycle._db.in_transaction
        return original(key_id)

    lifecycle._db_current = assert_snapshot
    assert lifecycle.require_active("snapshot-key") == expected
    assert not lifecycle._db.in_transaction
    lifecycle.close()


def test_get_version_reads_audit_and_key_record_in_one_snapshot(tmp_path):
    lifecycle = KeyLifecycle(sqlite_path=str(tmp_path / "key-version-snapshot.sqlite"))
    expected = lifecycle.register("version-snapshot")
    original = lifecycle._record_from_row

    def assert_snapshot(row):
        assert lifecycle._db.in_transaction
        return original(row)

    lifecycle._record_from_row = assert_snapshot
    assert lifecycle.get_version("version-snapshot", 1) == expected
    assert not lifecycle._db.in_transaction
    lifecycle.close()


def test_require_active_preserves_caller_owned_transaction(tmp_path):
    lifecycle = KeyLifecycle(sqlite_path=str(tmp_path / "key-caller-transaction.sqlite"))
    expected = lifecycle.register("caller-owned-key")

    lifecycle._db.execute("BEGIN")
    try:
        assert lifecycle.require_active("caller-owned-key") == expected
        assert lifecycle._db.in_transaction
    finally:
        if lifecycle._db.in_transaction:
            lifecycle._db.execute("ROLLBACK")
    assert not lifecycle._db.in_transaction
    lifecycle.close()


def test_snapshot_reads_audit_and_current_records_in_one_transaction(tmp_path):
    lifecycle = KeyLifecycle(sqlite_path=str(tmp_path / "key-snapshot-transaction.sqlite"))
    lifecycle.register("snapshot-transaction-key")
    original = lifecycle._record_from_row

    def assert_transaction(row):
        assert lifecycle._db.in_transaction
        return original(row)

    lifecycle._record_from_row = assert_transaction
    assert lifecycle.snapshot()
    assert not lifecycle._db.in_transaction
    lifecycle.close()


def test_history_reads_audit_and_records_in_one_transaction(tmp_path):
    lifecycle = KeyLifecycle(sqlite_path=str(tmp_path / "key-history-transaction.sqlite"))
    lifecycle.register("history-transaction-key")
    original = lifecycle._record_from_row

    def assert_transaction(row):
        assert lifecycle._db.in_transaction
        return original(row)

    lifecycle._record_from_row = assert_transaction
    assert lifecycle.history()
    assert not lifecycle._db.in_transaction
    lifecycle.close()


@pytest.mark.parametrize("operation", ["retire", "revoke"])
def test_sqlite_key_state_change_rolls_back_when_audit_append_fails(tmp_path, operation):
    path = str(tmp_path / f"key-{operation}-audit-rollback.sqlite3")
    lifecycle = KeyLifecycle(sqlite_path=path)
    lifecycle.register("signing")
    lifecycle._db.execute(
        "CREATE TRIGGER reject_key_audit BEFORE INSERT ON key_lifecycle_events "
        "BEGIN SELECT RAISE(ABORT, 'audit_write_rejected'); END"
    )

    with pytest.raises(sqlite3.IntegrityError, match="audit_write_rejected"):
        getattr(lifecycle, operation)("signing")

    assert lifecycle._db.in_transaction is False
    assert lifecycle._db.execute(
        "SELECT state FROM key_lifecycle_records WHERE key_id='signing' AND version=1"
    ).fetchone() == ("active",)
    assert lifecycle._db.execute(
        "SELECT state FROM key_lifecycle_current c JOIN key_lifecycle_records r "
        "ON r.key_id=c.key_id AND r.version=c.current_version WHERE c.key_id='signing'"
    ).fetchone() == ("active",)
    assert lifecycle._db.execute(
        "SELECT COUNT(*) FROM key_lifecycle_events"
    ).fetchone()[0] == 1
    lifecycle.close()


@pytest.mark.parametrize("operation", ["retire", "revoke"])
def test_sqlite_key_state_change_fails_closed_on_tampered_audit_chain(tmp_path, operation):
    path = str(tmp_path / f"key-{operation}-audit-tamper.sqlite3")
    lifecycle = KeyLifecycle(sqlite_path=path)
    lifecycle.register("signing")
    with sqlite3.connect(path) as db:
        db.execute(
            "UPDATE key_lifecycle_events SET action='revoke' WHERE sequence=1"
        )

    with pytest.raises(RuntimeError, match="persisted_key_lifecycle_audit_invalid"):
        getattr(lifecycle, operation)("signing")

    assert lifecycle._db.execute(
        "SELECT state FROM key_lifecycle_records WHERE key_id='signing' AND version=1"
    ).fetchone() == ("active",)
    lifecycle.close()


def test_sqlite_key_lifecycle_uses_shared_bounded_wal_initializer(tmp_path, monkeypatch):
    import core.key_lifecycle as key_lifecycle_module

    calls = []
    original_enable_wal = key_lifecycle_module.enable_wal

    def tracked_enable_wal(db, **kwargs):
        calls.append(db)
        return original_enable_wal(db, **kwargs)

    monkeypatch.setattr(key_lifecycle_module, "enable_wal", tracked_enable_wal)
    lifecycle = KeyLifecycle(sqlite_path=str(tmp_path / "shared-wal-key-lifecycle.sqlite3"))
    try:
        assert calls == [lifecycle._db]
        assert lifecycle._db.execute("PRAGMA journal_mode").fetchone() == ("wal",)
    finally:
        lifecycle.close()


def test_external_key_resolution_requires_active_metadata_and_bounded_exact_bytes():
    from core.key_lifecycle import ExternalKeyBoundary

    class Boundary(ExternalKeyBoundary):
        def __init__(self):
            self.calls = []
        def get_key(self, key_id, version):
            self.calls.append((key_id, version))
            return b"k" * 32

    lifecycle = KeyLifecycle()
    lifecycle.register("signing")
    boundary = Boundary()
    record, material_size = lifecycle.use_active_key(
        "signing", boundary, lambda record, material: (record, len(material)),
    )
    assert record.version == 1
    assert material_size == 32
    assert boundary.calls == [("signing", 1)]
    with pytest.raises(PermissionError, match="scoped_key_operation_required"):
        lifecycle.resolve_active_key("signing", boundary)


@pytest.mark.parametrize("material", [None, "not-bytes", bytearray(b"x" * 32), b"short", b"x" * 4097])
def test_external_key_resolution_rejects_malformed_or_unbounded_material(material):
    from core.key_lifecycle import ExternalKeyBoundary

    class Boundary(ExternalKeyBoundary):
        def get_key(self, key_id, version):
            return material

    lifecycle = KeyLifecycle()
    lifecycle.register("signing")
    with pytest.raises(PermissionError, match="external_key_material_invalid"):
        lifecycle.use_active_key("signing", Boundary(), lambda _record, material: len(material))


def test_external_key_resolution_rechecks_lifecycle_after_external_call():
    from core.key_lifecycle import ExternalKeyBoundary

    lifecycle = KeyLifecycle()
    lifecycle.register("signing")

    class RevokingBoundary(ExternalKeyBoundary):
        def get_key(self, key_id, version):
            lifecycle.revoke(key_id)
            return b"k" * 32

    with pytest.raises(PermissionError, match="key_lifecycle_changed_during_use"):
        lifecycle.use_active_key(
            "signing", RevokingBoundary(), lambda _record, material: len(material),
        )


def test_external_key_resolution_rejects_retired_key_without_calling_boundary():
    from core.key_lifecycle import ExternalKeyBoundary

    class Boundary(ExternalKeyBoundary):
        def __init__(self):
            self.called = False
        def get_key(self, key_id, version):
            self.called = True
            return b"k" * 32

    lifecycle = KeyLifecycle()
    lifecycle.register("signing")
    lifecycle.retire("signing")
    boundary = Boundary()
    with pytest.raises(PermissionError, match="key_not_active"):
        lifecycle.use_active_key(
            "signing", boundary, lambda _record, material: len(material),
        )
    assert not boundary.called


def test_exact_historical_decryption_resolution_allows_retiring_version():
    from core.key_lifecycle import ExternalKeyBoundary

    lifecycle = KeyLifecycle()
    lifecycle.register("storage")
    lifecycle.rotate("storage")

    class Boundary(ExternalKeyBoundary):
        def __init__(self):
            self.calls = []
        def get_key(self, key_id, version):
            self.calls.append((key_id, version))
            return b"h" * 32

    boundary = Boundary()
    record, material_size = lifecycle.use_decryption_key(
        "storage", 1, boundary,
        lambda record, material: (record, len(material)),
    )
    assert record.state is KeyState.RETIRING
    assert record.version == 1
    assert material_size == 32
    assert boundary.calls == [("storage", 1)]
    with pytest.raises(PermissionError, match="scoped_key_operation_required"):
        lifecycle.resolve_decryption_key("storage", 1, boundary)


def test_exact_version_revocation_blocks_historical_decryption_without_external_call():
    from core.key_lifecycle import ExternalKeyBoundary

    lifecycle = KeyLifecycle()
    lifecycle.register("storage")
    lifecycle.rotate("storage")
    revoked = lifecycle.revoke_version("storage", 1)
    assert revoked.state is KeyState.REVOKED
    assert lifecycle.require_active("storage").version == 2

    class Boundary(ExternalKeyBoundary):
        def __init__(self):
            self.called = False
        def get_key(self, key_id, version):
            self.called = True
            return b"h" * 32

    boundary = Boundary()
    with pytest.raises(PermissionError, match="key_version_revoked"):
        lifecycle.use_decryption_key(
            "storage", 1, boundary, lambda _record, material: len(material),
        )
    assert not boundary.called


def test_version_specific_revocation_persists_without_revoking_current_version(tmp_path):
    path = str(tmp_path / "key-version-revoke.sqlite3")
    lifecycle = KeyLifecycle(sqlite_path=path)
    lifecycle.register("storage")
    lifecycle.rotate("storage")
    lifecycle.revoke_version("storage", 1)
    lifecycle.close()

    reopened = KeyLifecycle(sqlite_path=path)
    try:
        assert reopened.get_version("storage", 1).state is KeyState.REVOKED
        assert reopened.require_active("storage").version == 2
    finally:
        reopened.close()


def test_historical_key_resolution_discards_material_if_version_is_revoked_mid_call():
    from core.key_lifecycle import ExternalKeyBoundary

    lifecycle = KeyLifecycle()
    lifecycle.register("storage")
    lifecycle.rotate("storage")

    class RevokingBoundary(ExternalKeyBoundary):
        def get_key(self, key_id, version):
            lifecycle.revoke_version(key_id, version)
            return b"h" * 32

    with pytest.raises(PermissionError, match="key_lifecycle_changed_during_use"):
        lifecycle.use_decryption_key(
            "storage", 1, RevokingBoundary(), lambda _record, material: len(material),
        )
