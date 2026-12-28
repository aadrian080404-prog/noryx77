import hashlib

import pytest

from core.state import NORYXState, StateStore
from core.state_journal import StateJournal
from core.runtime import NORYXRuntime
from core.crypto import AuthenticatedCipher, InMemoryKeyProvider


def make_state():
    return NORYXState(
        input_digest=hashlib.sha256(b"input").hexdigest(),
        goal="verified goal",
        confidence=0.9,
        verification_results=[{"stage": "runtime_result", "valid": True}],
    )


def test_state_store_recovers_durable_commit(tmp_path):
    path = str(tmp_path / "state.db")
    journal = StateJournal(path)
    store = StateStore(journal=journal)
    commit = store.commit(
        make_state(), execution_id="exec-1", task_id="task-1",
        verification_valid=True, verification_stage="runtime_result",
        principal_id="principal-1", principal_key_fingerprint="a" * 64,
    )
    journal.close()

    reopened = StateJournal(path)
    recovered = StateStore(journal=reopened)
    assert recovered.version == commit.sequence
    assert recovered.get("exec-1") == commit
    reopened.close()


def test_journal_rejects_tampered_record(tmp_path):
    path = str(tmp_path / "state.db")
    journal = StateJournal(path)
    store = StateStore(journal=journal)
    store.commit(
        make_state(), execution_id="exec-2", task_id="task-2",
        verification_valid=True, verification_stage="runtime_result",
        principal_id="principal-2", principal_key_fingerprint="b" * 64,
    )
    journal._db.execute("UPDATE state_commits SET state_json=? WHERE execution_id=?", ('{"goal":"tampered"}', "exec-2"))
    with pytest.raises(RuntimeError, match="state_journal_integrity_failure"):
        journal.recover()
    journal.close()


def test_failed_durable_append_does_not_publish_in_memory(monkeypatch, tmp_path):
    journal = StateJournal(str(tmp_path / "state.db"))
    store = StateStore(journal=journal)
    monkeypatch.setattr(journal, "append", lambda commit: (_ for _ in ()).throw(OSError("disk failure")))
    with pytest.raises(OSError, match="disk failure"):
        store.commit(
            make_state(), execution_id="exec-3", task_id="task-3",
            verification_valid=True, verification_stage="runtime_result",
            principal_id="principal-3", principal_key_fingerprint="c" * 64,
        )
    assert len(store) == 0
    assert store.version == 0
    journal.close()


def test_journal_rejects_noncontiguous_sequence(tmp_path):
    path = str(tmp_path / "sequence.db")
    journal = StateJournal(path)
    store = StateStore(journal=journal)
    store.commit(
        make_state(), execution_id="sequence-1", task_id="task-1",
        verification_valid=True, verification_stage="runtime_result",
        principal_id="principal-1", principal_key_fingerprint="d" * 64,
    )
    from dataclasses import replace
    commit = store.get("sequence-1")
    invalid = replace(commit, execution_id="sequence-2", task_id="task-2", sequence=3)
    with pytest.raises(RuntimeError, match="sequence_conflict"):
        journal.append(invalid)
    assert len(journal.recover()) == 1
    journal.close()


def test_closed_journal_rejects_reads_and_is_idempotent_on_close(tmp_path):
    journal = StateJournal(str(tmp_path / "closed.db"))
    journal.close()
    journal.close()
    with pytest.raises(RuntimeError, match="state_journal_closed"):
        journal.recover()


def test_encrypted_journal_recovers_with_external_key_and_hides_state_payload(tmp_path):
    path = tmp_path / "encrypted-state.db"
    key = b"z" * 32
    cipher = AuthenticatedCipher(InMemoryKeyProvider({"journal-key": key}))
    journal = StateJournal(str(path), cipher=cipher, key_id="journal-key")
    store = StateStore(journal=journal)
    state = make_state()
    state.final_answer = "highly-sensitive-answer-marker"
    state.goal = "sensitive-goal-marker"
    commit = store.commit(
        state, execution_id="encrypted-exec", task_id="encrypted-task",
        verification_valid=True, verification_stage="runtime_result",
        principal_id="principal-encrypted", principal_key_fingerprint="e" * 64,
    )
    journal.close()

    raw = path.read_bytes()
    assert b"highly-sensitive-answer-marker" not in raw
    assert b"sensitive-goal-marker" not in raw

    reopened = StateJournal(
        str(path),
        cipher=AuthenticatedCipher(InMemoryKeyProvider({"journal-key": key})),
        key_id="journal-key",
    )
    recovered = StateStore(journal=reopened)
    assert recovered.get("encrypted-exec") == commit
    reopened.close()


def test_encrypted_journal_fails_closed_without_key_or_with_wrong_key(tmp_path):
    path = str(tmp_path / "encrypted-state.db")
    key = b"a" * 32
    journal = StateJournal(
        path, cipher=AuthenticatedCipher(InMemoryKeyProvider({"journal-key": key})),
        key_id="journal-key",
    )
    StateStore(journal=journal).commit(
        make_state(), execution_id="encrypted-exec", task_id="encrypted-task",
        verification_valid=True, verification_stage="runtime_result",
        principal_id="principal-encrypted", principal_key_fingerprint="f" * 64,
    )
    journal.close()

    without_key = StateJournal(path)
    with pytest.raises(RuntimeError, match="decryption_key_required"):
        without_key.recover()
    without_key.close()

    wrong_key = StateJournal(
        path,
        cipher=AuthenticatedCipher(InMemoryKeyProvider({"journal-key": b"b" * 32})),
        key_id="journal-key",
    )
    with pytest.raises(RuntimeError, match="decryption_failed"):
        wrong_key.recover()
    wrong_key.close()


def test_state_journal_requires_cipher_and_key_id_as_a_pair(tmp_path):
    with pytest.raises(ValueError, match="cipher_and_key_id_required_together"):
        StateJournal(str(tmp_path / "invalid.db"), key_id="orphaned-key-id")


def test_encrypted_journal_authenticates_commit_metadata(tmp_path):
    path = str(tmp_path / "metadata-bound.db")
    key = b"c" * 32
    journal = StateJournal(
        path, cipher=AuthenticatedCipher(InMemoryKeyProvider({"journal-key": key})),
        key_id="journal-key",
    )
    StateStore(journal=journal).commit(
        make_state(), execution_id="bound-exec", task_id="bound-task",
        verification_valid=True, verification_stage="runtime_result",
        principal_id="bound-principal", principal_key_fingerprint="9" * 64,
    )
    journal._db.execute(
        "UPDATE state_commits SET principal_id=? WHERE execution_id=?",
        ("forged-principal", "bound-exec"),
    )
    with pytest.raises(RuntimeError, match="identity_binding_failed"):
        journal.recover()
    journal.close()


def test_encrypted_journal_rejects_unconfigured_key_identity(tmp_path):
    import base64
    import json
    from core.crypto import EncryptedEnvelope

    path = str(tmp_path / "key-identity.db")
    key = b"k" * 32
    provider = InMemoryKeyProvider({
        "journal-key": key,
        "unexpected-key": key,
    })
    cipher = AuthenticatedCipher(provider)
    journal = StateJournal(path, cipher=cipher, key_id="journal-key")
    StateStore(journal=journal).commit(
        make_state(), execution_id="key-bound-exec", task_id="key-bound-task",
        verification_valid=True, verification_stage="runtime_result",
        principal_id="key-bound-principal", principal_key_fingerprint="1" * 64,
    )

    row = journal._db.execute(
        "SELECT state_json FROM state_commits WHERE execution_id=?",
        ("key-bound-exec",),
    ).fetchone()
    stored = json.loads(row[0])
    original = EncryptedEnvelope(
        key_id=stored["key_id"],
        nonce=base64.b64decode(stored["nonce"]),
        ciphertext=base64.b64decode(stored["ciphertext"]),
        aad=base64.b64decode(stored["aad"]),
        version=stored["version"],
        algorithm=stored["algorithm"],
    )
    plaintext = cipher.decrypt(original)
    substituted = cipher.encrypt(
        plaintext, key_id="unexpected-key", aad=original.aad,
    )
    stored.update({
        "key_id": substituted.key_id,
        "nonce": base64.b64encode(substituted.nonce).decode("ascii"),
        "ciphertext": base64.b64encode(substituted.ciphertext).decode("ascii"),
        "aad": base64.b64encode(substituted.aad).decode("ascii"),
        "version": substituted.version,
        "algorithm": substituted.algorithm,
    })
    journal._db.execute(
        "UPDATE state_commits SET state_json=? WHERE execution_id=?",
        (json.dumps(stored, sort_keys=True, separators=(",", ":")), "key-bound-exec"),
    )

    with pytest.raises(RuntimeError, match="state_journal_key_id_mismatch"):
        journal.recover()
    journal.close()


def test_state_journal_rejects_hostile_path_and_key_identifier_subclasses(tmp_path):
    class HostileString(str):
        def strip(self, *args, **kwargs):
            raise AssertionError("untrusted_string_method_called")

    with pytest.raises(ValueError, match="journal_path_required"):
        StateJournal(HostileString(str(tmp_path / "hostile.db")))

    cipher = AuthenticatedCipher(InMemoryKeyProvider({"journal-key": b"x" * 32}))
    with pytest.raises(ValueError, match="invalid_state_journal_key_id"):
        StateJournal(
            str(tmp_path / "hostile-key.db"),
            cipher=cipher,
            key_id=HostileString("journal-key"),
        )


@pytest.mark.parametrize("max_commits", [True, 1.0, 0, -1])
def test_state_journal_rejects_noncanonical_capacity_values(tmp_path, max_commits):
    with pytest.raises(ValueError, match="max_commits_must_be_positive"):
        StateJournal(str(tmp_path / "invalid-capacity.db"), max_commits=max_commits)


def test_state_journal_rejects_integer_subclass_capacity(tmp_path):
    class ExtendedInt(int):
        pass

    with pytest.raises(ValueError, match="max_commits_must_be_positive"):
        StateJournal(str(tmp_path / "derived-capacity.db"), max_commits=ExtendedInt(10))



def test_state_journal_can_require_encryption_fail_closed(tmp_path):
    path = str(tmp_path / "strict-state.db")
    with pytest.raises(ValueError, match="state_journal_encryption_required"):
        StateJournal(path, require_encryption=True)

    cipher = AuthenticatedCipher(InMemoryKeyProvider({"journal-key": b"z" * 32}))
    with pytest.raises(ValueError, match="state_journal_encryption_required"):
        StateJournal(path, cipher=cipher, require_encryption=True)

    journal = StateJournal(
        path, cipher=cipher, key_id="journal-key", require_encryption=True,
    )
    journal.close()


@pytest.mark.parametrize("value", [1, "true", None])
def test_state_journal_encryption_policy_requires_exact_boolean(tmp_path, value):
    with pytest.raises(ValueError, match="invalid_state_journal_encryption_policy"):
        StateJournal(str(tmp_path / "strict-policy.db"), require_encryption=value)



def test_runtime_rejects_noncanonical_state_journal_encryption_policy():
    with pytest.raises(ValueError, match="invalid_state_journal_encryption_policy"):
        NORYXRuntime(state_journal_require_encryption=1)

def test_state_journal_rejects_non_finite_json_constants(tmp_path):
    import json

    path = str(tmp_path / "non-finite-state.db")
    journal = StateJournal(path)
    StateStore(journal=journal).commit(
        make_state(), execution_id="non-finite-exec", task_id="non-finite-task",
        verification_valid=True, verification_stage="runtime_result",
        principal_id="principal-non-finite", principal_key_fingerprint="a" * 64,
    )
    row = journal._db.execute(
        "SELECT state_json FROM state_commits WHERE execution_id=?",
        ("non-finite-exec",),
    ).fetchone()
    payload = json.loads(row[0])
    payload["confidence"] = float("nan")
    journal._db.execute(
        "UPDATE state_commits SET state_json=? WHERE execution_id=?",
        (json.dumps(payload, allow_nan=True), "non-finite-exec"),
    )
    with pytest.raises(RuntimeError, match="invalid_state_journal_payload"):
        journal.recover()
    journal.close()

def test_state_journal_rejects_duplicate_json_object_keys(tmp_path):
    path = str(tmp_path / "duplicate-state.db")
    journal = StateJournal(path)
    StateStore(journal=journal).commit(
        make_state(), execution_id="duplicate-exec", task_id="duplicate-task",
        verification_valid=True, verification_stage="runtime_result",
        principal_id="principal-duplicate", principal_key_fingerprint="b" * 64,
    )
    journal._db.execute(
        "UPDATE state_commits SET state_json=? WHERE execution_id=?",
        ('{"confidence":0.1,"confidence":0.9}', "duplicate-exec"),
    )
    with pytest.raises(RuntimeError, match="invalid_state_journal_payload"):
        journal.recover()
    journal.close()



@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("sequence", -1),
        ("schema_version", 1.5),
        ("record_digest", "not-a-digest"),
    ],
)
def test_state_journal_rejects_malformed_persisted_row_types(
    tmp_path, column, value,
):
    path = str(tmp_path / "malformed-row.db")
    journal = StateJournal(path)
    StateStore(journal=journal).commit(
        make_state(), execution_id="malformed-exec", task_id="malformed-task",
        verification_valid=True, verification_stage="runtime_result",
        principal_id="principal-malformed", principal_key_fingerprint="c" * 64,
    )
    journal._db.execute(
        f"UPDATE state_commits SET {column}=? WHERE execution_id=?",
        (value, "malformed-exec"),
    )
    with pytest.raises(RuntimeError, match="persisted_state_commit_malformed"):
        journal.recover()
    journal.close()


def test_state_journal_key_lifecycle_blocks_new_commits_after_retirement(tmp_path):
    from core.key_lifecycle import KeyLifecycle

    path = str(tmp_path / "key-lifecycle-state.db")
    key = b"l" * 32
    cipher = AuthenticatedCipher(InMemoryKeyProvider({"journal-key": key}))
    lifecycle = KeyLifecycle(sqlite_path=str(tmp_path / "key-lifecycle.db"))
    lifecycle.register("journal-key")
    journal = StateJournal(
        path, cipher=cipher, key_id="journal-key",
        require_encryption=True, key_lifecycle=lifecycle,
    )
    StateStore(journal=journal).commit(
        make_state(), execution_id="active-key-exec", task_id="active-key-task",
        verification_valid=True, verification_stage="runtime_result",
        principal_id="active-key-principal", principal_key_fingerprint="d" * 64,
    )
    lifecycle.retire("journal-key")
    with pytest.raises(PermissionError, match="key_not_active"):
        StateStore(journal=journal).commit(
            make_state(), execution_id="retired-key-exec", task_id="retired-key-task",
            verification_valid=True, verification_stage="runtime_result",
            principal_id="retired-key-principal", principal_key_fingerprint="e" * 64,
        )
    assert journal.get("active-key-exec") is not None
    assert journal.get("retired-key-exec") is None
    journal.close()
    lifecycle.close()


def test_state_journal_rejects_key_lifecycle_without_encryption(tmp_path):
    from core.key_lifecycle import KeyLifecycle

    lifecycle = KeyLifecycle()
    lifecycle.register("journal-key")
    with pytest.raises(ValueError, match="key_lifecycle_requires_encrypted_state_journal"):
        StateJournal(
            str(tmp_path / "plaintext-forbidden.db"),
            key_id="journal-key", key_lifecycle=lifecycle,
        )
    lifecycle.close()


def test_state_journal_rejects_unknown_lifecycle_key_before_commit(tmp_path):
    from core.key_lifecycle import KeyLifecycle

    lifecycle = KeyLifecycle(sqlite_path=str(tmp_path / "unknown-key.db"))
    cipher = AuthenticatedCipher(InMemoryKeyProvider({"journal-key": b"m" * 32}))
    journal = StateJournal(
        str(tmp_path / "unknown-key-state.db"), cipher=cipher,
        key_id="journal-key", key_lifecycle=lifecycle,
    )
    with pytest.raises(KeyError, match="unknown_key_id"):
        StateStore(journal=journal).commit(
            make_state(), execution_id="unknown-key-exec", task_id="unknown-key-task",
            verification_valid=True, verification_stage="runtime_result",
            principal_id="unknown-key-principal", principal_key_fingerprint="f" * 64,
        )
    assert journal.get("unknown-key-exec") is None
    journal.close()
    lifecycle.close()



def test_two_state_journal_instances_serialize_concurrent_sequence_commits(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    path = str(tmp_path / "concurrent-state-journal.db")
    first_journal = StateJournal(path)
    second_journal = StateJournal(path)
    first_store = StateStore(journal=first_journal)
    second_store = StateStore(journal=second_journal)
    barrier = Barrier(2, timeout=5)

    def commit(store, execution_id):
        barrier.wait()
        try:
            return store.commit(
                make_state(), execution_id=execution_id, task_id=f"task-{execution_id}",
                verification_valid=True, verification_stage="runtime_result",
                principal_id=f"principal-{execution_id}",
                principal_key_fingerprint="a" * 64,
            )
        except RuntimeError as exc:
            return exc

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(
            lambda pair: commit(*pair),
            ((first_store, "concurrent-a"), (second_store, "concurrent-b")),
        ))

    committed = [item for item in results if not isinstance(item, Exception)]
    rejected = [item for item in results if isinstance(item, Exception)]
    assert len(committed) == 1
    assert len(rejected) == 1
    assert "state_journal_sequence_conflict" in str(rejected[0])
    recovered = first_journal.recover()
    assert len(recovered) == 1
    assert next(iter(recovered.values())).sequence == 1
    first_journal.close()
    second_journal.close()


def test_append_fails_closed_when_existing_journal_is_tampered(tmp_path):
    path = str(tmp_path / "tampered-before-append.db")
    journal = StateJournal(path)
    store = StateStore(journal=journal)
    store.commit(
        make_state(), execution_id="existing-exec", task_id="existing-task",
        verification_valid=True, verification_stage="runtime_result",
        principal_id="principal-existing", principal_key_fingerprint="a" * 64,
    )
    journal._db.execute(
        "UPDATE state_commits SET state_json=? WHERE execution_id=?",
        ('{"goal":"tampered-before-next-append"}', "existing-exec"),
    )

    with pytest.raises(RuntimeError, match="state_journal_integrity_failure"):
        store.commit(
            make_state(), execution_id="new-exec", task_id="new-task",
            verification_valid=True, verification_stage="runtime_result",
            principal_id="principal-new", principal_key_fingerprint="b" * 64,
        )

    assert store.version == 1
    assert len(store) == 1
    assert journal._db.execute("SELECT COUNT(*) FROM state_commits").fetchone()[0] == 1
    journal.close()


def test_state_journal_rolls_back_append_on_base_exception(tmp_path):
    journal = StateJournal(str(tmp_path / "base-exception-rollback.db"))
    store = StateStore()
    commit = store.commit(
        make_state(), execution_id="base-exception-exec", task_id="base-exception-task",
        verification_valid=True, verification_stage="runtime_result",
        principal_id="base-exception-principal", principal_key_fingerprint="f" * 64,
    )

    def interrupt_recovery():
        raise KeyboardInterrupt()

    journal.recover = interrupt_recovery
    with pytest.raises(KeyboardInterrupt):
        journal.append(commit)

    assert journal._db.in_transaction is False
    assert journal._db.execute("SELECT COUNT(*) FROM state_commits").fetchone()[0] == 0
    journal.close()


def test_point_read_rejects_unrelated_tampered_journal_record(tmp_path):
    path = str(tmp_path / "point-read-global-integrity.db")
    journal = StateJournal(path)
    store = StateStore(journal=journal)
    store.commit(
        make_state(), execution_id="intact-exec", task_id="intact-task",
        verification_valid=True, verification_stage="runtime_result",
        principal_id="principal-intact", principal_key_fingerprint="a" * 64,
    )
    store.commit(
        make_state(), execution_id="tampered-exec", task_id="tampered-task",
        verification_valid=True, verification_stage="runtime_result",
        principal_id="principal-tampered", principal_key_fingerprint="b" * 64,
    )
    journal._db.execute(
        "UPDATE state_commits SET state_json=? WHERE execution_id=?",
        ('{"goal":"unrelated-tampering"}', "tampered-exec"),
    )

    # Even though the requested row itself is intact, a point read must not
    # present it as trusted while the append-only journal fails global replay.
    with pytest.raises(RuntimeError, match="state_journal_integrity_failure"):
        journal.get("intact-exec")
    assert journal._db.in_transaction is False
    journal.close()



def test_state_journal_rejects_malformed_unicode_path_before_sqlite(tmp_path):
    with pytest.raises(ValueError, match="journal_path_invalid_unicode"):
        StateJournal(str(tmp_path / ("bad-" + chr(0xD800) + ".sqlite")))


def test_state_journal_rejects_oversized_path_before_sqlite():
    with pytest.raises(ValueError, match="journal_path_invalid"):
        StateJournal("x" * 4097)


def test_state_journal_rejects_in_memory_database_for_durable_journal_contract():
    with pytest.raises(ValueError, match="journal_path_must_be_durable"):
        StateJournal(":memory:")


def test_state_journal_standalone_recovery_uses_one_read_transaction(tmp_path):
    journal = StateJournal(str(tmp_path / "recovery-snapshot.sqlite"))
    original = journal._from_row

    def assert_snapshot(row):
        assert journal._db.in_transaction
        return original(row)

    journal._from_row = assert_snapshot
    assert journal.recover() == {}
    assert not journal._db.in_transaction
    journal.close()


def test_point_read_preserves_caller_owned_transaction(tmp_path):
    journal = StateJournal(str(tmp_path / "point-read-caller-transaction.sqlite"))
    store = StateStore(journal=journal)
    expected = store.commit(
        make_state(), execution_id="caller-owned-exec", task_id="caller-owned-task",
        verification_valid=True, verification_stage="runtime_result",
        principal_id="caller-owned-principal", principal_key_fingerprint="c" * 64,
    )

    journal._db.execute("BEGIN")
    try:
        assert journal.get("caller-owned-exec") == expected
        assert journal._db.in_transaction
    finally:
        if journal._db.in_transaction:
            journal._db.execute("ROLLBACK")
    assert not journal._db.in_transaction
    journal.close()


def test_append_preserves_caller_owned_transaction_and_rollback(tmp_path):
    journal = StateJournal(str(tmp_path / "append-caller-owned-transaction.sqlite"))
    store = StateStore()
    commit = store.commit(
        make_state(), execution_id="append-caller-owned-exec",
        task_id="append-caller-owned-task", verification_valid=True,
        verification_stage="runtime_result",
        principal_id="append-caller-owned-principal",
        principal_key_fingerprint="d" * 64,
    )

    journal._db.execute("BEGIN")
    try:
        journal.append(commit)
        assert journal._db.in_transaction
        assert journal.get("append-caller-owned-exec") == commit
        assert journal._db.in_transaction
        journal._db.execute("ROLLBACK")
    except BaseException:
        if journal._db.in_transaction:
            journal._db.execute("ROLLBACK")
        raise

    assert not journal._db.in_transaction
    assert journal.get("append-caller-owned-exec") is None
    journal.close()



def test_required_encryption_rejects_legacy_plaintext_records_on_recovery(tmp_path):
    path = str(tmp_path / "legacy-plaintext-state.db")
    legacy = StateJournal(path)
    StateStore(journal=legacy).commit(
        make_state(), execution_id="legacy-plaintext-exec",
        task_id="legacy-plaintext-task", verification_valid=True,
        verification_stage="runtime_result", principal_id="legacy-principal",
        principal_key_fingerprint="a" * 64,
    )
    legacy.close()

    cipher = AuthenticatedCipher(InMemoryKeyProvider({"journal-key": b"q" * 32}))
    strict = StateJournal(
        path, cipher=cipher, key_id="journal-key", require_encryption=True,
    )
    with pytest.raises(RuntimeError, match="state_journal_plaintext_record_forbidden"):
        strict.recover()
    strict.close()


def test_cipher_configured_journal_rejects_plaintext_downgrade(tmp_path):
    path = str(tmp_path / "encrypted-downgrade.db")
    key = b"r" * 32
    cipher = AuthenticatedCipher(InMemoryKeyProvider({"journal-key": key}))
    journal = StateJournal(path, cipher=cipher, key_id="journal-key")
    StateStore(journal=journal).commit(
        make_state(), execution_id="downgrade-exec", task_id="downgrade-task",
        verification_valid=True, verification_stage="runtime_result",
        principal_id="downgrade-principal", principal_key_fingerprint="c" * 64,
    )
    # Simulate a storage-level downgrade to a syntactically valid plaintext
    # payload. The journal must reject it before trusting the row digest.
    journal._db.execute(
        "UPDATE state_commits SET state_json=? WHERE execution_id=?",
        ('{"goal":"plaintext-downgrade"}', "downgrade-exec"),
    )
    with pytest.raises(RuntimeError, match="state_journal_plaintext_record_forbidden"):
        journal.recover()
    journal.close()

def test_single_state_store_serializes_concurrent_verified_commits(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    journal = StateJournal(str(tmp_path / "single-store-concurrency.db"))
    store = StateStore(journal=journal)
    barrier = Barrier(2, timeout=5)

    def commit(execution_id):
        barrier.wait()
        return store.commit(
            make_state(), execution_id=execution_id, task_id=f"task-{execution_id}",
            verification_valid=True, verification_stage="runtime_result",
            principal_id=f"principal-{execution_id}",
            principal_key_fingerprint="d" * 64,
        )

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = [
                future.result(timeout=10)
                for future in (
                    pool.submit(commit, "same-store-a"),
                    pool.submit(commit, "same-store-b"),
                )
            ]
        assert {first.sequence, second.sequence} == {1, 2}
        assert store.version == 2
        assert len(store) == 2
        recovered = journal.recover()
        assert {item.sequence for item in recovered.values()} == {1, 2}
        assert set(recovered) == {"same-store-a", "same-store-b"}
    finally:
        journal.close()


def test_independent_state_stores_reject_stale_sequence_without_publishing_memory(tmp_path):
    path = str(tmp_path / "independent-state-stores.sqlite")
    first_journal = StateJournal(path)
    second_journal = StateJournal(path)
    first_store = StateStore(journal=first_journal)
    second_store = StateStore(journal=second_journal)

    try:
        first = first_store.commit(
            make_state(), execution_id="independent-first", task_id="task-first",
            verification_valid=True, verification_stage="runtime_result",
            principal_id="principal-first", principal_key_fingerprint="e" * 64,
        )
        assert first.sequence == 1

        # The second store's in-memory snapshot predates the first store's
        # durable append. It must not publish a local commit if the journal
        # rejects its stale sequence.
        with pytest.raises(RuntimeError, match="state_journal_sequence_conflict"):
            second_store.commit(
                make_state(), execution_id="independent-stale", task_id="task-stale",
                verification_valid=True, verification_stage="runtime_result",
                principal_id="principal-stale", principal_key_fingerprint="f" * 64,
            )
        assert second_store.version == 0
        assert len(second_store) == 0
        assert set(first_journal.recover()) == {"independent-first"}

        # Reconstructing from the durable journal refreshes the sequence and
        # permits the next commit without inventing a cross-instance merge.
        refreshed = StateStore(journal=second_journal)
        second = refreshed.commit(
            make_state(), execution_id="independent-second", task_id="task-second",
            verification_valid=True, verification_stage="runtime_result",
            principal_id="principal-second", principal_key_fingerprint="a" * 64,
        )
        assert second.sequence == 2
        assert set(first_journal.recover()) == {"independent-first", "independent-second"}
    finally:
        first_journal.close()
        second_journal.close()

