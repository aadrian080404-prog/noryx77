import hashlib

import pytest
import sqlite3
from dataclasses import replace

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from core.provider_receipt import (
    ProviderEffectReceipt,
    ProviderReceiptKey,
    ProviderReceiptTrustStore,
)
from core.provider_proof_bundle import provider_effect_assessment_digest
from core.verifier_attestation import (
    VerifierAttestation,
    VerifierKey,
    VerifierTrustStore,
)

from core.canonical_digest import canonical_json_bytes
from core.provider_operation_ledger import ProviderOperationLedger
from core.provider_resilience import (
    ProviderExecutionFailure,
    ProviderOutcomeIndeterminate,
    ResilientProviderExecutor,
)
from core.provider_router import Provider



class HostileString(str):
    def strip(self):
        raise AssertionError("hostile strip must not execute")

    def encode(self, *args, **kwargs):
        raise AssertionError("hostile encode must not execute")


def test_provider_ledger_rejects_hostile_string_subclasses_before_methods(tmp_path):
    ledger = ProviderOperationLedger(str(tmp_path / "hostile.sqlite"))
    hostile = HostileString("operation")
    with pytest.raises(ValueError, match="invalid_operation_id"):
        ledger.prepare(
            hostile, principal_id="principal", capability="payment",
            logical_target="merchant:1", payload={"amount": 1},
        )
    with pytest.raises(ValueError, match="invalid_reconciler_id"):
        ledger.reconcile(
            "missing", actor_id=HostileString("auditor"),
            outcome="not_applied", receipt_digest=_receipt(),
        )
    ledger.close()

def _receipt(value="provider-reconciliation-receipt"):
    return hashlib.sha256(value.encode()).hexdigest()


class CustomPayload(dict):
    pass


@pytest.mark.parametrize(
    "payload",
    [
        CustomPayload({"amount": 1}),
        {"amount": float("nan")},
        {"amount": 1 << 63},
        {"nested": object()},
    ],
)
def test_provider_ledger_rejects_noncanonical_payloads_before_persisting(tmp_path, payload):
    ledger = ProviderOperationLedger(str(tmp_path / "noncanonical.sqlite"))
    with pytest.raises(ValueError, match="provider_payload_not_canonicalizable"):
        ledger.prepare(
            "noncanonical-op", principal_id="principal", capability="payment",
            logical_target="merchant:1", payload=payload,
        )
    assert ledger.get("noncanonical-op") is None
    ledger.close()


def test_operation_ledger_persists_success_and_prevents_replay(tmp_path):
    path = str(tmp_path / "operations.sqlite")
    first = ProviderOperationLedger(path)
    first.prepare(
        "op-1", principal_id="principal", capability="payment",
        logical_target="merchant:1", payload={"amount": 125},
    )
    first.begin_attempt("op-1", "primary")
    first.finish("op-1", "succeeded", provider="primary")
    first.close()

    reopened = ProviderOperationLedger(path)
    record = reopened.get("op-1")
    assert record.status == "succeeded"
    assert record.attempt_count == 1
    assert record.provider == "primary"
    with pytest.raises(RuntimeError, match="provider_operation_state_conflict"):
        reopened.begin_attempt("op-1", "secondary")
    reopened.close()


def test_operation_id_cannot_be_reused_for_different_request(tmp_path):
    ledger = ProviderOperationLedger(str(tmp_path / "operations.sqlite"))
    ledger.prepare(
        "op-2", principal_id="principal", capability="payment",
        logical_target="merchant:1", payload={"amount": 125},
    )
    with pytest.raises(ValueError, match="provider_operation_id_payload_conflict"):
        ledger.prepare(
            "op-2", principal_id="principal", capability="payment",
            logical_target="merchant:1", payload={"amount": 126},
        )
    ledger.close()


def test_indeterminate_operation_requires_independent_reconciliation(tmp_path):
    ledger = ProviderOperationLedger(
        str(tmp_path / "operations.sqlite"),
        authorize_reconciler=lambda actor, operation: actor == "auditor" and operation == "op-3",
    )
    ledger.prepare(
        "op-3", principal_id="principal", capability="payment",
        logical_target="merchant:1", payload={"amount": 125},
    )
    ledger.begin_attempt("op-3", "primary")
    ledger.finish("op-3", "indeterminate", provider="primary")

    with pytest.raises(PermissionError, match="independent_reconciler_required"):
        ledger.reconcile(
            "op-3", actor_id="principal", outcome="not_applied", receipt_digest=_receipt(),
        )
    with pytest.raises(PermissionError, match="provider_reconciliation_not_authorized"):
        ledger.reconcile(
            "op-3", actor_id="other", outcome="not_applied", receipt_digest=_receipt(),
        )

    reconciled = ledger.reconcile(
        "op-3", actor_id="auditor", outcome="not_applied", receipt_digest=_receipt(),
    )
    assert reconciled.status == "reconciled_not_applied"
    assert reconciled.receipt_digest == _receipt()
    ledger.begin_attempt("op-3", "secondary")
    assert ledger.get("op-3").attempt_count == 2
    ledger.close()


def test_two_independent_reconcilers_cannot_commit_conflicting_outcomes(tmp_path):
    import threading
    from concurrent.futures import ThreadPoolExecutor

    path = str(tmp_path / "concurrent-reconciliation.sqlite")
    barrier = threading.Barrier(2, timeout=5)

    def authorize(_actor, _operation):
        barrier.wait()
        return True

    first = ProviderOperationLedger(path, authorize_reconciler=authorize)
    second = ProviderOperationLedger(path, authorize_reconciler=authorize)
    first.prepare(
        "op-race", principal_id="principal", capability="payment",
        logical_target="merchant:race", payload={"amount": 125},
    )
    first.begin_attempt("op-race", "primary")
    first.finish("op-race", "indeterminate", provider="primary")

    def reconcile(ledger, outcome):
        try:
            return ledger.reconcile(
                "op-race", actor_id="independent-auditor",
                outcome=outcome, receipt_digest=_receipt(outcome),
            )
        except RuntimeError as exc:
            return exc

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(
            lambda pair: reconcile(*pair),
            ((first, "applied"), (second, "not_applied")),
        ))

    successes = [item for item in outcomes if not isinstance(item, Exception)]
    failures = [item for item in outcomes if isinstance(item, Exception)]
    assert len(successes) == 1
    assert len(failures) == 1
    assert "provider_operation_state_conflict" in str(failures[0])
    persisted = first.get("op-race")
    assert persisted.status in {"reconciled_applied", "reconciled_not_applied"}
    assert persisted.receipt_digest == _receipt(
        "applied" if persisted.status == "reconciled_applied" else "not_applied"
    )
    assert persisted.reconciler_id == "independent-auditor"
    first.close()
    second.close()


def test_reconciliation_of_applied_effect_is_terminal(tmp_path):
    ledger = ProviderOperationLedger(
        str(tmp_path / "operations.sqlite"),
        authorize_reconciler=lambda actor, operation: True,
    )
    ledger.prepare(
        "op-4", principal_id="principal", capability="payment",
        logical_target="merchant:1", payload={"amount": 125},
    )
    ledger.begin_attempt("op-4", "primary")
    ledger.finish("op-4", "indeterminate", provider="primary")
    record = ledger.reconcile(
        "op-4", actor_id="auditor", outcome="applied", receipt_digest=_receipt("applied"),
    )
    assert record.status == "reconciled_applied"
    with pytest.raises(RuntimeError, match="provider_operation_state_conflict"):
        ledger.begin_attempt("op-4", "secondary")
    ledger.close()


def test_executor_records_success_and_indeterminate_effects(tmp_path):
    ledger = ProviderOperationLedger(str(tmp_path / "operations.sqlite"))
    executor = ResilientProviderExecutor(operation_ledger=ledger)
    executor.register(Provider("ok", frozenset({"chat"}), lambda payload: {"ok": True}))

    result = executor.execute(
        "chat", {"message": "hello"}, principal_id="principal",
        logical_target="provider:chat", authorize=lambda *_: True, operation_id="chat-1",
    )
    assert result.output == {"ok": True}
    assert ledger.get("chat-1").status == "succeeded"

    uncertain = ResilientProviderExecutor(operation_ledger=ledger)
    uncertain.register(
        Provider(
            "uncertain", frozenset({"payment"}),
            lambda payload: (_ for _ in ()).throw(TimeoutError("response lost")),
        )
    )
    with pytest.raises(ProviderOutcomeIndeterminate):
        uncertain.execute(
            "payment", {"amount": 125}, principal_id="principal",
            logical_target="merchant:1", authorize=lambda *_: True, operation_id="pay-1",
        )
    assert ledger.get("pay-1").status == "indeterminate"
    ledger.close()


def test_executor_ledger_allows_failover_only_after_confirmed_no_effect(tmp_path):
    ledger = ProviderOperationLedger(str(tmp_path / "operations.sqlite"))
    calls = []
    executor = ResilientProviderExecutor(operation_ledger=ledger, max_attempts=2)
    executor.register(
        Provider(
            "first", frozenset({"chat"}),
            lambda payload: (_ for _ in ()).throw(
                ProviderExecutionFailure("rejected before dispatch", effect_status="not_applied")
            ),
        )
    )
    executor.register(Provider("second", frozenset({"chat"}), lambda payload: calls.append(payload) or "ok"))

    result = executor.execute(
        "chat", {"message": "hello"}, principal_id="principal",
        logical_target="provider:chat", authorize=lambda *_: True, operation_id="chat-2",
    )
    assert result.provider == "second"
    assert ledger.get("chat-2").status == "succeeded"
    assert ledger.get("chat-2").attempt_count == 2
    assert calls == [{"payload": {"message": "hello"}}]
    ledger.close()


def test_dispatched_operation_can_be_reconciled_after_process_restart(tmp_path):
    path = str(tmp_path / "operations.sqlite")
    first = ProviderOperationLedger(path)
    first.prepare(
        "op-crash", principal_id="principal", capability="payment",
        logical_target="merchant:1", payload={"amount": 125},
    )
    first.begin_attempt("op-crash", "primary")
    first.close()  # Simulate a crash after dispatch, before recording a response.

    reopened = ProviderOperationLedger(
        path, authorize_reconciler=lambda actor, operation: actor == "auditor",
    )
    assert reopened.get("op-crash").status == "dispatched"
    recovered = reopened.reconcile(
        "op-crash", actor_id="auditor", outcome="not_applied",
        receipt_digest=_receipt("crash-reconciliation"),
    )
    assert recovered.status == "reconciled_not_applied"
    reopened.begin_attempt("op-crash", "secondary")
    assert reopened.get("op-crash").attempt_count == 2
    reopened.close()


def test_provider_permission_error_after_dispatch_is_indeterminate(tmp_path):
    ledger = ProviderOperationLedger(str(tmp_path / "operations.sqlite"))
    calls = []
    executor = ResilientProviderExecutor(operation_ledger=ledger, max_attempts=2)
    executor.register(
        Provider("primary", frozenset({"payment"}), lambda payload: (_ for _ in ()).throw(PermissionError("provider rejected after dispatch")))
    )
    executor.register(Provider("secondary", frozenset({"payment"}), lambda payload: calls.append(payload) or "charged"))

    with pytest.raises(ProviderOutcomeIndeterminate) as raised:
        executor.execute(
            "payment", {"amount": 125}, principal_id="principal",
            logical_target="merchant:1", authorize=lambda *_: True, operation_id="permission-effect",
        )
    assert raised.value.effect_status == "unknown"
    assert ledger.get("permission-effect").status == "indeterminate"
    assert calls == []
    ledger.close()


def test_durable_executor_requires_caller_stable_operation_id(tmp_path):
    ledger = ProviderOperationLedger(str(tmp_path / "operations.sqlite"))
    calls = []
    executor = ResilientProviderExecutor(operation_ledger=ledger)
    executor.register(Provider("provider", frozenset({"chat"}), lambda payload: calls.append(payload) or "ok"))

    with pytest.raises(ValueError, match="stable_provider_operation_id_required_with_ledger"):
        executor.execute(
            "chat", {"message": "hello"}, principal_id="principal",
            logical_target="provider:chat", authorize=lambda *_: True,
        )

    assert calls == []
    ledger.close()


def test_finish_cannot_claim_a_different_provider_than_the_dispatched_attempt(tmp_path):
    ledger = ProviderOperationLedger(str(tmp_path / "provider-identity.sqlite"))
    ledger.prepare(
        "provider-bound-op", principal_id="principal", capability="payment",
        logical_target="merchant:1", payload={"amount": 125},
    )
    ledger.begin_attempt("provider-bound-op", "provider-a")

    with pytest.raises(PermissionError, match="provider_operation_provider_mismatch"):
        ledger.finish("provider-bound-op", "succeeded", provider="provider-b")

    still_dispatched = ledger.get("provider-bound-op")
    assert still_dispatched.status == "dispatched"
    assert still_dispatched.provider == "provider-a"
    completed = ledger.finish("provider-bound-op", "succeeded", provider="provider-a")
    assert completed.status == "succeeded"
    assert completed.provider == "provider-a"
    ledger.close()


def test_provider_ledger_rejects_unencodable_utf8_identifiers(tmp_path):
    ledger = ProviderOperationLedger(str(tmp_path / "invalid-unicode.sqlite"))
    with pytest.raises(ValueError, match="invalid_operation_id"):
        ledger.prepare(
            "bad" + chr(0xD800), principal_id="principal", capability="payment",
            logical_target="merchant:1", payload={"amount": 1},
        )
    assert ledger.get("bad") is None
    ledger.close()

@pytest.mark.parametrize(
    ("column", "value"),
    [("status", "unknown-state"), ("attempt_count", -1)],
)
def test_provider_ledger_rejects_malformed_persisted_rows(tmp_path, column, value):
    ledger = ProviderOperationLedger(str(tmp_path / "tampered-provider.sqlite"))
    ledger.prepare(
        "op-tampered", principal_id="principal", capability="payment",
        logical_target="merchant:1", payload={"amount": 1},
    )
    ledger._db.execute(
        f"UPDATE provider_operations SET {column}=? WHERE operation_id=?",
        (value, "op-tampered"),
    )

    with pytest.raises(RuntimeError, match="persisted_provider_operation_malformed"):
        ledger.get("op-tampered")
    ledger.close()



@pytest.mark.parametrize(
    ("status", "attempt_count", "provider", "receipt_digest", "reconciler_id"),
    [
        ("succeeded", 0, "", "", ""),
        ("dispatched", 1, "", "", ""),
        ("reconciled_applied", 1, "provider-a", "", "auditor"),
        ("reconciled_not_applied", 1, "provider-a", _receipt(), ""),
        ("reconciled_applied", 1, "provider-a", _receipt(), "principal"),
        ("prepared", 1, "provider-a", "", ""),
    ],
)
def test_provider_ledger_rejects_semantically_impossible_persisted_state(
    tmp_path, status, attempt_count, provider, receipt_digest, reconciler_id,
):
    ledger = ProviderOperationLedger(str(tmp_path / "semantic-state.sqlite"))
    ledger.prepare(
        "op-semantic", principal_id="principal", capability="payment",
        logical_target="merchant:1", payload={"amount": 1},
    )
    ledger._db.execute(
        "UPDATE provider_operations SET status=?, attempt_count=?, provider=?, "
        "receipt_digest=?, reconciler_id=? WHERE operation_id=?",
        (status, attempt_count, provider, receipt_digest, reconciler_id, "op-semantic"),
    )
    with pytest.raises(RuntimeError, match="persisted_provider_operation_malformed"):
        ledger.get("op-semantic")
    ledger.close()


def test_provider_ledger_rejects_malformed_transition_state(tmp_path):
    path = str(tmp_path / "malformed-transition-ledger.sqlite")
    ledger = ProviderOperationLedger(path)
    ledger.prepare(
        "operation-1", principal_id="principal-1", capability="payment",
        logical_target="provider://merchant", payload={"amount": 10},
    )
    with sqlite3.connect(path) as db:
        db.execute(
            "UPDATE provider_operations SET status=? WHERE operation_id=?",
            ("unknown-state", "operation-1"),
        )
    with pytest.raises(RuntimeError, match="persisted_provider_operation_malformed"):
        ledger.begin_attempt("operation-1", "provider-a")
    ledger.close()



def test_provider_operation_history_preserves_reconciliation_receipts_across_retry(tmp_path):
    path = str(tmp_path / "operation-event-history.sqlite")
    ledger = ProviderOperationLedger(
        path, authorize_reconciler=lambda actor, operation: actor == "independent-reviewer"
    )
    ledger.prepare(
        "history-op", principal_id="principal", capability="payment",
        logical_target="merchant:history", payload={"amount": 55},
    )
    ledger.begin_attempt("history-op", "primary")
    ledger.finish("history-op", "indeterminate", provider="primary")
    first_receipt = _receipt("provider-confirmed-no-effect")
    ledger.reconcile(
        "history-op", actor_id="independent-reviewer",
        outcome="not_applied", receipt_digest=first_receipt,
    )
    ledger.begin_attempt("history-op", "secondary")

    current = ledger.get("history-op")
    assert current.status == "dispatched"
    assert current.receipt_digest == ""
    events = ledger.history("history-op")
    assert [event["status"] for event in events] == [
        "prepared", "dispatched", "indeterminate", "reconciled_not_applied", "dispatched"
    ]
    assert events[3]["receipt_digest"] == first_receipt
    assert events[3]["reconciler_id"] == "independent-reviewer"
    assert events[4]["receipt_digest"] == ""
    assert len({event["event_digest"] for event in events}) == len(events)
    ledger.close()


def test_provider_operation_history_detects_event_tampering(tmp_path):
    path = str(tmp_path / "operation-event-tamper.sqlite")
    ledger = ProviderOperationLedger(path)
    ledger.prepare(
        "tamper-history-op", principal_id="principal", capability="chat",
        logical_target="provider:chat", payload={"message": "hello"},
    )
    ledger._db.execute(
        "UPDATE provider_operation_events SET status=? WHERE operation_id=?",
        ("succeeded", "tamper-history-op"),
    )
    with pytest.raises(RuntimeError, match="provider_operation_event_chain_integrity_failure"):
        ledger.history("tamper-history-op")
    ledger.close()

def test_provider_ledger_refuses_to_continue_a_tampered_event_chain(tmp_path):
    ledger = ProviderOperationLedger(str(tmp_path / "tampered-transition-chain.sqlite"))
    ledger.prepare(
        "tampered-transition", principal_id="principal", capability="payment",
        logical_target="merchant:1", payload={"amount": 1},
    )
    ledger._db.execute(
        "UPDATE provider_operation_events SET status=? WHERE operation_id=?",
        ("succeeded", "tampered-transition"),
    )
    with pytest.raises(RuntimeError, match="provider_operation_event_chain_integrity_failure"):
        ledger.begin_attempt("tampered-transition", "provider-a")
    ledger.close()


def test_provider_ledger_get_checks_event_tail_against_current_operation(tmp_path):
    ledger = ProviderOperationLedger(str(tmp_path / "event-tail-mismatch.sqlite"))
    ledger.prepare(
        "tail-mismatch", principal_id="principal", capability="payment",
        logical_target="merchant:1", payload={"amount": 1},
    )
    ledger.begin_attempt("tail-mismatch", "provider-a")
    ledger._db.execute(
        "UPDATE provider_operations SET provider=? WHERE operation_id=?",
        ("provider-b", "tail-mismatch"),
    )
    with pytest.raises(RuntimeError, match="provider_operation_event_state_mismatch"):
        ledger.get("tail-mismatch")
    ledger.close()


def test_provider_ledger_refuses_operation_row_without_event_chain(tmp_path):
    ledger = ProviderOperationLedger(str(tmp_path / "missing-event-chain.sqlite"))
    ledger.prepare(
        "missing-event-chain", principal_id="principal", capability="payment",
        logical_target="merchant:1", payload={"amount": 1},
    )
    ledger._db.execute(
        "DELETE FROM provider_operation_events WHERE operation_id=?",
        ("missing-event-chain",),
    )
    with pytest.raises(RuntimeError, match="provider_operation_event_chain_missing"):
        ledger.get("missing-event-chain")
    ledger.close()


def test_provider_ledger_attempt_count_must_match_dispatch_event_history(tmp_path):
    ledger = ProviderOperationLedger(str(tmp_path / "attempt-history.sqlite"))
    ledger.prepare(
        "attempt-history", principal_id="principal", capability="payment",
        logical_target="merchant:attempt-history", payload={"amount": 9},
    )
    ledger.begin_attempt("attempt-history", "primary")
    ledger.finish("attempt-history", "indeterminate", provider="primary")
    ledger._db.execute(
        "UPDATE provider_operations SET attempt_count=2 WHERE operation_id=?",
        ("attempt-history",),
    )
    with pytest.raises(RuntimeError, match="provider_operation_attempt_history_mismatch"):
        ledger.get("attempt-history")
    ledger.close()


def test_provider_ledger_rolls_back_prepare_on_base_exception(tmp_path, monkeypatch):
    ledger = ProviderOperationLedger(str(tmp_path / "prepare-base-exception.sqlite"))
    def interrupt(*_args):
        raise KeyboardInterrupt()
    monkeypatch.setattr(ledger, "_append_event", interrupt)

    with pytest.raises(KeyboardInterrupt):
        ledger.prepare(
            "base-exception-op", principal_id="principal", capability="payment",
            logical_target="merchant:base-exception", payload={"amount": 1},
        )

    assert ledger._db.in_transaction is False
    assert ledger._db.execute(
        "SELECT COUNT(*) FROM provider_operations WHERE operation_id=?",
        ("base-exception-op",),
    ).fetchone()[0] == 0
    assert ledger.get("base-exception-op") is None
    ledger.close()



def test_provider_ledger_rejects_derived_and_malformed_paths(tmp_path):
    class DerivedPath(str):
        def strip(self, *args, **kwargs):
            raise AssertionError("hostile_path_method_called")

    with pytest.raises(ValueError, match="durable_operation_ledger_path_required"):
        ProviderOperationLedger(DerivedPath(str(tmp_path / "ledger.sqlite")))
    with pytest.raises(ValueError, match="durable_operation_ledger_path_invalid_unicode"):
        ProviderOperationLedger("bad-\ud800.sqlite")



def test_provider_ledger_history_rejects_oversized_provider_identity_even_with_valid_digest(tmp_path):
    ledger = ProviderOperationLedger(str(tmp_path / "oversized-event-provider.sqlite"))
    ledger.prepare(
        "oversized-event-provider", principal_id="principal", capability="payment",
        logical_target="merchant:oversized", payload={"amount": 1},
    )
    ledger.begin_attempt("oversized-event-provider", "provider-a")
    row = ledger._db.execute(
        "SELECT event_sequence,status,provider,receipt_digest,reconciler_id,previous_event_digest "
        "FROM provider_operation_events WHERE operation_id=? AND event_sequence=2",
        ("oversized-event-provider",),
    ).fetchone()
    sequence, status, _provider, receipt, reconciler, previous = row
    payload = {
        "operation_id": "oversized-event-provider",
        "event_sequence": sequence,
        "status": status,
        "provider": "p" * 257,
        "receipt_digest": receipt,
        "reconciler_id": reconciler,
        "previous_event_digest": previous,
    }
    digest = hashlib.sha256(canonical_json_bytes(payload)).hexdigest()
    ledger._db.execute(
        "UPDATE provider_operation_events SET provider=?,event_digest=? "
        "WHERE operation_id=? AND event_sequence=2",
        (payload["provider"], digest, "oversized-event-provider"),
    )

    with pytest.raises(RuntimeError, match="provider_operation_event_chain_integrity_failure"):
        ledger.history("oversized-event-provider")
    ledger.close()



def test_provider_ledger_rejects_oversized_sqlite_path():
    with pytest.raises(ValueError, match="durable_operation_ledger_path_invalid"):
        ProviderOperationLedger("x" * 4097)


def test_provider_ledger_get_checks_record_and_events_in_one_read_transaction(tmp_path):
    ledger = ProviderOperationLedger(str(tmp_path / "read-snapshot.sqlite"))
    ledger.prepare(
        "snapshot-op", principal_id="principal", capability="payment",
        logical_target="merchant:snapshot", payload={"amount": 1},
    )
    original_history = ledger.history

    def assert_snapshot(operation_id):
        assert ledger._db.in_transaction
        return original_history(operation_id)

    ledger.history = assert_snapshot
    record = ledger.get("snapshot-op")
    assert record is not None
    assert record.status == "prepared"
    assert not ledger._db.in_transaction
    ledger.close()


@pytest.mark.parametrize("operation", ["begin_attempt", "finish"])
def test_provider_ledger_transition_rolls_back_record_and_event_on_append_failure(
    tmp_path, monkeypatch, operation,
):
    ledger = ProviderOperationLedger(str(tmp_path / f"transition-{operation}-rollback.sqlite"))
    ledger.prepare(
        "rollback-transition", principal_id="principal", capability="payment",
        logical_target="merchant:rollback", payload={"amount": 7},
    )
    if operation == "finish":
        ledger.begin_attempt("rollback-transition", "provider-a")

    before_record = ledger._db.execute(
        "SELECT status,attempt_count,provider,receipt_digest,reconciler_id "
        "FROM provider_operations WHERE operation_id=?", ("rollback-transition",),
    ).fetchone()
    before_events = ledger._db.execute(
        "SELECT event_sequence,status,provider,receipt_digest,reconciler_id,event_digest "
        "FROM provider_operation_events WHERE operation_id=? ORDER BY event_sequence",
        ("rollback-transition",),
    ).fetchall()

    def reject_append(*_args):
        raise sqlite3.IntegrityError("provider_event_append_rejected")

    monkeypatch.setattr(ledger, "_append_event", reject_append)
    with pytest.raises(sqlite3.IntegrityError, match="provider_event_append_rejected"):
        if operation == "begin_attempt":
            ledger.begin_attempt("rollback-transition", "provider-a")
        else:
            ledger.finish("rollback-transition", "succeeded", provider="provider-a")

    assert ledger._db.in_transaction is False
    assert ledger._db.execute(
        "SELECT status,attempt_count,provider,receipt_digest,reconciler_id "
        "FROM provider_operations WHERE operation_id=?", ("rollback-transition",),
    ).fetchone() == before_record
    assert ledger._db.execute(
        "SELECT event_sequence,status,provider,receipt_digest,reconciler_id,event_digest "
        "FROM provider_operation_events WHERE operation_id=? ORDER BY event_sequence",
        ("rollback-transition",),
    ).fetchall() == before_events
    assert ledger.get("rollback-transition").status == before_record[0]
    ledger.close()


def test_provider_ledger_serializes_competing_dispatches_across_connections(tmp_path):
    import threading

    path = str(tmp_path / "cross-connection-dispatch.sqlite")
    first = ProviderOperationLedger(path)
    second = ProviderOperationLedger(path)
    first.prepare(
        "cross-connection-op", principal_id="principal", capability="payment",
        logical_target="merchant:cross-connection", payload={"amount": 11},
    )

    barrier = threading.Barrier(2, timeout=5)
    successes = []
    failures = []
    lock = threading.Lock()

    def dispatch(ledger, provider):
        try:
            barrier.wait()
            result = ledger.begin_attempt("cross-connection-op", provider)
            with lock:
                successes.append(result)
        except Exception as exc:
            with lock:
                failures.append(exc)

    threads = [
        threading.Thread(target=dispatch, args=(first, "provider-a")),
        threading.Thread(target=dispatch, args=(second, "provider-b")),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=8)

    assert not any(thread.is_alive() for thread in threads)
    assert len(successes) == 1
    assert len(failures) == 1
    assert isinstance(failures[0], RuntimeError)
    assert str(failures[0]) == "provider_operation_state_conflict"

    current = first.get("cross-connection-op")
    assert current is not None
    assert current.status == "dispatched"
    assert current.attempt_count == 1
    assert current.provider in {"provider-a", "provider-b"}
    assert [event["status"] for event in first.history("cross-connection-op")] == [
        "prepared", "dispatched"
    ]
    first.close()
    second.close()


def test_transactional_reconciler_authority_shares_revocation_order_with_transition(tmp_path):
    import sqlite3
    import threading
    from concurrent.futures import ThreadPoolExecutor

    path = str(tmp_path / "transactional-reconciler-authority.sqlite")
    setup = sqlite3.connect(path)
    setup.execute(
        "CREATE TABLE reconciler_authority (actor_id TEXT PRIMARY KEY, active INTEGER NOT NULL)"
    )
    setup.execute("INSERT INTO reconciler_authority VALUES ('auditor', 1)")
    setup.commit()
    setup.close()

    entered = threading.Event()
    release = threading.Event()

    def authorize(db, actor, _operation):
        row = db.execute(
            "SELECT active FROM reconciler_authority WHERE actor_id=?", (actor,),
        ).fetchone()
        entered.set()
        assert release.wait(timeout=5)
        return row == (1,)

    ledger = ProviderOperationLedger(
        path, authorize_reconciler_transaction=authorize,
    )
    ledger.prepare(
        "op-atomic-revoke", principal_id="principal", capability="payment",
        logical_target="merchant:atomic", payload={"amount": 5},
    )
    ledger.begin_attempt("op-atomic-revoke", "primary")
    ledger.finish("op-atomic-revoke", "indeterminate", provider="primary")

    def reconcile():
        return ledger.reconcile(
            "op-atomic-revoke", actor_id="auditor",
            outcome="applied", receipt_digest=_receipt("atomic-receipt"),
        )

    def revoke():
        assert entered.wait(timeout=5)
        db = sqlite3.connect(path, timeout=5, isolation_level=None)
        try:
            db.execute("BEGIN IMMEDIATE")
            db.execute("UPDATE reconciler_authority SET active=0 WHERE actor_id='auditor'")
            db.execute("COMMIT")
        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        reconciliation = pool.submit(reconcile)
        revocation = pool.submit(revoke)
        assert entered.wait(timeout=5)
        release.set()
        result = reconciliation.result(timeout=5)
        revocation.result(timeout=5)

    assert result.status == "reconciled_applied"
    assert ledger.get("op-atomic-revoke").status == "reconciled_applied"
    ledger.close()

    # A subsequent reconciliation observes the committed revocation.
    reopened = ProviderOperationLedger(
        path,
        authorize_reconciler_transaction=lambda db, actor, _operation: (
            db.execute(
                "SELECT active FROM reconciler_authority WHERE actor_id=?", (actor,),
            ).fetchone() == (1,)
        ),
    )
    reopened.prepare(
        "op-revoked", principal_id="principal", capability="payment",
        logical_target="merchant:revoked", payload={"amount": 6},
    )
    reopened.begin_attempt("op-revoked", "primary")
    reopened.finish("op-revoked", "indeterminate", provider="primary")
    with pytest.raises(PermissionError, match="provider_reconciliation_not_authorized"):
        reopened.reconcile(
            "op-revoked", actor_id="auditor", outcome="not_applied",
            receipt_digest=_receipt("revoked-receipt"),
        )
    reopened.close()



@pytest.mark.parametrize(
    "authority_result",
    [False, 1, None],
)
def test_transactional_reconciler_authority_denial_leaves_operation_unchanged(
    tmp_path, authority_result,
):
    path = str(tmp_path / f"transactional-authority-denied-{authority_result}.sqlite")
    ledger = ProviderOperationLedger(
        path,
        authorize_reconciler_transaction=lambda _db, _actor, _operation: authority_result,
    )
    ledger.prepare(
        "denied-reconcile", principal_id="principal", capability="payment",
        logical_target="merchant:denied", payload={"amount": 3},
    )
    ledger.begin_attempt("denied-reconcile", "primary")
    ledger.finish("denied-reconcile", "indeterminate", provider="primary")
    before = ledger.get("denied-reconcile")
    before_events = ledger.history("denied-reconcile")

    with pytest.raises(PermissionError, match="provider_reconciliation_not_authorized"):
        ledger.reconcile(
            "denied-reconcile", actor_id="auditor", outcome="applied",
            receipt_digest=_receipt("denied-receipt"),
        )

    assert ledger._db.in_transaction is False
    assert ledger.get("denied-reconcile") == before
    assert ledger.history("denied-reconcile") == before_events
    ledger.close()


def test_transactional_reconciliation_rolls_back_record_and_event_if_append_fails(
    tmp_path, monkeypatch,
):
    ledger = ProviderOperationLedger(
        str(tmp_path / "transactional-reconcile-append-failure.sqlite"),
        authorize_reconciler_transaction=lambda _db, _actor, _operation: True,
    )
    ledger.prepare(
        "reconcile-append-failure", principal_id="principal", capability="payment",
        logical_target="merchant:append-failure", payload={"amount": 4},
    )
    ledger.begin_attempt("reconcile-append-failure", "primary")
    ledger.finish("reconcile-append-failure", "indeterminate", provider="primary")
    before = ledger.get("reconcile-append-failure")
    before_events = ledger.history("reconcile-append-failure")

    def reject_append(*_args):
        raise sqlite3.IntegrityError("reconciliation_event_append_rejected")

    monkeypatch.setattr(ledger, "_append_event", reject_append)
    with pytest.raises(sqlite3.IntegrityError, match="reconciliation_event_append_rejected"):
        ledger.reconcile(
            "reconcile-append-failure", actor_id="auditor", outcome="not_applied",
            receipt_digest=_receipt("append-failure-receipt"),
        )

    assert ledger._db.in_transaction is False
    assert ledger.get("reconcile-append-failure") == before
    assert ledger.history("reconcile-append-failure") == before_events
    ledger.close()


def test_strict_reconciliation_requires_transactional_authority(tmp_path):
    path = str(tmp_path / "strict-reconciliation.sqlite")
    with pytest.raises(
        ValueError, match="transactional_reconciler_authority_required"
    ):
        ProviderOperationLedger(path, require_transactional_reconciliation=True)

    with pytest.raises(
        ValueError, match="transactional_reconciler_authority_required"
    ):
        ProviderOperationLedger(
            path,
            authorize_reconciler=lambda actor, operation: True,
            require_transactional_reconciliation=True,
        )


def test_strict_reconciliation_uses_authority_inside_ledger_transaction(tmp_path):
    observed = []

    def authorize(db, actor, operation):
        observed.append((db.in_transaction, actor, operation))
        return actor == "independent-reviewer"

    ledger = ProviderOperationLedger(
        str(tmp_path / "strict-transactional-reconciliation.sqlite"),
        authorize_reconciler_transaction=authorize,
        require_transactional_reconciliation=True,
    )
    ledger.prepare(
        "strict-op", principal_id="principal", capability="payment",
        logical_target="merchant:strict", payload={"amount": 42},
    )
    ledger.begin_attempt("strict-op", "provider-a")
    ledger.finish("strict-op", "indeterminate", provider="provider-a")

    with pytest.raises(PermissionError, match="provider_reconciliation_not_authorized"):
        ledger.reconcile(
            "strict-op", actor_id="untrusted-reviewer",
            outcome="not_applied", receipt_digest=_receipt("strict-denied"),
        )
    assert ledger.get("strict-op").status == "indeterminate"

    reconciled = ledger.reconcile(
        "strict-op", actor_id="independent-reviewer",
        outcome="not_applied", receipt_digest=_receipt("strict-accepted"),
    )
    assert reconciled.status == "reconciled_not_applied"
    assert observed == [
        (True, "untrusted-reviewer", "strict-op"),
        (True, "independent-reviewer", "strict-op"),
    ]
    ledger.close()


@pytest.mark.parametrize("value", [None, 0, 1, "true"])
def test_strict_reconciliation_policy_requires_exact_boolean(tmp_path, value):
    with pytest.raises(ValueError, match="invalid_transactional_reconciliation_policy"):
        ProviderOperationLedger(
            str(tmp_path / "strict-policy.sqlite"),
            authorize_reconciler_transaction=lambda db, actor, operation: True,
            require_transactional_reconciliation=value,
        )


def test_transactional_reconciler_side_effects_roll_back_when_authority_denies(tmp_path):
    path = str(tmp_path / "transactional-authority-rollback.sqlite")
    with sqlite3.connect(path) as db:
        db.execute(
            "CREATE TABLE authority_audit (actor_id TEXT NOT NULL, operation_id TEXT NOT NULL)"
        )

    def authorize(db, actor, operation):
        db.execute(
            "INSERT INTO authority_audit (actor_id, operation_id) VALUES (?, ?)",
            (actor, operation),
        )
        return False

    ledger = ProviderOperationLedger(
        path,
        authorize_reconciler_transaction=authorize,
        require_transactional_reconciliation=True,
    )
    ledger.prepare(
        "rollback-op", principal_id="principal", capability="payment",
        logical_target="merchant:rollback", payload={"amount": 7},
    )
    ledger.begin_attempt("rollback-op", "provider-a")
    ledger.finish("rollback-op", "indeterminate", provider="provider-a")

    with pytest.raises(PermissionError, match="provider_reconciliation_not_authorized"):
        ledger.reconcile(
            "rollback-op", actor_id="reviewer",
            outcome="not_applied", receipt_digest=_receipt("denied-review"),
        )

    with sqlite3.connect(path) as db:
        assert db.execute("SELECT * FROM authority_audit").fetchall() == []
    assert ledger.get("rollback-op").status == "indeterminate"
    assert ledger.history("rollback-op")[-1]["status"] == "indeterminate"
    ledger.close()



def _signed_provider_receipt(ledger, operation_id, *, outcome="applied", result_sha256=None, clock=None):
    provider = "provider-receipt-test"
    execution_id = "runtime-execution-77"
    recovery_epoch = 12
    now = 1_800_000_000
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    key = ProviderReceiptKey(provider, "provider-key", 3, public)
    record = ledger.get(operation_id)
    request_digest = record.request_digest
    result_digest = result_sha256 or hashlib.sha256(b"independently-observed-result").hexdigest()
    unsigned = ProviderEffectReceipt(
        provider, "provider-key", 3, operation_id, request_digest,
        result_digest, execution_id, recovery_epoch, outcome,
        now - 5, now + 60, b"\x00" * 64,
    )
    receipt = replace(unsigned, signature=private.sign(unsigned.statement()))
    trust = ProviderReceiptTrustStore((key,), clock=clock or (lambda: now))
    return receipt, trust, (execution_id, recovery_epoch), result_digest

def test_strict_provider_receipt_completion_persists_signed_envelope_and_reopens(tmp_path):
    path = tmp_path / "strict-provider-receipt.sqlite"
    # First create the operation so its canonical request digest is available.
    bootstrap = ProviderOperationLedger(str(path))
    bootstrap.prepare(
        "receipt-op", principal_id="principal", capability="payment",
        logical_target="merchant:receipt", payload={"amount": 91},
    )
    bootstrap.begin_attempt("receipt-op", "provider-receipt-test")
    receipt, trust, context, result_digest = _signed_provider_receipt(
        bootstrap, "receipt-op",
    )
    bootstrap.close()

    ledger = ProviderOperationLedger(
        str(path),
        provider_receipt_trust_store=trust,
        provider_execution_context=lambda _operation_id: context,
        require_provider_receipts=True,
    )
    completed = ledger.finish_with_provider_receipt(
        "receipt-op", receipt, expected_result_sha256=result_digest,
    )
    assert completed.status == "succeeded"
    envelope = ledger.get_provider_receipt_envelope("receipt-op")
    assert envelope is not None
    assert envelope["signature_hex"] == receipt.signature.hex()
    assert envelope["operation_id"] == "receipt-op"
    ledger.close()

    reopened = ProviderOperationLedger(
        str(path),
        provider_receipt_trust_store=trust,
        provider_execution_context=lambda _operation_id: context,
        require_provider_receipts=True,
    )
    assert reopened.get_provider_receipt_envelope("receipt-op", attempt_count=1) == envelope
    assert reopened.get("receipt-op").status == "succeeded"
    reopened.close()


def test_strict_provider_receipt_policy_blocks_unsigned_success_path(tmp_path):
    path = tmp_path / "strict-provider-receipt-required.sqlite"
    bootstrap = ProviderOperationLedger(str(path))
    bootstrap.prepare(
        "receipt-required", principal_id="principal", capability="payment",
        logical_target="merchant:required", payload={"amount": 4},
    )
    bootstrap.begin_attempt("receipt-required", "provider-receipt-test")
    bootstrap.close()
    now = 1_800_000_000
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    trust = ProviderReceiptTrustStore(
        (ProviderReceiptKey("provider-receipt-test", "provider-key", 3, public),),
        clock=lambda: now,
    )
    ledger = ProviderOperationLedger(
        str(path), provider_receipt_trust_store=trust,
        provider_execution_context=lambda _operation_id: ("runtime-execution-77", 12),
        require_provider_receipts=True,
    )
    with pytest.raises(PermissionError, match="signed_provider_effect_receipt_required"):
        ledger.finish("receipt-required", "succeeded", provider="provider-receipt-test")
    assert ledger.get("receipt-required").status == "dispatched"
    ledger.close()


def test_provider_receipt_result_digest_and_runtime_context_are_authoritative(tmp_path):
    path = tmp_path / "provider-receipt-bindings.sqlite"
    bootstrap = ProviderOperationLedger(str(path))
    bootstrap.prepare(
        "receipt-binding", principal_id="principal", capability="payment",
        logical_target="merchant:binding", payload={"amount": 8},
    )
    bootstrap.begin_attempt("receipt-binding", "provider-receipt-test")
    receipt, trust, _context, result_digest = _signed_provider_receipt(
        bootstrap, "receipt-binding",
    )
    bootstrap.close()

    ledger = ProviderOperationLedger(
        str(path), provider_receipt_trust_store=trust,
        provider_execution_context=lambda _operation_id: ("different-execution", 12),
        require_provider_receipts=True,
    )
    with pytest.raises(PermissionError, match="provider_effect_receipt_verification_failed"):
        ledger.finish_with_provider_receipt(
            "receipt-binding", receipt, expected_result_sha256=result_digest,
        )
    assert ledger.get("receipt-binding").status == "dispatched"
    ledger.close()

    # A separate, correctly bound runtime still rejects a substituted result digest.
    ledger = ProviderOperationLedger(
        str(path), provider_receipt_trust_store=trust,
        provider_execution_context=lambda _operation_id: ("runtime-execution-77", 12),
        require_provider_receipts=True,
    )
    with pytest.raises(PermissionError, match="provider_effect_receipt_verification_failed"):
        ledger.finish_with_provider_receipt(
            "receipt-binding", receipt,
            expected_result_sha256=hashlib.sha256(b"substituted").hexdigest(),
        )
    assert ledger.get("receipt-binding").status == "dispatched"
    ledger.close()


def test_provider_receipt_and_ledger_transition_roll_back_together_on_event_failure(tmp_path, monkeypatch):
    path = tmp_path / "provider-receipt-atomicity.sqlite"
    bootstrap = ProviderOperationLedger(str(path))
    bootstrap.prepare(
        "receipt-atomic", principal_id="principal", capability="payment",
        logical_target="merchant:atomic", payload={"amount": 15},
    )
    bootstrap.begin_attempt("receipt-atomic", "provider-receipt-test")
    receipt, trust, context, result_digest = _signed_provider_receipt(
        bootstrap, "receipt-atomic",
    )
    bootstrap.close()

    ledger = ProviderOperationLedger(
        str(path), provider_receipt_trust_store=trust,
        provider_execution_context=lambda _operation_id: context,
        require_provider_receipts=True,
    )
    def reject_append(*_args):
        raise sqlite3.IntegrityError("provider_receipt_event_append_rejected")
    monkeypatch.setattr(ledger, "_append_event", reject_append)
    with pytest.raises(sqlite3.IntegrityError, match="provider_receipt_event_append_rejected"):
        ledger.finish_with_provider_receipt(
            "receipt-atomic", receipt, expected_result_sha256=result_digest,
        )
    assert ledger.get("receipt-atomic").status == "dispatched"
    assert ledger.get_provider_receipt_envelope("receipt-atomic") is None
    assert ledger._db.in_transaction is False
    ledger.close()


def test_signed_provider_no_effect_receipt_allows_new_attempt_without_replaying_old_receipt(tmp_path):
    path = tmp_path / "provider-receipt-no-effect.sqlite"
    bootstrap = ProviderOperationLedger(str(path))
    bootstrap.prepare(
        "receipt-no-effect", principal_id="principal", capability="payment",
        logical_target="merchant:no-effect", payload={"amount": 2},
    )
    bootstrap.begin_attempt("receipt-no-effect", "provider-receipt-test")
    receipt, trust, context, result_digest = _signed_provider_receipt(
        bootstrap, "receipt-no-effect", outcome="not_applied",
    )
    bootstrap.close()

    ledger = ProviderOperationLedger(
        str(path), provider_receipt_trust_store=trust,
        provider_execution_context=lambda _operation_id: context,
        require_provider_receipts=True,
    )
    result = ledger.finish_with_provider_receipt(
        "receipt-no-effect", receipt, expected_result_sha256=result_digest,
    )
    assert result.status == "not_applied"
    ledger.begin_attempt("receipt-no-effect", "secondary-provider")
    assert ledger.get("receipt-no-effect").attempt_count == 2
    assert ledger.get_provider_receipt_envelope(
        "receipt-no-effect", attempt_count=1,
    )["outcome"] == "not_applied"
    assert ledger.get_provider_receipt_envelope(
        "receipt-no-effect", attempt_count=2,
    ) is None
    ledger.close()



@pytest.mark.parametrize(
    ("outcome", "expected_status"),
    [
        ("applied", "reconciled_applied"),
        ("not_applied", "reconciled_not_applied"),
    ],
)
def test_indeterminate_strict_attempt_accepts_late_independent_provider_proof(
    tmp_path, outcome, expected_status,
):
    now = 1_800_000_000
    provider_private = Ed25519PrivateKey.generate()
    verifier_private = Ed25519PrivateKey.generate()

    def public_bytes(private):
        return private.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )

    provider_store = ProviderReceiptTrustStore(
        (ProviderReceiptKey("provider-a", "provider-key", 1, public_bytes(provider_private)),),
        clock=lambda: now,
    )
    verifier_store = VerifierTrustStore(
        (VerifierKey("verifier-a", "verifier-key", 1, public_bytes(verifier_private)),),
        clock=lambda: now,
    )
    task_digest = hashlib.sha256(b"immutable-task").hexdigest()
    result_digest = hashlib.sha256(b"observed-provider-result").hexdigest()
    execution_context = ("execution-late", 9)

    ledger = ProviderOperationLedger(
        str(tmp_path / f"late-proof-{outcome}.sqlite"),
        provider_receipt_trust_store=provider_store,
        provider_execution_context=lambda _operation: execution_context,
        require_provider_receipts=True,
        verifier_attestation_trust_store=verifier_store,
        verifier_task_digest=lambda _operation: task_digest,
        require_independent_verifier_attestations=True,
    )
    try:
        ledger.prepare(
            "late-proof-operation",
            principal_id="principal-1",
            capability="external_effect",
            logical_target="provider-a:resource",
            payload={"amount": 17},
        )
        ledger.begin_attempt("late-proof-operation", "provider-a")
        ledger.finish(
            "late-proof-operation", "indeterminate", provider="provider-a",
        )
        current = ledger.get("late-proof-operation")

        unsigned_receipt = ProviderEffectReceipt(
            provider_id="provider-a",
            key_id="provider-key",
            key_version=1,
            operation_id=current.operation_id,
            request_sha256=current.request_digest,
            result_sha256=result_digest,
            execution_id=execution_context[0],
            recovery_epoch=execution_context[1],
            outcome=outcome,
            issued_at=now - 5,
            expires_at=now + 60,
            signature=b"\x00" * 64,
        )
        receipt = replace(
            unsigned_receipt,
            signature=provider_private.sign(unsigned_receipt.statement()),
        )
        assessment_digest = provider_effect_assessment_digest(receipt)
        unsigned_attestation = VerifierAttestation(
            verifier_id="verifier-a",
            key_id="verifier-key",
            key_version=1,
            task_sha256=task_digest,
            assessments_sha256=assessment_digest,
            execution_id=execution_context[0],
            recovery_epoch=execution_context[1],
            issued_at=now - 5,
            expires_at=now + 60,
            verdict=True,
            signature=b"\x00" * 64,
        )
        attestation = replace(
            unsigned_attestation,
            signature=verifier_private.sign(unsigned_attestation.statement()),
        )

        reconciled = ledger.finish_with_provider_receipt(
            "late-proof-operation",
            receipt,
            expected_result_sha256=result_digest,
            verifier_attestation=attestation,
        )
        assert reconciled.status == expected_status
        assert ledger.get("late-proof-operation").status == expected_status
        assert ledger.get_provider_receipt_envelope(
            "late-proof-operation", attempt_count=1,
        )["outcome"] == outcome
        stored_attestation = ledger.get_provider_independent_attestation_envelope(
            "late-proof-operation", attempt_count=1,
        )
        assert stored_attestation["verifier_id"] == "verifier-a"
        assert ledger.history("late-proof-operation")[-1]["status"] == expected_status
    finally:
        ledger.close()


def test_provider_receipt_verification_callbacks_run_outside_ledger_lock_and_transaction(tmp_path):
    path = tmp_path / "provider-receipt-callback-isolation.sqlite"
    bootstrap = ProviderOperationLedger(str(path))
    bootstrap.prepare(
        "callback-isolation", principal_id="principal", capability="payment",
        logical_target="merchant:callback", payload={"amount": 21},
    )
    bootstrap.begin_attempt("callback-isolation", "provider-receipt-test")
    holder = {}
    now = 1_800_000_000

    def assert_outside_ledger():
        ledger = holder["ledger"]
        assert not ledger._lock._is_owned()
        assert ledger._db.in_transaction is False

    def trust_clock():
        assert_outside_ledger()
        return now

    receipt, trust, context, result_digest = _signed_provider_receipt(
        bootstrap, "callback-isolation", clock=trust_clock,
    )
    bootstrap.close()

    context_calls = []
    def execution_context(_operation_id):
        assert_outside_ledger()
        context_calls.append(True)
        return context

    ledger = ProviderOperationLedger(
        str(path),
        provider_receipt_trust_store=trust,
        provider_execution_context=execution_context,
        require_provider_receipts=True,
    )
    holder["ledger"] = ledger
    result = ledger.finish_with_provider_receipt(
        "callback-isolation", receipt, expected_result_sha256=result_digest,
    )
    assert result.status == "succeeded"
    assert len(context_calls) == 2
    assert ledger._db.in_transaction is False
    ledger.close()


def test_provider_receipt_compare_and_commit_rejects_concurrent_operation_change(tmp_path):
    path = tmp_path / "provider-receipt-concurrent-change.sqlite"
    bootstrap = ProviderOperationLedger(str(path))
    bootstrap.prepare(
        "concurrent-receipt", principal_id="principal", capability="payment",
        logical_target="merchant:concurrent", payload={"amount": 22},
    )
    bootstrap.begin_attempt("concurrent-receipt", "provider-receipt-test")
    receipt, base_trust, context, result_digest = _signed_provider_receipt(
        bootstrap, "concurrent-receipt",
    )
    bootstrap.close()

    second = ProviderOperationLedger(str(path))
    changed = {"done": False}
    now = 1_800_000_000
    def trust_clock():
        if not changed["done"]:
            changed["done"] = True
            second.finish(
                "concurrent-receipt", "indeterminate",
                provider="provider-receipt-test",
            )
        return now

    # Rebuild the trust store with the same pinned public key and a callback
    # that commits a competing state transition during proof verification.
    key = ProviderReceiptKey(
        receipt.provider_id, receipt.key_id, receipt.key_version,
        base_trust._keys[(receipt.provider_id, receipt.key_id, receipt.key_version)].public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        ),
    )
    trust = ProviderReceiptTrustStore((key,), clock=trust_clock)
    ledger = ProviderOperationLedger(
        str(path),
        provider_receipt_trust_store=trust,
        provider_execution_context=lambda _operation_id: context,
        require_provider_receipts=True,
    )
    with pytest.raises(RuntimeError, match="provider_operation_changed_during_receipt_verification"):
        ledger.finish_with_provider_receipt(
            "concurrent-receipt", receipt, expected_result_sha256=result_digest,
        )
    assert ledger.get("concurrent-receipt").status == "indeterminate"
    assert ledger.get_provider_receipt_envelope("concurrent-receipt") is None
    ledger.close()
    second.close()


def test_strict_receipt_policy_allows_only_locally_proven_pre_call_cancellations(tmp_path):
    path = tmp_path / "strict-pre-call-cancellation.sqlite"
    bootstrap = ProviderOperationLedger(str(path))
    bootstrap.prepare(
        "strict-prepared", principal_id="principal", capability="payment",
        logical_target="merchant:prepared", payload={"amount": 1},
    )
    bootstrap.prepare(
        "strict-dispatch", principal_id="principal", capability="payment",
        logical_target="merchant:dispatch", payload={"amount": 2},
    )
    bootstrap.begin_attempt("strict-dispatch", "provider-receipt-test")
    bootstrap.close()

    now = 1_800_000_000
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    trust = ProviderReceiptTrustStore(
        (ProviderReceiptKey("provider-receipt-test", "provider-key", 3, public),),
        clock=lambda: now,
    )
    ledger = ProviderOperationLedger(
        str(path),
        provider_receipt_trust_store=trust,
        provider_execution_context=lambda _operation_id: ("execution-1", 0),
        require_provider_receipts=True,
    )
    try:
        prepared = ledger.cancel_prepared("strict-prepared")
        assert prepared.status == "not_dispatched"
        assert prepared.attempt_count == 0
        assert prepared.provider == ""

        reserved = ledger.cancel_dispatch(
            "strict-dispatch", provider="provider-receipt-test",
        )
        assert reserved.status == "not_applied"
        assert reserved.attempt_count == 1
        assert reserved.provider == "provider-receipt-test"
        assert ledger.get_provider_receipt_envelope("strict-dispatch") is None
    finally:
        ledger.close()
