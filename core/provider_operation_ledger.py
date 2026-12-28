"""Durable idempotency and effect-state ledger for external provider operations.

A dispatched operation is never assumed to have failed merely because its
caller lost the response. The SQLite record survives process restart and keeps
indeterminate effects fenced until an explicit reconciliation decision.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass
from threading import RLock
from typing import Any, Callable

from .canonical_digest import canonical_json_bytes
from .provider_receipt import ProviderEffectReceipt, ProviderReceiptTrustStore
from .verifier_attestation import VerifierAttestation, VerifierTrustStore
from .provider_proof_bundle import ProviderEffectProofBundle, verify_provider_effect_proof

from .sqlite_utils import enable_wal


@dataclass(frozen=True)
class ProviderOperation:
    operation_id: str
    principal_id: str
    capability: str
    logical_target: str
    request_digest: str
    status: str
    attempt_count: int
    provider: str
    receipt_digest: str
    reconciler_id: str


class ProviderOperationLedger:
    """SQLite-backed operation journal; it stores digests, not provider payloads."""

    _STATES = frozenset({
        "prepared", "not_dispatched", "dispatched", "succeeded", "not_applied", "indeterminate",
        "reconciled_not_applied", "reconciled_applied",
    })

    def __init__(
        self,
        path: str,
        *,
        authorize_reconciler: Callable[[str, str], bool] | None = None,
        authorize_reconciler_transaction: Callable[[sqlite3.Connection, str, str], bool] | None = None,
        require_transactional_reconciliation: bool = False,
        provider_receipt_trust_store: ProviderReceiptTrustStore | None = None,
        provider_execution_context: Callable[[str], tuple[str, int]] | None = None,
        require_provider_receipts: bool = False,
        verifier_attestation_trust_store: VerifierTrustStore | None = None,
        verifier_task_digest: Callable[[str], str] | None = None,
        require_independent_verifier_attestations: bool = False,
    ) -> None:
        if type(require_transactional_reconciliation) is not bool:
            raise ValueError("invalid_transactional_reconciliation_policy")
        if type(require_provider_receipts) is not bool:
            raise ValueError("invalid_provider_receipt_policy")
        if type(require_independent_verifier_attestations) is not bool:
            raise ValueError("invalid_independent_verifier_policy")
        if require_independent_verifier_attestations and (
            not require_provider_receipts
            or type(verifier_attestation_trust_store) is not VerifierTrustStore
            or not callable(verifier_task_digest)
        ):
            raise ValueError("independent_verifier_context_required")
        if not require_independent_verifier_attestations and (
            verifier_attestation_trust_store is not None or verifier_task_digest is not None
        ):
            raise ValueError("independent_verifier_configuration_requires_strict_policy")
        if require_provider_receipts and (
            type(provider_receipt_trust_store) is not ProviderReceiptTrustStore
            or not callable(provider_execution_context)
        ):
            raise ValueError("provider_receipt_verification_context_required")
        if not require_provider_receipts and (
            provider_receipt_trust_store is not None or provider_execution_context is not None
        ):
            raise ValueError("provider_receipt_configuration_requires_strict_policy")
        if require_transactional_reconciliation and authorize_reconciler_transaction is None:
            raise ValueError("transactional_reconciler_authority_required")
        if type(path) is not str or not path.strip() or path == ":memory:":
            raise ValueError("durable_operation_ledger_path_required")
        try:
            path_length = len(path.encode("utf-8"))
        except UnicodeEncodeError:
            raise ValueError("durable_operation_ledger_path_invalid_unicode") from None
        if path_length > 4096:
            raise ValueError("durable_operation_ledger_path_invalid")
        if authorize_reconciler is not None and authorize_reconciler_transaction is not None:
            raise ValueError("choose_one_reconciler_authority")
        if authorize_reconciler_transaction is not None and not callable(authorize_reconciler_transaction):
            raise TypeError("transactional_reconciler_authority_required")
        self._require_provider_receipts = require_provider_receipts
        self._provider_receipt_trust_store = provider_receipt_trust_store
        self._provider_execution_context = provider_execution_context
        self._require_independent_verifier_attestations = require_independent_verifier_attestations
        self._verifier_attestation_trust_store = verifier_attestation_trust_store
        self._verifier_task_digest = verifier_task_digest
        self._authorize_reconciler = authorize_reconciler
        self._authorize_reconciler_transaction = authorize_reconciler_transaction
        self._lock = RLock()
        self._closed = False
        self._db = sqlite3.connect(path, timeout=30, isolation_level=None, check_same_thread=False)
        enable_wal(self._db)
        self._db.execute("PRAGMA synchronous=FULL")
        self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS provider_operations (
                operation_id TEXT PRIMARY KEY,
                principal_id TEXT NOT NULL,
                capability TEXT NOT NULL,
                logical_target TEXT NOT NULL,
                request_digest TEXT NOT NULL,
                status TEXT NOT NULL,
                attempt_count INTEGER NOT NULL DEFAULT 0,
                provider TEXT NOT NULL DEFAULT '',
                receipt_digest TEXT NOT NULL DEFAULT '',
                reconciler_id TEXT NOT NULL DEFAULT ''
            )
            """
        )

        self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS provider_operation_events (
                operation_id TEXT NOT NULL,
                event_sequence INTEGER NOT NULL,
                status TEXT NOT NULL,
                provider TEXT NOT NULL,
                receipt_digest TEXT NOT NULL,
                reconciler_id TEXT NOT NULL,
                previous_event_digest TEXT NOT NULL,
                event_digest TEXT NOT NULL,
                PRIMARY KEY(operation_id, event_sequence)
            )
            """
        )

        self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS provider_independent_attestations (
                operation_id TEXT NOT NULL,
                attempt_count INTEGER NOT NULL,
                attestation_digest TEXT NOT NULL,
                receipt_digest TEXT NOT NULL,
                envelope_json TEXT NOT NULL,
                PRIMARY KEY(operation_id, attempt_count)
            )
            """
        )

        self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS provider_effect_receipts (
                operation_id TEXT NOT NULL,
                attempt_count INTEGER NOT NULL,
                receipt_digest TEXT NOT NULL,
                envelope_json TEXT NOT NULL,
                PRIMARY KEY(operation_id, attempt_count)
            )
            """
        )

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("provider_operation_ledger_closed")

    @property
    def requires_provider_receipts(self) -> bool:
        return self._require_provider_receipts

    @property
    def requires_independent_verifier_attestations(self) -> bool:
        return self._require_independent_verifier_attestations

    @staticmethod
    def _text(value: str, field: str, limit: int = 256) -> str:
        if type(value) is not str or not value.strip():
            raise ValueError(f"invalid_{field}")
        try:
            encoded_length = len(value.encode("utf-8"))
        except UnicodeEncodeError:
            raise ValueError(f"invalid_{field}") from None
        if encoded_length > limit:
            raise ValueError(f"invalid_{field}")
        return value

    @staticmethod
    def _digest_request(principal_id: str, capability: str, target: str, payload: Any) -> str:
        try:
            canonical = canonical_json_bytes(
                {"principal_id": principal_id, "capability": capability,
                 "logical_target": target, "payload": payload}
            )
        except (TypeError, ValueError) as exc:
            raise ValueError("provider_payload_not_canonicalizable") from exc
        return hashlib.sha256(canonical).hexdigest()

    @classmethod
    def _record(cls, row) -> ProviderOperation:
        if type(row) is not tuple or len(row) != 10:
            raise RuntimeError("persisted_provider_operation_malformed")
        (
            operation_id, principal_id, capability, logical_target, request_digest,
            status, attempt_count, provider, receipt_digest, reconciler_id,
        ) = row
        try:
            cls._text(operation_id, "operation_id", 128)
            cls._text(principal_id, "principal_id")
            cls._text(capability, "capability")
            cls._text(logical_target, "logical_target")
            if (
                type(request_digest) is not str
                or len(request_digest) != 64
                or any(ch not in "0123456789abcdef" for ch in request_digest)
                or type(status) is not str
                or status not in cls._STATES
                or type(attempt_count) is not int
                or attempt_count < 0
                or type(provider) is not str
                or type(receipt_digest) is not str
                or type(reconciler_id) is not str
            ):
                raise ValueError("invalid_persisted_provider_operation")
            if provider:
                cls._text(provider, "provider")
            if receipt_digest and (
                len(receipt_digest) != 64
                or any(ch not in "0123456789abcdef" for ch in receipt_digest)
            ):
                raise ValueError("invalid_persisted_receipt_digest")
            if reconciler_id:
                cls._text(reconciler_id, "reconciler_id")

            # Validate the persisted state tuple as a whole, not only its
            # individual column types. A syntactically valid row must not
            # manufacture a terminal or retryable operation without the
            # dispatch evidence required by that state.
            has_dispatch = attempt_count >= 1 and bool(provider)
            has_reconciliation = (
                bool(receipt_digest) and bool(reconciler_id)
                and reconciler_id != principal_id
            )
            if status in {"prepared", "not_dispatched"}:
                valid_state = (
                    attempt_count == 0 and not provider
                    and not receipt_digest and not reconciler_id
                )
            elif status in {"dispatched", "succeeded", "not_applied", "indeterminate"}:
                valid_state = (
                    has_dispatch and not reconciler_id
                    and (not receipt_digest or status in {"succeeded", "not_applied"})
                )
            else:
                valid_state = has_dispatch and has_reconciliation
            if not valid_state:
                raise ValueError("invalid_persisted_provider_operation_state")
            return ProviderOperation(*row)
        except (TypeError, ValueError):
            raise RuntimeError("persisted_provider_operation_malformed") from None


    @staticmethod
    def _append_event(
        db, operation_id: str, status: str, provider: str,
        receipt_digest: str, reconciler_id: str,
    ) -> None:
        previous = db.execute(
            "SELECT event_sequence, event_digest FROM provider_operation_events "
            "WHERE operation_id=? ORDER BY event_sequence DESC LIMIT 1",
            (operation_id,),
        ).fetchone()
        if previous is None:
            sequence, previous_digest = 1, "0" * 64
        else:
            if (
                type(previous) is not tuple or len(previous) != 2
                or type(previous[0]) is not int or previous[0] < 1
                or type(previous[1]) is not str or len(previous[1]) != 64
                or any(ch not in "0123456789abcdef" for ch in previous[1])
            ):
                raise RuntimeError("persisted_provider_event_chain_malformed")
            sequence, previous_digest = previous[0] + 1, previous[1]
        payload = {
            "operation_id": operation_id,
            "event_sequence": sequence,
            "status": status,
            "provider": provider,
            "receipt_digest": receipt_digest,
            "reconciler_id": reconciler_id,
            "previous_event_digest": previous_digest,
        }
        digest = hashlib.sha256(canonical_json_bytes(payload)).hexdigest()
        db.execute(
            "INSERT INTO provider_operation_events VALUES (?,?,?,?,?,?,?,?)",
            (operation_id, sequence, status, provider, receipt_digest,
             reconciler_id, previous_digest, digest),
        )

    def history(self, operation_id: str) -> tuple[dict[str, Any], ...]:
        operation_id = self._text(operation_id, "operation_id", 128)
        with self._lock:
            self._ensure_open()
            rows = self._db.execute(
                "SELECT event_sequence,status,provider,receipt_digest,reconciler_id,"
                "previous_event_digest,event_digest FROM provider_operation_events "
                "WHERE operation_id=? ORDER BY event_sequence",
                (operation_id,),
            ).fetchall()
            expected_sequence = 1
            previous_digest = "0" * 64
            events = []
            for row in rows:
                if type(row) is not tuple or len(row) != 7:
                    raise RuntimeError("persisted_provider_event_chain_malformed")
                sequence, status, provider, receipt, reconciler, previous, digest = row
                try:
                    if type(provider) is str and provider:
                        self._text(provider, "provider")
                    if type(reconciler) is str and reconciler:
                        self._text(reconciler, "reconciler_id")
                except ValueError:
                    raise RuntimeError("provider_operation_event_chain_integrity_failure") from None
                payload = {
                    "operation_id": operation_id,
                    "event_sequence": sequence,
                    "status": status,
                    "provider": provider,
                    "receipt_digest": receipt,
                    "reconciler_id": reconciler,
                    "previous_event_digest": previous,
                }
                if (
                    type(sequence) is not int or sequence != expected_sequence
                    or type(status) is not str or status not in self._STATES
                    or type(provider) is not str or type(receipt) is not str
                    or (receipt and (
                        len(receipt) != 64
                        or any(ch not in "0123456789abcdef" for ch in receipt)
                    ))
                    or type(reconciler) is not str
                    or previous != previous_digest
                    or type(digest) is not str
                    or digest != hashlib.sha256(canonical_json_bytes(payload)).hexdigest()
                ):
                    raise RuntimeError("provider_operation_event_chain_integrity_failure")
                events.append(payload | {"event_digest": digest})
                expected_sequence += 1
                previous_digest = digest

            allowed = {
                "prepared": {"dispatched", "not_dispatched"},
                "not_dispatched": {"dispatched"},
                "dispatched": {
                    "succeeded", "not_applied", "indeterminate",
                    "reconciled_applied", "reconciled_not_applied",
                },
                "not_applied": {"dispatched"},
                "indeterminate": {"reconciled_applied", "reconciled_not_applied"},
                "reconciled_not_applied": {"dispatched"},
                "succeeded": set(),
                "reconciled_applied": set(),
            }
            for index, event in enumerate(events):
                status = event["status"]
                provider = event["provider"]
                receipt = event["receipt_digest"]
                reconciler = event["reconciler_id"]
                if index == 0:
                    valid_transition = (
                        status == "prepared" and provider == ""
                        and receipt == "" and reconciler == ""
                    )
                else:
                    previous_status = events[index - 1]["status"]
                    valid_transition = status in allowed.get(previous_status, set())
                    if status == "dispatched":
                        valid_transition = valid_transition and bool(provider) and not receipt and not reconciler
                    elif status in {"succeeded", "not_applied", "indeterminate"}:
                        valid_transition = (
                            valid_transition and bool(provider) and not reconciler
                            and (not receipt or status in {"succeeded", "not_applied"})
                        )
                    elif status in {"reconciled_applied", "reconciled_not_applied"}:
                        valid_transition = (
                            valid_transition and bool(provider)
                            and type(receipt) is str and len(receipt) == 64
                            and all(ch in "0123456789abcdef" for ch in receipt)
                            and bool(reconciler)
                        )
                if (
                    type(provider) is not str or type(receipt) is not str
                    or type(reconciler) is not str or not valid_transition
                ):
                    raise RuntimeError("provider_operation_event_transition_invalid")
            return tuple(events)

    def prepare(
        self, operation_id: str, *, principal_id: str, capability: str,
        logical_target: str, payload: Any,
    ) -> ProviderOperation:
        operation_id = self._text(operation_id, "operation_id", 128)
        principal_id = self._text(principal_id, "principal_id")
        capability = self._text(capability, "capability")
        logical_target = self._text(logical_target, "logical_target")
        digest = self._digest_request(principal_id, capability, logical_target, payload)
        with self._lock:
            self._ensure_open()
            self._db.execute("BEGIN IMMEDIATE")
            try:
                row = self._db.execute(
                    "SELECT operation_id, principal_id, capability, logical_target, request_digest, "
                    "status, attempt_count, provider, receipt_digest, reconciler_id "
                    "FROM provider_operations WHERE operation_id=?", (operation_id,),
                ).fetchone()
                if row is None:
                    self._db.execute(
                        "INSERT INTO provider_operations "
                        "(operation_id, principal_id, capability, logical_target, request_digest, status) "
                        "VALUES (?, ?, ?, ?, ?, 'prepared')",
                        (operation_id, principal_id, capability, logical_target, digest),
                    )
                    self._append_event(
                        self._db, operation_id, "prepared", "", "", "",
                    )
                else:
                    current = self.get(operation_id)
                    if current is None:
                        raise RuntimeError("provider_operation_event_state_mismatch")
                    if row[1:5] != (principal_id, capability, logical_target, digest):
                        raise ValueError("provider_operation_id_payload_conflict")
                self._db.execute("COMMIT")
            except BaseException:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise
            return self.get(operation_id)

    def begin_attempt(self, operation_id: str, provider: str) -> ProviderOperation:
        provider = self._text(provider, "provider")
        return self._transition(
            operation_id, {"prepared", "not_dispatched", "not_applied", "reconciled_not_applied"},
            "dispatched", provider=provider, increment_attempt=True,
        )

    def finish(self, operation_id: str, status: str, *, provider: str) -> ProviderOperation:
        if type(status) is not str or status not in {"succeeded", "not_applied", "indeterminate"}:
            raise ValueError("invalid_provider_operation_status")
        if self._require_provider_receipts and status in {"succeeded", "not_applied"}:
            raise PermissionError("signed_provider_effect_receipt_required")
        provider = self._text(provider, "provider")
        return self._transition(
            operation_id, {"dispatched"}, status,
            expected_provider=provider,
        )

    def cancel_prepared(
        self, operation_id: str, *, provider: str | None = None,
    ) -> ProviderOperation:
        """Record a proven pre-dispatch denial without inventing a provider effect.

        This transition is safe without a provider receipt: the executor has
        not called the provider handler and has not recorded a dispatch attempt.
        The operation remains retryable after fresh authorization.
        """
        if provider is not None:
            provider = self._text(provider, "provider")
        return self._transition(
            operation_id, {"prepared"}, "not_dispatched", provider=provider,
        )

    def cancel_dispatch(self, operation_id: str, *, provider: str) -> ProviderOperation:
        """Record a locally proven denial after reservation but before provider call.

        The executor invokes this only while control is still on the local side
        of the provider boundary. It is not a substitute for a provider receipt
        after a handler may have run.
        """
        provider = self._text(provider, "provider")
        return self._transition(
            operation_id, {"dispatched"}, "not_applied",
            expected_provider=provider,
        )

    def finish_with_provider_receipt(
        self,
        operation_id: str,
        receipt: ProviderEffectReceipt,
        *,
        expected_result_sha256: str,
        verifier_attestation: VerifierAttestation | None = None,
    ) -> ProviderOperation:
        """Verify external proof outside locks, then compare-and-commit atomically.

        Runtime context, trust-store clocks and independent-verifier checks are
        composition callbacks. They must not execute while the ledger lock or
        a SQLite transaction is held. The final write transaction rechecks the
        exact operation snapshot before storing proof and terminal state.
        """
        if not self._require_provider_receipts:
            raise RuntimeError("provider_receipt_strict_policy_not_enabled")
        operation_id = self._text(operation_id, "operation_id", 128)
        if (
            type(expected_result_sha256) is not str
            or len(expected_result_sha256) != 64
            or any(ch not in "0123456789abcdef" for ch in expected_result_sha256)
        ):
            raise ValueError("invalid_expected_provider_result_digest")
        if type(receipt) is not ProviderEffectReceipt or not receipt.is_well_formed():
            raise ValueError("invalid_provider_effect_receipt")

        # Pin the complete operation/event-chain view, then release the lock.
        current = self.get(operation_id)
        if current is None:
            raise KeyError("provider_operation_not_found")
        if current.status not in {"dispatched", "indeterminate"}:
            raise RuntimeError("provider_operation_state_conflict")

        try:
            context = self._provider_execution_context(operation_id)
        except Exception:
            raise RuntimeError("provider_execution_context_unavailable") from None
        if (
            type(context) is not tuple or len(context) != 2
            or type(context[0]) is not str or not context[0].strip()
            or type(context[1]) is not int or context[1] < 0
        ):
            raise RuntimeError("provider_execution_context_invalid")
        execution_id, recovery_epoch = context
        if not self._provider_receipt_trust_store.verify(
            receipt,
            provider_id=current.provider,
            operation_id=current.operation_id,
            request_sha256=current.request_digest,
            result_sha256=expected_result_sha256,
            execution_id=execution_id,
            recovery_epoch=recovery_epoch,
            outcome=receipt.outcome,
        ):
            raise PermissionError("provider_effect_receipt_verification_failed")

        envelope = {
            "provider_id": receipt.provider_id,
            "key_id": receipt.key_id,
            "key_version": receipt.key_version,
            "operation_id": receipt.operation_id,
            "request_sha256": receipt.request_sha256,
            "result_sha256": receipt.result_sha256,
            "execution_id": receipt.execution_id,
            "recovery_epoch": receipt.recovery_epoch,
            "outcome": receipt.outcome,
            "issued_at": receipt.issued_at,
            "expires_at": receipt.expires_at,
            "signature_hex": receipt.signature.hex(),
        }
        attestation_envelope_json = None
        attestation_digest = None
        if self._require_independent_verifier_attestations:
            if type(verifier_attestation) is not VerifierAttestation:
                raise PermissionError("independent_verifier_attestation_required")
            try:
                task_digest = self._verifier_task_digest(operation_id)
            except Exception:
                raise RuntimeError("verifier_task_context_unavailable") from None
            if type(task_digest) is not str:
                raise RuntimeError("verifier_task_context_invalid")
            bundle = ProviderEffectProofBundle(receipt, verifier_attestation)
            if not verify_provider_effect_proof(
                bundle,
                provider_trust_store=self._provider_receipt_trust_store,
                verifier_trust_store=self._verifier_attestation_trust_store,
                provider_id=current.provider,
                operation_id=current.operation_id,
                request_sha256=current.request_digest,
                result_sha256=expected_result_sha256,
                execution_id=execution_id,
                recovery_epoch=recovery_epoch,
                task_sha256=task_digest,
                expected_outcome=receipt.outcome,
            ):
                raise PermissionError("independent_provider_effect_verification_failed")
            attestation_envelope = {
                "verifier_id": verifier_attestation.verifier_id,
                "key_id": verifier_attestation.key_id,
                "key_version": verifier_attestation.key_version,
                "task_sha256": verifier_attestation.task_sha256,
                "assessments_sha256": verifier_attestation.assessments_sha256,
                "execution_id": verifier_attestation.execution_id,
                "recovery_epoch": verifier_attestation.recovery_epoch,
                "issued_at": verifier_attestation.issued_at,
                "expires_at": verifier_attestation.expires_at,
                "verdict": verifier_attestation.verdict,
                "signature_hex": verifier_attestation.signature.hex(),
            }
            attestation_envelope_json = canonical_json_bytes(
                attestation_envelope
            ).decode("utf-8")
            attestation_digest = hashlib.sha256(
                attestation_envelope_json.encode("utf-8")
            ).hexdigest()
        elif verifier_attestation is not None:
            raise ValueError("unexpected_independent_verifier_attestation")

        # Re-read dynamic runtime bindings outside the ledger lock. If the
        # execution/recovery context moved during proof verification, do not
        # commit a receipt against a stale observation.
        try:
            confirmed_context = self._provider_execution_context(operation_id)
        except Exception:
            raise RuntimeError("provider_execution_context_unavailable") from None
        if confirmed_context != context:
            raise RuntimeError("provider_execution_context_changed_during_verification")
        if self._require_independent_verifier_attestations:
            try:
                confirmed_task_digest = self._verifier_task_digest(operation_id)
            except Exception:
                raise RuntimeError("verifier_task_context_unavailable") from None
            if confirmed_task_digest != task_digest:
                raise RuntimeError("verifier_task_context_changed_during_verification")

        envelope_json = canonical_json_bytes(envelope).decode("utf-8")
        receipt_digest = hashlib.sha256(envelope_json.encode("utf-8")).hexdigest()
        proof_reconciler_id = None
        if current.status == "indeterminate":
            status = (
                "reconciled_applied"
                if receipt.outcome == "applied"
                else "reconciled_not_applied"
            )
            expected_statuses = {"indeterminate"}
            proof_reconciler_id = (
                verifier_attestation.verifier_id
                if verifier_attestation is not None
                else receipt.provider_id
            )
            if proof_reconciler_id == current.principal_id:
                raise PermissionError("independent_reconciler_required")
        else:
            status = "succeeded" if receipt.outcome == "applied" else "not_applied"
            expected_statuses = {"dispatched"}

        # No caller-supplied code is invoked in this critical section.
        with self._lock:
            self._ensure_open()
            self._db.execute("BEGIN IMMEDIATE")
            try:
                latest = self.get(operation_id)
                if latest != current:
                    raise RuntimeError("provider_operation_changed_during_receipt_verification")
                self._db.execute(
                    "INSERT INTO provider_effect_receipts "
                    "(operation_id,attempt_count,receipt_digest,envelope_json) "
                    "VALUES (?,?,?,?)",
                    (operation_id, current.attempt_count, receipt_digest, envelope_json),
                )
                if attestation_envelope_json is not None:
                    self._db.execute(
                        "INSERT INTO provider_independent_attestations "
                        "(operation_id,attempt_count,attestation_digest,receipt_digest,envelope_json) "
                        "VALUES (?,?,?,?,?)",
                        (operation_id, current.attempt_count,
                         attestation_digest, receipt_digest, attestation_envelope_json),
                    )
                updated = self._transition(
                    operation_id, expected_statuses, status,
                    expected_provider=current.provider,
                    receipt_digest=receipt_digest,
                    reconciler_id=proof_reconciler_id,
                )
                self._db.execute("COMMIT")
                return updated
            except BaseException:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise

    def get_provider_receipt_envelope(
        self, operation_id: str, *, attempt_count: int | None = None,
    ) -> dict[str, Any] | None:
        operation_id = self._text(operation_id, "operation_id", 128)
        if attempt_count is not None and (
            type(attempt_count) is not int or attempt_count < 1
        ):
            raise ValueError("invalid_provider_receipt_attempt")
        with self._lock:
            self._ensure_open()
            if attempt_count is None:
                row = self._db.execute(
                    "SELECT receipt_digest,envelope_json,attempt_count FROM provider_effect_receipts "
                    "WHERE operation_id=? ORDER BY attempt_count DESC LIMIT 1",
                    (operation_id,),
                ).fetchone()
            else:
                row = self._db.execute(
                    "SELECT receipt_digest,envelope_json,attempt_count FROM provider_effect_receipts "
                    "WHERE operation_id=? AND attempt_count=?",
                    (operation_id, attempt_count),
                ).fetchone()
            if row is None:
                return None
            if (
                type(row) is not tuple or len(row) != 3
                or type(row[0]) is not str or type(row[1]) is not str
                or type(row[2]) is not int or row[2] < 1
                or hashlib.sha256(row[1].encode("utf-8")).hexdigest() != row[0]
            ):
                raise RuntimeError("persisted_provider_receipt_integrity_failure")
            try:
                envelope = json.loads(row[1])
            except (TypeError, ValueError):
                raise RuntimeError("persisted_provider_receipt_integrity_failure") from None
            if type(envelope) is not dict:
                raise RuntimeError("persisted_provider_receipt_integrity_failure")
            # Bind the full signed envelope digest into the append-only ledger
            # event for the matching dispatch attempt.
            events = self.history(operation_id)
            dispatches = [
                index for index, event in enumerate(events)
                if event["status"] == "dispatched"
            ]
            selected_attempt = row[2]
            if attempt_count is not None and selected_attempt != attempt_count:
                raise RuntimeError("persisted_provider_receipt_attempt_mismatch")
            if selected_attempt < 1 or selected_attempt > len(dispatches):
                raise RuntimeError("persisted_provider_receipt_attempt_mismatch")
            dispatch_index = dispatches[selected_attempt - 1]
            if dispatch_index + 1 >= len(events):
                raise RuntimeError("persisted_provider_receipt_event_missing")
            terminal_event = events[dispatch_index + 1]
            next_dispatch = next(
                (index for index in dispatches if index > dispatch_index),
                len(events),
            )
            attempt_events = events[dispatch_index + 1:next_dispatch]
            if not attempt_events:
                raise RuntimeError("persisted_provider_receipt_event_missing")
            terminal_event = attempt_events[-1]
            if (
                terminal_event["status"] not in {
                    "succeeded", "not_applied",
                    "reconciled_applied", "reconciled_not_applied",
                }
                or terminal_event["receipt_digest"] != row[0]
            ):
                raise RuntimeError("persisted_provider_receipt_event_mismatch")
            return envelope

    def get_provider_independent_attestation_envelope(
        self, operation_id: str, *, attempt_count: int | None = None,
    ) -> dict[str, Any] | None:
        """Read and integrity-check verifier evidence bound to its receipt."""
        operation_id = self._text(operation_id, "operation_id", 128)
        if attempt_count is not None and (
            type(attempt_count) is not int or attempt_count < 1
        ):
            raise ValueError("invalid_provider_attestation_attempt")
        with self._lock:
            self._ensure_open()
            if attempt_count is None:
                row = self._db.execute(
                    "SELECT attempt_count,attestation_digest,receipt_digest,envelope_json "
                    "FROM provider_independent_attestations "
                    "WHERE operation_id=? ORDER BY attempt_count DESC LIMIT 1",
                    (operation_id,),
                ).fetchone()
            else:
                row = self._db.execute(
                    "SELECT attempt_count,attestation_digest,receipt_digest,envelope_json "
                    "FROM provider_independent_attestations "
                    "WHERE operation_id=? AND attempt_count=?",
                    (operation_id, attempt_count),
                ).fetchone()
            if row is None:
                return None
            if (
                type(row) is not tuple or len(row) != 4
                or type(row[0]) is not int or row[0] < 1
                or type(row[1]) is not str or type(row[2]) is not str
                or type(row[3]) is not str
                or hashlib.sha256(row[3].encode("utf-8")).hexdigest() != row[1]
            ):
                raise RuntimeError("persisted_provider_attestation_integrity_failure")
            receipt_row = self._db.execute(
                "SELECT receipt_digest FROM provider_effect_receipts "
                "WHERE operation_id=? AND attempt_count=?",
                (operation_id, row[0]),
            ).fetchone()
            if (
                receipt_row is None or type(receipt_row) is not tuple
                or len(receipt_row) != 1 or receipt_row[0] != row[2]
            ):
                raise RuntimeError("persisted_provider_attestation_receipt_mismatch")
            # The receipt row alone is not sufficient: independently verify
            # that its envelope is still bound to the append-only terminal
            # event for this exact dispatch attempt.
            verified_receipt = self.get_provider_receipt_envelope(
                operation_id, attempt_count=row[0],
            )
            if verified_receipt is None:
                raise RuntimeError("persisted_provider_attestation_receipt_missing")
            verified_receipt_json = canonical_json_bytes(
                verified_receipt
            ).decode("utf-8")
            if hashlib.sha256(verified_receipt_json.encode("utf-8")).hexdigest() != row[2]:
                raise RuntimeError("persisted_provider_attestation_receipt_mismatch")
            try:
                envelope = json.loads(row[3])
            except (TypeError, ValueError):
                raise RuntimeError("persisted_provider_attestation_integrity_failure") from None
            if type(envelope) is not dict:
                raise RuntimeError("persisted_provider_attestation_integrity_failure")
            return envelope

    def reconcile(
        self, operation_id: str, *, actor_id: str, outcome: str, receipt_digest: str,
    ) -> ProviderOperation:
        actor_id = self._text(actor_id, "reconciler_id")
        if type(outcome) is not str or outcome not in {"applied", "not_applied"}:
            raise ValueError("invalid_reconciliation_outcome")
        if (
            type(receipt_digest) is not str or len(receipt_digest) != 64
            or any(ch not in "0123456789abcdef" for ch in receipt_digest)
        ):
            raise ValueError("reconciliation_receipt_digest_required")
        # A caller-supplied digest plus an authorized human reconciler is not
        # equivalent to the provider receipt and independent-verifier proof
        # required by a protected runtime. Keep the operation indeterminate
        # until a proof-aware reconciliation path is implemented.
        if self._require_provider_receipts:
            raise PermissionError(
                "strict_provider_effect_reconciliation_requires_verified_proof"
            )
        with self._lock:
            self._ensure_open()
            transactional_authority = self._authorize_reconciler_transaction
            if transactional_authority is not None:
                # The authority read and the state transition share one
                # SQLite write transaction. A concurrent revocation on this
                # database is therefore ordered before or after this decision.
                self._db.execute("BEGIN IMMEDIATE")
                try:
                    current = self.get(operation_id)
                    if current is None:
                        raise KeyError("provider_operation_not_found")
                    if current.status not in {"dispatched", "indeterminate"}:
                        raise RuntimeError("provider_operation_not_reconcilable")
                    if actor_id == current.principal_id:
                        raise PermissionError("independent_reconciler_required")
                    try:
                        allowed = transactional_authority(self._db, actor_id, operation_id)
                    except Exception:
                        allowed = False
                    if allowed is not True:
                        raise PermissionError("provider_reconciliation_not_authorized")
                    new_status = "reconciled_applied" if outcome == "applied" else "reconciled_not_applied"
                    result = self._transition(
                        operation_id, {"dispatched", "indeterminate"}, new_status,
                        receipt_digest=receipt_digest, reconciler_id=actor_id,
                    )
                    self._db.execute("COMMIT")
                    return result
                except BaseException:
                    if self._db.in_transaction:
                        self._db.execute("ROLLBACK")
                    raise

            # Compatibility mode: the legacy callback may consult an external
            # authority and cannot make revocation atomic with this ledger.
            current = self.get(operation_id)
            if current is None:
                raise KeyError("provider_operation_not_found")
            if current.status not in {"dispatched", "indeterminate"}:
                raise RuntimeError("provider_operation_not_reconcilable")
            if actor_id == current.principal_id or self._authorize_reconciler is None:
                raise PermissionError("independent_reconciler_required")
            try:
                allowed = self._authorize_reconciler(actor_id, operation_id)
            except Exception:
                allowed = False
            if allowed is not True:
                raise PermissionError("provider_reconciliation_not_authorized")
            new_status = "reconciled_applied" if outcome == "applied" else "reconciled_not_applied"
            return self._transition(
                operation_id, {"dispatched", "indeterminate"}, new_status,
                receipt_digest=receipt_digest, reconciler_id=actor_id,
            )

    def _transition(
        self, operation_id: str, expected: set[str], status: str, *,
        provider: str | None = None, expected_provider: str | None = None,
        increment_attempt: bool = False, receipt_digest: str | None = None,
        reconciler_id: str | None = None,
    ) -> ProviderOperation:
        operation_id = self._text(operation_id, "operation_id", 128)
        with self._lock:
            self._ensure_open()
            owns_transaction = not self._db.in_transaction
            if owns_transaction:
                self._db.execute("BEGIN IMMEDIATE")
            try:
                current = self.get(operation_id)
                if current is None:
                    raise KeyError("provider_operation_not_found")
                row = (current.status, current.provider)
                if (
                    type(row) is not tuple or len(row) != 2
                    or type(row[0]) is not str or row[0] not in self._STATES
                    or type(row[1]) is not str
                    or (row[1] and not row[1].strip())
                ):
                    raise RuntimeError("persisted_provider_operation_malformed")
                if row[0] not in expected:
                    raise RuntimeError("provider_operation_state_conflict")
                if expected_provider is not None and row[1] != expected_provider:
                    raise PermissionError("provider_operation_provider_mismatch")
                assignments = ["status=?"]
                values: list[Any] = [status]
                if provider is not None:
                    assignments.append("provider=?")
                    values.append(provider)
                if increment_attempt:
                    assignments.append("attempt_count=attempt_count+1")
                    # A confirmed no-effect reconciliation may be retried,
                    # but its previous receipt must not be misrepresented as
                    # evidence for the newly dispatched attempt.
                    assignments.extend(["receipt_digest=''", "reconciler_id=''"])
                if receipt_digest is not None:
                    assignments.append("receipt_digest=?")
                    values.append(receipt_digest)
                if reconciler_id is not None:
                    assignments.append("reconciler_id=?")
                    values.append(reconciler_id)
                values.append(operation_id)
                self._db.execute(
                    f"UPDATE provider_operations SET {', '.join(assignments)} WHERE operation_id=?",
                    values,
                )
                updated = self._db.execute(
                    "SELECT status,provider,receipt_digest,reconciler_id "
                    "FROM provider_operations WHERE operation_id=?",
                    (operation_id,),
                ).fetchone()
                if type(updated) is not tuple or len(updated) != 4:
                    raise RuntimeError("persisted_provider_operation_malformed")
                self._append_event(self._db, operation_id, *updated)
                if owns_transaction:
                    self._db.execute("COMMIT")
            except BaseException:
                if owns_transaction and self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise
            return self.get(operation_id)

    def get(self, operation_id: str) -> ProviderOperation | None:
        operation_id = self._text(operation_id, "operation_id", 128)
        with self._lock:
            self._ensure_open()
            # Read the current record and its append-only event chain from one
            # SQLite snapshot. Without an explicit read transaction, another
            # process could commit between these queries and create a mixed view.
            owns_transaction = not self._db.in_transaction
            if owns_transaction:
                self._db.execute("BEGIN")
            try:
                row = self._db.execute(
                    "SELECT operation_id, principal_id, capability, logical_target, request_digest, "
                    "status, attempt_count, provider, receipt_digest, reconciler_id "
                    "FROM provider_operations WHERE operation_id=?", (operation_id,),
                ).fetchone()
                record = None if row is None else self._record(row)
                events = self.history(operation_id)
                if record is None:
                    if events:
                        raise RuntimeError("provider_operation_event_state_mismatch")
                    if owns_transaction:
                        self._db.execute("COMMIT")
                    return None
                if not events:
                    raise RuntimeError("provider_operation_event_chain_missing")
                tail = events[-1]
                if (
                    tail["status"], tail["provider"], tail["receipt_digest"], tail["reconciler_id"]
                ) != (
                    record.status, record.provider, record.receipt_digest, record.reconciler_id
                ):
                    raise RuntimeError("provider_operation_event_state_mismatch")
                dispatch_events = sum(event["status"] == "dispatched" for event in events)
                if dispatch_events != record.attempt_count:
                    raise RuntimeError("provider_operation_attempt_history_mismatch")
                if owns_transaction:
                    self._db.execute("COMMIT")
                return record
            except BaseException:
                if owns_transaction and self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise

    def close(self) -> None:
        with self._lock:
            if not self._closed:
                self._db.close()
                self._closed = True

    def __enter__(self) -> "ProviderOperationLedger":
        self._ensure_open()
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()
