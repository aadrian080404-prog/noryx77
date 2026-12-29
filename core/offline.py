"""Fail-closed offline execution, local commit and secure reconnection primitives."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import hashlib
import json
import secrets
import threading
from typing import Callable, Protocol, TypeVar

from .offline_receipt import OfflineSyncAcknowledgement, OfflineSyncAcknowledgementTrustStore

MAX_ID_BYTES = 256
MAX_PAYLOAD_BYTES = 64 * 1024
MAX_QUEUE_ITEMS = 100_000
MAX_CAPABILITIES = 512
MAX_SNAPSHOT_AGE = 86_400

# Internal capability: only OfflineRuntime may reconcile queue state after
# deriving the decision from the authoritative StateJournal.
_OFFLINE_RECONCILIATION_AUTHORITY = object()
_OFFLINE_ACKNOWLEDGEMENT_AUTHORITY = object()

@dataclass(frozen=True, slots=True)
class OfflineReconnectChallenge:
    nonce: str
    principal_id: str
    snapshot_id: str
    issued_at: int
    expires_at: int


@dataclass(frozen=True, slots=True)
class OfflineReconnectEvidence:
    nonce: str
    principal_id: str
    snapshot_id: str
    peer_identity: str
    channel_binding_digest: str
    issued_at: int
    expires_at: int
    proof: bytes


class OfflineState(str, Enum):
    ONLINE = "online"
    DISCONNECTED = "disconnected"
    READY = "offline_ready"
    EXECUTING = "offline_executing"
    SYNC_PENDING = "sync_pending"
    RECONNECTING = "reconnecting"
    SYNCING = "syncing"
    CONFLICT = "conflict"
    RECOVERY = "recovery"

class RecoveryLike(Protocol):
    def snapshot(self) -> tuple[object, int]: ...
    def run_if_normal(self, operation: Callable[[], object], *, expected_epoch: int | None = None) -> object: ...

class OfflineCipher(Protocol):
    def encrypt(self, plaintext: bytes, *, aad: bytes) -> bytes: ...
    def decrypt(self, ciphertext: bytes, *, aad: bytes) -> bytes: ...

class OfflinePolicy(Protocol):
    def authorize(self, *, principal_id: str, operation: str, offline: bool) -> bool: ...

class OfflineVerifier(Protocol):
    def verify(self, result: object) -> bool: ...

class MonotonicAnchorLike(Protocol):
    def accept(self, issued_at: int, snapshot_id: str) -> bool: ...

class OfflineConflictError(RuntimeError):
    pass

class OfflineDeniedError(RuntimeError):
    pass

def _bounded(value: str, name: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.encode("utf-8")) > MAX_ID_BYTES:
        raise ValueError(f"invalid_{name}")
    return value

def _digest(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()

@dataclass(frozen=True)
class OfflineSnapshot:
    snapshot_id: str
    principal_id: str
    issued_at: int
    policy_version: str
    artifact_version: str
    capabilities: tuple[str, ...]
    state_version: str
    integrity_digest: str

    def __post_init__(self) -> None:
        for value, name in ((self.snapshot_id, "snapshot_id"), (self.principal_id, "principal_id"),
                            (self.policy_version, "policy_version"), (self.artifact_version, "artifact_version"),
                            (self.state_version, "state_version")):
            _bounded(value, name)
        if isinstance(self.issued_at, bool) or not isinstance(self.issued_at, int) or self.issued_at < 0:
            raise ValueError("invalid_issued_at")
        if not isinstance(self.capabilities, tuple) or not 1 <= len(self.capabilities) <= MAX_CAPABILITIES:
            raise ValueError("invalid_capabilities")
        normalized = tuple(_bounded(cap, "capability") for cap in self.capabilities)
        if len(set(normalized)) != len(normalized):
            raise ValueError("duplicate_capability")
        if not isinstance(self.integrity_digest, str) or len(self.integrity_digest) != 64 or any(c not in "0123456789abcdef" for c in self.integrity_digest):
            raise ValueError("invalid_integrity_digest")

    def canonical_bytes(self) -> bytes:
        body = {"snapshot_id": self.snapshot_id, "principal_id": self.principal_id,
                "issued_at": self.issued_at, "policy_version": self.policy_version,
                "artifact_version": self.artifact_version, "capabilities": self.capabilities,
                "state_version": self.state_version}
        return json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")

    def verify_integrity(self) -> bool:
        return _digest(self.canonical_bytes()) == self.integrity_digest

@dataclass(frozen=True)
class OfflineExecution:
    execution_id: str
    principal_id: str
    operation: str
    capability: str
    payload_digest: str
    base_state_version: str

    def __post_init__(self) -> None:
        for value, name in ((self.execution_id, "execution_id"), (self.principal_id, "principal_id"),
                            (self.operation, "operation"), (self.capability, "capability"),
                            (self.base_state_version, "base_state_version")):
            _bounded(value, name)
        if len(self.payload_digest) != 64 or any(c not in "0123456789abcdef" for c in self.payload_digest):
            raise ValueError("invalid_payload_digest")

@dataclass(frozen=True)
class SyncEnvelope:
    execution: OfflineExecution
    ciphertext: bytes
    record_digest: str
    sequence: int

class OfflineSyncQueue:
    """Bounded encrypted outbox; plaintext is never retained by the queue."""
    def __init__(self, cipher: OfflineCipher, *, max_items: int = MAX_QUEUE_ITEMS) -> None:
        if not isinstance(max_items, int) or isinstance(max_items, bool) or not 1 <= max_items <= MAX_QUEUE_ITEMS:
            raise ValueError("invalid_max_items")
        self._cipher, self._max_items = cipher, max_items
        self._records: dict[str, SyncEnvelope] = {}
        self._statuses: dict[str, str] = {}
        self._sequence = 0
        self._lock = threading.RLock()
        self._closed = False

    def _ensure_open_locked(self) -> None:
        if self._closed:
            raise RuntimeError("offline_sync_queue_closed")

    def close(self) -> None:
        with self._lock:
            self._closed = True

    def enqueue(self, execution: OfflineExecution, payload: bytes) -> SyncEnvelope:
        if not isinstance(execution, OfflineExecution):
            raise TypeError("offline_execution_required")
        if not isinstance(payload, bytes) or not 0 < len(payload) <= MAX_PAYLOAD_BYTES:
            raise ValueError("invalid_payload")
        if _digest(payload) != execution.payload_digest:
            raise OfflineDeniedError("offline_payload_mismatch")
        with self._lock:
            self._ensure_open_locked()
            existing = self._records.get(execution.execution_id)
            if existing is not None:
                if existing.execution != execution:
                    raise OfflineConflictError("identity_conflict")
                return existing
            if len(self._records) >= self._max_items:
                raise OfflineDeniedError("offline_sync_queue_full")
            # Reserve a monotonic sequence, then run caller-supplied cipher code
            # without holding the queue lock. Failed encryption may leave a gap.
            self._sequence += 1
            sequence = self._sequence
        aad = f"noryx7/offline-sync/v1/{execution.execution_id}".encode()
        ciphertext = self._cipher.encrypt(payload, aad=aad)
        if not isinstance(ciphertext, bytes) or not ciphertext or ciphertext == payload:
            raise OfflineDeniedError("encryption_required")
        envelope = SyncEnvelope(execution, ciphertext, _digest(ciphertext), sequence)
        with self._lock:
            self._ensure_open_locked()
            existing = self._records.get(execution.execution_id)
            if existing is not None:
                if existing.execution != execution:
                    raise OfflineConflictError("identity_conflict")
                return existing
            if len(self._records) >= self._max_items:
                raise OfflineDeniedError("offline_sync_queue_full")
            self._records[execution.execution_id] = envelope
            self._statuses[execution.execution_id] = "prepared"
            return envelope

    def mark_committed(self, execution_id: str, *, _authority=None) -> None:
        if _authority is not _OFFLINE_RECONCILIATION_AUTHORITY:
            raise PermissionError("offline_commit_requires_authoritative_runtime")
        _bounded(execution_id, "execution_id")
        with self._lock:
            self._ensure_open_locked()
            if execution_id not in self._records:
                raise KeyError(execution_id)
            self._statuses[execution_id] = "committed"

    def discard_prepared(self, execution_id: str) -> None:
        _bounded(execution_id, "execution_id")
        with self._lock:
            self._ensure_open_locked()
            if self._statuses.get(execution_id) == "prepared":
                self._records.pop(execution_id, None)
                self._statuses.pop(execution_id, None)

    def prepared_execution_ids(self) -> tuple[str, ...]:
        with self._lock:
            self._ensure_open_locked()
            return tuple(
                execution_id for execution_id, status in self._statuses.items()
                if status == "prepared"
            )

    def prepared_execution(self, execution_id: str) -> OfflineExecution | None:
        _bounded(execution_id, "execution_id")
        with self._lock:
            self._ensure_open_locked()
            if self._statuses.get(execution_id) != "prepared":
                return None
            envelope = self._records.get(execution_id)
            if envelope is None or type(envelope.execution) is not OfflineExecution:
                raise OfflineDeniedError("offline_prepared_execution_malformed")
            return envelope.execution

    def reconcile(self, *, committed: set[str], not_committed: set[str], _authority=None) -> dict[str, int]:
        if _authority is not _OFFLINE_RECONCILIATION_AUTHORITY:
            raise PermissionError("offline_reconciliation_requires_authoritative_runtime")
        if type(committed) is not set or type(not_committed) is not set or committed & not_committed:
            raise ValueError("invalid_offline_reconciliation_sets")
        promoted = discarded = 0
        with self._lock:
            self._ensure_open_locked()
            for execution_id in committed:
                _bounded(execution_id, "execution_id")
                if self._statuses.get(execution_id) == "prepared":
                    self._statuses[execution_id] = "committed"
                    promoted += 1
            for execution_id in not_committed:
                _bounded(execution_id, "execution_id")
                if self._statuses.get(execution_id) == "prepared":
                    self._records.pop(execution_id, None)
                    self._statuses.pop(execution_id, None)
                    discarded += 1
        return {"promoted": promoted, "discarded": discarded}

    def decrypt(self, execution_id: str) -> bytes:
        _bounded(execution_id, "execution_id")
        with self._lock:
            self._ensure_open_locked()
            envelope = self._records[execution_id]
            if _digest(envelope.ciphertext) != envelope.record_digest:
                raise OfflineDeniedError("offline_record_integrity_failed")
        # Decryption is caller-supplied cipher code; keep it outside queue locks.
        aad = f"noryx7/offline-sync/v1/{execution_id}".encode()
        plaintext = self._cipher.decrypt(envelope.ciphertext, aad=aad)
        if not isinstance(plaintext, bytes) or not plaintext or _digest(plaintext) != envelope.execution.payload_digest:
            raise OfflineDeniedError("offline_payload_integrity_failed")
        return plaintext

    def acknowledge(self, execution_id: str, *, _authority=None) -> None:
        if _authority is not _OFFLINE_ACKNOWLEDGEMENT_AUTHORITY:
            raise PermissionError("offline_acknowledgement_requires_runtime_authority")
        with self._lock:
            self._ensure_open_locked()
            execution_id = _bounded(execution_id, "execution_id")
            if self._statuses.get(execution_id) == "committed":
                self._records.pop(execution_id, None)
                self._statuses.pop(execution_id, None)

    def snapshot(self) -> tuple[SyncEnvelope, ...]:
        with self._lock:
            self._ensure_open_locked()
            return tuple(sorted(
                (
                    envelope for execution_id, envelope in self._records.items()
                    if self._statuses.get(execution_id) == "committed"
                ),
                key=lambda envelope: envelope.sequence,
            ))

    def __len__(self) -> int:
        with self._lock:
            self._ensure_open_locked()
            return len(self._records)

T = TypeVar("T")

class OfflineRuntime:
    """Offline admission -> durable monotonic admission -> encrypted outbox -> verified commit -> sync."""
    def __init__(self, *, recovery: RecoveryLike, policy: OfflinePolicy, verifier: OfflineVerifier,
                 cipher: OfflineCipher, clock: Callable[[], int],
                 snapshot_authenticator: Callable[[OfflineSnapshot], bool],
                 max_snapshot_age: int = MAX_SNAPSHOT_AGE,
                 monotonic_anchor: MonotonicAnchorLike | None = None,
                 queue_path: str | None = None,
                 state_store: object | None = None,
                 sync_acknowledgement_trust_store: OfflineSyncAcknowledgementTrustStore | None = None,
                 reconnect_evidence_verifier: Callable[[OfflineReconnectChallenge, OfflineReconnectEvidence], bool] | None = None,
                 network_continuity_controller: object | None = None) -> None:
        if not callable(snapshot_authenticator) or not callable(clock):
            raise TypeError("offline_authenticator_and_clock_required")
        if isinstance(max_snapshot_age, bool) or not isinstance(max_snapshot_age, int) or max_snapshot_age < 0:
            raise ValueError("invalid_max_snapshot_age")
        self._recovery, self._policy, self._verifier = recovery, policy, verifier
        self._clock, self._snapshot_authenticator = clock, snapshot_authenticator
        # Reconciliation runs while the offline admission lock is held. Accept
        # only the canonical StateStore so an injected duck-typed callback cannot
        # execute arbitrary code inside that critical section.
        from .state import StateStore
        if state_store is not None and type(state_store) is not StateStore:
            raise TypeError("offline_authoritative_state_store_required")
        # The authoritative commit reader is fixed at composition time. Callers
        # cannot substitute a fabricated commit list during crash reconciliation.
        self._state_store = state_store
        if sync_acknowledgement_trust_store is not None and type(sync_acknowledgement_trust_store) is not OfflineSyncAcknowledgementTrustStore:
            raise TypeError("offline_sync_acknowledgement_trust_store_required")
        self._sync_acknowledgement_trust_store = sync_acknowledgement_trust_store
        if reconnect_evidence_verifier is not None and not callable(reconnect_evidence_verifier):
            raise TypeError("offline_reconnect_evidence_verifier_required")
        self._reconnect_evidence_verifier = reconnect_evidence_verifier
        if network_continuity_controller is not None:
            from .network_continuity import NetworkContinuityController
            if type(network_continuity_controller) is not NetworkContinuityController:
                raise TypeError("network_continuity_controller_required")
        self._network_continuity_controller = network_continuity_controller
        self._pending_reconnect_challenge: OfflineReconnectChallenge | None = None
        self._reconnect_verification_in_progress = False
        self._reconciliation_in_progress = False
        if queue_path is None:
            self._queue = OfflineSyncQueue(cipher)
        else:
            from .durable_offline_queue import DurableOfflineSyncQueue
            self._queue = DurableOfflineSyncQueue(queue_path, cipher)
        self._snapshot: OfflineSnapshot | None = None
        self._state = OfflineState.ONLINE
        self._lock = threading.RLock()
        self._closed = False
        self._max_snapshot_age = max_snapshot_age
        self._monotonic_anchor = monotonic_anchor
        self._highest_snapshot_issued_at: int | None = None
        self._highest_snapshot_id: str | None = None

    @property
    def network_continuity_gate_attached(self) -> bool:
        """Whether the optional NSCL controller is attached to this offline runtime.

        This reports wiring only; it does not attest the controller's trust roots,
        evidence provenance, replay authority, or clock.
        """
        return self._network_continuity_controller is not None

    def _require_network_admission(self, action, accepted_decisions: tuple[str, ...]) -> None:
        """Apply the optional authenticated NSCL gate at local execution boundaries."""
        controller = self._network_continuity_controller
        if controller is None:
            return
        from .network_continuity import NetworkAction
        if type(action) is not NetworkAction:
            raise TypeError("network_action_required")
        admission = controller.admit(action)
        decision_value = getattr(getattr(admission, "decision", None), "value", None)
        if decision_value not in accepted_decisions:
            reason = getattr(admission, "reason", "network_admission_denied")
            raise OfflineDeniedError(f"network_continuity_{action.value}_{reason}")

    def _authenticated_snapshot(self, snapshot: OfflineSnapshot) -> bool:
        if not isinstance(snapshot, OfflineSnapshot) or not snapshot.verify_integrity():
            return False
        try:
            return self._snapshot_authenticator(snapshot) is True
        except Exception:
            return False

    def _ensure_open_locked(self) -> None:
        if self._closed:
            raise RuntimeError("offline_runtime_closed")

    @property
    def state(self) -> OfflineState:
        with self._lock:
            self._ensure_open_locked()
            return self._state

    @property
    def queue(self) -> OfflineSyncQueue:
        with self._lock:
            self._ensure_open_locked()
            return self._queue

    def close(self) -> None:
        # Closing between enqueue and mark_committed could strand a real state commit.
        # Refuse shutdown while an operation or reconciliation owns the queue.
        with self._lock:
            if self._closed:
                return
            if (
                self._state in {OfflineState.EXECUTING, OfflineState.SYNCING}
                or self._reconciliation_in_progress
                or self._reconnect_verification_in_progress
            ):
                raise RuntimeError("offline_runtime_close_during_active_operation")
            close_queue = getattr(self._queue, "close", None)
            if callable(close_queue):
                close_queue()
            self._closed = True

    def reconcile_with_state(self) -> dict[str, int]:
        # Fence admission and lifecycle changes, but run state/cipher callbacks
        # outside the runtime lock to avoid lock inversion and callback stalls.
        with self._lock:
            self._ensure_open_locked()
            state_store = self._state_store
            queue = self._queue
            observed_state = self._state
            if state_store is None:
                raise RuntimeError("offline_authoritative_state_store_required")
            if self._reconciliation_in_progress:
                raise RuntimeError("offline_reconciliation_already_in_progress")
            if observed_state is OfflineState.EXECUTING:
                raise RuntimeError("offline_reconciliation_during_execution")
            if (
                observed_state in {OfflineState.RECONNECTING, OfflineState.SYNCING}
                or self._reconnect_verification_in_progress
            ):
                raise RuntimeError("offline_reconciliation_during_transition")
            self._reconciliation_in_progress = True
        try:
            list_commits = getattr(state_store, "list_commits", None)
            prepared_ids = getattr(queue, "prepared_execution_ids", None)
            prepared_execution = getattr(queue, "prepared_execution", None)
            reconcile = getattr(queue, "reconcile", None)
            if not all(callable(item) for item in (list_commits, prepared_ids, prepared_execution, reconcile)):
                raise RuntimeError("offline_state_reconciliation_contract_required")
            from .state import NORYXState, StateCommit
            state_version = state_store.version
            commits = list_commits()
            if type(commits) not in (tuple, list):
                raise RuntimeError("offline_state_commit_snapshot_invalid")
            committed_by_id = {}
            for item in commits:
                if (
                    type(item) is not StateCommit
                    or type(item.execution_id) is not str or not item.execution_id
                    or type(item.state) is not NORYXState
                ):
                    raise RuntimeError("offline_state_commit_identity_invalid")
                if item.execution_id in committed_by_id:
                    raise RuntimeError("offline_state_commit_identity_conflict")
                committed_by_id[item.execution_id] = item
            raw_prepared = prepared_ids()
            if type(raw_prepared) not in (tuple, list):
                raise RuntimeError("offline_prepared_execution_snapshot_invalid")
            if any(type(item) is not str or not item for item in raw_prepared):
                raise RuntimeError("offline_prepared_execution_identity_invalid")
            if len(set(raw_prepared)) != len(raw_prepared):
                raise RuntimeError("offline_prepared_execution_identity_conflict")
            committed, not_committed = set(), set()
            for execution_id in raw_prepared:
                # Durable queue decryption invokes a configured cipher; never
                # perform that callback under the runtime lifecycle lock.
                execution = prepared_execution(execution_id)
                if type(execution) is not OfflineExecution or execution.execution_id != execution_id:
                    raise RuntimeError("offline_prepared_execution_malformed")
                state_commit = committed_by_id.get(execution_id)
                if state_commit is None:
                    not_committed.add(execution_id)
                    continue
                if (
                    state_commit.principal_id != execution.principal_id
                    or state_commit.state.input_digest != execution.payload_digest
                ):
                    raise OfflineConflictError("offline_state_commit_binding_conflict")
                committed.add(execution_id)
            if state_store.version != state_version:
                raise OfflineConflictError("offline_state_changed_during_reconciliation")
            with self._lock:
                if (
                    not self._reconciliation_in_progress
                    or self._state is not observed_state
                    or self._state in {
                        OfflineState.EXECUTING, OfflineState.RECONNECTING, OfflineState.SYNCING,
                    }
                    or self._reconnect_verification_in_progress
                    or self._state_store is not state_store
                    or self._queue is not queue
                ):
                    raise OfflineConflictError("offline_runtime_changed_during_reconciliation")
                if prepared_ids() != raw_prepared:
                    raise OfflineConflictError("offline_queue_changed_during_reconciliation")
                if state_store.version != state_version:
                    raise OfflineConflictError("offline_state_changed_during_reconciliation")
                try:
                    # Keep StateStore commits from crossing the final version
                    # check while the prepared outbox rows are atomically
                    # promoted/discarded. Lock order is StateStore -> queue;
                    # no queue callback may re-enter StateStore here.
                    return state_store._run_if_version(
                        state_version,
                        lambda: reconcile(
                            committed=committed,
                            not_committed=not_committed,
                            _authority=_OFFLINE_RECONCILIATION_AUTHORITY,
                        ),
                    )
                except RuntimeError as exc:
                    if str(exc) == "state_store_version_changed":
                        raise OfflineConflictError(
                            "offline_state_changed_during_reconciliation"
                        ) from None
                    raise
        finally:
            with self._lock:
                self._reconciliation_in_progress = False

    def install_snapshot(self, snapshot: OfflineSnapshot) -> None:
        if not self._authenticated_snapshot(snapshot):
            raise OfflineDeniedError("invalid_offline_snapshot")
        now = self._clock()
        if snapshot.issued_at > now or now - snapshot.issued_at > self._max_snapshot_age:
            raise OfflineDeniedError("stale_offline_snapshot")
        if self._monotonic_anchor is not None:
            try:
                anchored = self._monotonic_anchor.accept(snapshot.issued_at, snapshot.snapshot_id)
            except Exception as exc:
                raise OfflineDeniedError("offline_anchor_unavailable") from exc
            if anchored is not True:
                raise OfflineDeniedError("offline_snapshot_rollback")
        with self._lock:
            self._ensure_open_locked()
            if self._reconciliation_in_progress:
                raise OfflineDeniedError("offline_snapshot_change_during_reconciliation")
            if self._state is OfflineState.EXECUTING:
                raise OfflineDeniedError("offline_snapshot_change_during_execution")
            if self._state is OfflineState.SYNCING:
                raise OfflineDeniedError("offline_snapshot_change_during_sync")
            if self._highest_snapshot_issued_at is not None:
                if snapshot.issued_at < self._highest_snapshot_issued_at:
                    raise OfflineDeniedError("offline_snapshot_rollback")
                if snapshot.issued_at == self._highest_snapshot_issued_at and snapshot.snapshot_id != self._highest_snapshot_id:
                    raise OfflineDeniedError("offline_snapshot_same_epoch_conflict")
            self._snapshot = snapshot
            self._highest_snapshot_issued_at = snapshot.issued_at
            self._highest_snapshot_id = snapshot.snapshot_id
            self._state = OfflineState.READY

    def disconnect(self) -> None:
        with self._lock:
            self._ensure_open_locked()
            if self._reconciliation_in_progress:
                raise OfflineDeniedError("offline_disconnect_during_reconciliation")
            if self._state is OfflineState.EXECUTING:
                raise OfflineDeniedError("offline_disconnect_during_execution")
            if self._reconnect_verification_in_progress or self._state is OfflineState.SYNCING:
                raise OfflineDeniedError("offline_disconnect_during_reconnect")
            self._pending_reconnect_challenge = None
            self._state = OfflineState.READY if self._snapshot is not None else OfflineState.DISCONNECTED

    def _admit(self, execution: OfflineExecution, payload: bytes) -> int:
        with self._lock:
            self._ensure_open_locked()
            if self._reconciliation_in_progress:
                raise OfflineDeniedError("offline_reconciliation_in_progress")
            if self._reconnect_verification_in_progress:
                raise OfflineDeniedError("offline_reconnect_verification_in_progress")
            if self._state is OfflineState.EXECUTING:
                raise OfflineDeniedError("offline_execution_already_in_progress")
            if self._state in {OfflineState.RECONNECTING, OfflineState.SYNCING}:
                raise OfflineDeniedError("offline_reconnect_in_progress")
            if self._state not in {OfflineState.READY, OfflineState.SYNC_PENDING}:
                raise OfflineDeniedError("offline_runtime_not_admitting")
            snapshot = self._snapshot
        if snapshot is None or not self._authenticated_snapshot(snapshot):
            raise OfflineDeniedError("offline_snapshot_required")
        now = self._clock()
        if snapshot.issued_at > now or now - snapshot.issued_at > self._max_snapshot_age:
            with self._lock:
                if self._snapshot is snapshot:
                    self._state = OfflineState.RECOVERY
            raise OfflineDeniedError("stale_offline_snapshot")
        if snapshot.principal_id != execution.principal_id:
            raise OfflineDeniedError("offline_identity_mismatch")
        if execution.capability not in snapshot.capabilities:
            raise OfflineDeniedError("offline_capability_denied")
        if execution.base_state_version != snapshot.state_version:
            raise OfflineDeniedError("offline_state_version_mismatch")
        if not isinstance(payload, bytes) or not 0 < len(payload) <= MAX_PAYLOAD_BYTES:
            raise ValueError("invalid_payload")
        if _digest(payload) != execution.payload_digest:
            raise OfflineDeniedError("offline_payload_mismatch")
        try:
            policy_allowed = self._policy.authorize(
                principal_id=execution.principal_id,
                operation=execution.operation,
                offline=True,
            )
        except Exception:
            policy_allowed = False
        if policy_allowed is not True:
            raise OfflineDeniedError("offline_policy_denied")
        try:
            recovery_state, epoch = self._recovery.snapshot()
        except Exception:
            raise OfflineDeniedError("offline_recovery_unavailable") from None
        if str(getattr(recovery_state, "value", recovery_state)).lower() != "normal":
            with self._lock:
                if self._snapshot is snapshot:
                    self._state = OfflineState.RECOVERY
            raise OfflineDeniedError("offline_recovery_denied")
        from .network_continuity import NetworkAction
        self._require_network_admission(
            NetworkAction.LOCAL_COMPUTE, ("allow_local",),
        )
        with self._lock:
            self._ensure_open_locked()
            if self._reconciliation_in_progress:
                raise OfflineDeniedError("offline_reconciliation_in_progress")
            if self._reconnect_verification_in_progress or self._snapshot is not snapshot:
                raise OfflineDeniedError("offline_snapshot_changed_during_admission")
            if self._state is OfflineState.EXECUTING:
                raise OfflineDeniedError("offline_execution_already_in_progress")
            if self._state not in {OfflineState.READY, OfflineState.SYNC_PENDING}:
                raise OfflineDeniedError("offline_runtime_not_admitting")
            self._state = OfflineState.EXECUTING
            return epoch

    def execute(self, *, execution: OfflineExecution, payload: bytes, result: T | None = None,
                execute: Callable[[], T] | None = None, commit: Callable[[OfflineExecution, T], None]) -> SyncEnvelope:
        if (result is None) == (execute is None):
            raise ValueError("provide_exactly_one_result_source")
        epoch = self._admit(execution, payload)
        envelope = None
        commit_attempted = False
        try:
            envelope = self._queue.enqueue(execution, payload)
            def critical() -> None:
                nonlocal commit_attempted
                produced = execute() if execute is not None else result
                try:
                    verified = self._verifier.verify(produced)
                except Exception:
                    verified = False
                if verified is not True:
                    raise OfflineDeniedError("offline_result_unverified")
                from .network_continuity import NetworkAction
                self._require_network_admission(
                    NetworkAction.LOCAL_COMMIT,
                    ("allow_local", "queue_for_reconciliation"),
                )
                commit_attempted = True
                commit(execution, produced)  # type: ignore[arg-type]
                self._queue.mark_committed(
                    execution.execution_id,
                    _authority=_OFFLINE_RECONCILIATION_AUTHORITY,
                )
            self._recovery.run_if_normal(critical, expected_epoch=epoch)
        except Exception:
            if envelope is not None and not commit_attempted:
                discard_prepared = getattr(self._queue, "discard_prepared", None)
                if callable(discard_prepared):
                    discard_prepared(execution.execution_id)
            with self._lock:
                self._state = OfflineState.RECOVERY
            raise
        with self._lock:
            self._state = OfflineState.SYNC_PENDING
        return envelope

    def begin_reconnect(self) -> OfflineReconnectChallenge:
        """Create a one-use challenge after validating the installed snapshot."""
        with self._lock:
            self._ensure_open_locked()
            if self._reconciliation_in_progress:
                raise OfflineDeniedError("offline_reconciliation_in_progress")
            if self._reconnect_verification_in_progress:
                raise OfflineDeniedError("offline_reconnect_verification_in_progress")
            if self._state is OfflineState.EXECUTING:
                raise OfflineDeniedError("offline_reconnect_during_execution")
            if self._state not in {OfflineState.READY, OfflineState.SYNC_PENDING}:
                raise OfflineDeniedError("offline_reconnect_state_denied")
            snapshot = self._snapshot
            verifier = self._reconnect_evidence_verifier
        if snapshot is None or not self._authenticated_snapshot(snapshot):
            raise OfflineDeniedError("offline_snapshot_required")
        if verifier is None:
            raise OfflineDeniedError("offline_reconnect_connector_verifier_required")
        try:
            now = self._clock()
        except Exception:
            raise OfflineDeniedError("offline_reconnect_clock_unavailable") from None
        if type(now) is not int or now <= 0:
            raise OfflineDeniedError("offline_reconnect_clock_invalid")
        challenge = OfflineReconnectChallenge(
            nonce=secrets.token_hex(32), principal_id=snapshot.principal_id,
            snapshot_id=snapshot.snapshot_id, issued_at=now, expires_at=now + 60,
        )
        with self._lock:
            self._ensure_open_locked()
            if (self._reconciliation_in_progress
                    or self._reconnect_verification_in_progress or self._snapshot is not snapshot
                    or self._reconnect_evidence_verifier is not verifier
                    or self._state not in {OfflineState.READY, OfflineState.SYNC_PENDING}):
                raise OfflineDeniedError("offline_reconnect_state_changed")
            self._pending_reconnect_challenge = challenge
            self._state = OfflineState.RECONNECTING
            return challenge

    def reconnect(self, *, challenge: OfflineReconnectChallenge,
                  evidence: OfflineReconnectEvidence) -> tuple[SyncEnvelope, ...]:
        """Verify live channel evidence outside runtime locks, then revalidate state."""
        with self._lock:
            self._ensure_open_locked()
            if self._reconnect_verification_in_progress:
                raise OfflineDeniedError("offline_reconnect_verification_in_progress")
            pending = self._pending_reconnect_challenge
            snapshot = self._snapshot
            verifier = self._reconnect_evidence_verifier
        authenticated = snapshot is not None and self._authenticated_snapshot(snapshot)
        with self._lock:
            self._ensure_open_locked()
            if pending is None:
                raise OfflineDeniedError("offline_reconnect_evidence_required")
            if (self._reconnect_verification_in_progress
                    or self._pending_reconnect_challenge != pending
                    or self._snapshot is not snapshot
                    or self._reconnect_evidence_verifier is not verifier):
                raise OfflineDeniedError("offline_reconnect_state_changed")
            # Consume before validation: every presented challenge is one-use.
            # Set the fence before releasing the lock so no second reconnect or
            # offline execution can enter while the clock/verifier runs.
            self._pending_reconnect_challenge = None
            if (verifier is None or type(challenge) is not OfflineReconnectChallenge
                    or type(evidence) is not OfflineReconnectEvidence
                    or challenge != pending or not authenticated):
                self._state = (
                    OfflineState.SYNC_PENDING if len(self._queue)
                    else OfflineState.READY
                )
                raise OfflineDeniedError("offline_reconnect_evidence_required")
            self._reconnect_verification_in_progress = True

        try:
            # Clock providers are composition callbacks too; never invoke one
            # while holding the runtime lock.
            try:
                now = self._clock()
                valid = (
                    type(now) is int and challenge.issued_at <= now < challenge.expires_at
                    and evidence.nonce == challenge.nonce
                    and evidence.principal_id == challenge.principal_id == snapshot.principal_id
                    and evidence.snapshot_id == challenge.snapshot_id == snapshot.snapshot_id
                    and type(evidence.peer_identity) is str and bool(evidence.peer_identity.strip())
                    and type(evidence.channel_binding_digest) is str
                    and len(evidence.channel_binding_digest) == 64
                    and all(ch in "0123456789abcdef" for ch in evidence.channel_binding_digest)
                    and type(evidence.issued_at) is int
                    and challenge.issued_at <= evidence.issued_at <= now
                    and type(evidence.expires_at) is int
                    and now < evidence.expires_at <= challenge.expires_at
                    and type(evidence.proof) is bytes and 1 <= len(evidence.proof) <= 4096
                )
            except Exception:
                valid = False
            if not valid:
                raise OfflineDeniedError("offline_reconnect_evidence_invalid")
            try:
                verified = verifier(challenge, evidence)
            except Exception:
                verified = False
            with self._lock:
                current = (
                    self._reconnect_verification_in_progress
                    and self._snapshot is snapshot
                    and self._state is OfflineState.RECONNECTING
                    and self._reconnect_evidence_verifier is verifier
                )
                if not current:
                    raise OfflineDeniedError("offline_reconnect_state_changed_during_verification")
                if verified is not True:
                    raise OfflineDeniedError("offline_reconnect_channel_not_authenticated")
                self._state = OfflineState.SYNCING
                return self._queue.snapshot()
        finally:
            with self._lock:
                self._reconnect_verification_in_progress = False
                if self._snapshot is snapshot and self._state is OfflineState.RECONNECTING:
                    self._state = (
                        OfflineState.SYNC_PENDING if len(self._queue)
                        else OfflineState.READY
                    )

    def acknowledge_synced(
        self,
        execution_id: str,
        *,
        acknowledgement: OfflineSyncAcknowledgement | None = None,
        remote_state_version: str | None = None,
        conflict: bool = False,
    ) -> None:
        with self._lock:
            self._ensure_open_locked()
            if self._reconciliation_in_progress:
                raise OfflineDeniedError("offline_acknowledgement_during_reconciliation")
            if self._state is OfflineState.EXECUTING:
                raise OfflineDeniedError("offline_acknowledgement_during_execution")
            if self._reconnect_verification_in_progress or self._state is OfflineState.RECONNECTING:
                raise OfflineDeniedError("offline_acknowledgement_during_reconnect")
            if conflict:
                self._state = OfflineState.CONFLICT
                raise OfflineConflictError("offline_sync_conflict")
            _bounded(execution_id, "execution_id")
            matching = next(
                (item for item in self._queue.snapshot()
                 if item.execution.execution_id == execution_id),
                None,
            )
            if matching is None:
                raise KeyError(execution_id)
            if (
                type(remote_state_version) is not str
                or remote_state_version != matching.execution.base_state_version
            ):
                self._state = OfflineState.CONFLICT
                raise OfflineConflictError("offline_state_version_conflict")
            trust_store = self._sync_acknowledgement_trust_store
            if trust_store is None or type(acknowledgement) is not OfflineSyncAcknowledgement:
                raise OfflineDeniedError("signed_offline_sync_acknowledgement_required")
            observed_state = self._state
            observed_digest = matching.record_digest
            observed_sequence = matching.sequence

        # Trust-store verification invokes its configured clock. Treat it as
        # an external composition callback and keep it outside the runtime lock.
        if trust_store.verify(
            acknowledgement,
            execution_id=execution_id,
            envelope_digest=observed_digest,
            sequence=observed_sequence,
            remote_state_version=remote_state_version,
        ) is not True:
            raise OfflineDeniedError("offline_sync_acknowledgement_invalid")

        with self._lock:
            self._ensure_open_locked()
            if (
                self._reconciliation_in_progress
                or self._state is not observed_state
                or self._state is OfflineState.EXECUTING
                or self._reconnect_verification_in_progress
                or self._state is OfflineState.RECONNECTING
                or self._sync_acknowledgement_trust_store is not trust_store
            ):
                raise OfflineDeniedError("offline_acknowledgement_state_changed")
            current = next(
                (item for item in self._queue.snapshot()
                 if item.execution.execution_id == execution_id),
                None,
            )
            if (
                current is None
                or current.record_digest != observed_digest
                or current.sequence != observed_sequence
                or current.execution.base_state_version != remote_state_version
            ):
                raise OfflineDeniedError("offline_acknowledgement_envelope_changed")
            self._queue.acknowledge(
                execution_id, _authority=_OFFLINE_ACKNOWLEDGEMENT_AUTHORITY
            )
            self._state = OfflineState.SYNC_PENDING if len(self._queue) else OfflineState.ONLINE
