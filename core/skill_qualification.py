"""Evidence-gated qualification lifecycle for NORYX7 agent skills.

Qualification is deliberately separate from authorization: an approved skill
may be considered for dispatch, but every request still passes principal,
identity and ActionGate policy checks.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import sqlite3
from threading import RLock
from typing import Callable
import re

from .sqlite_utils import enable_wal
from .identity import AgentAttestation, AgentIdentity, AgentIdentityAuthority, IdentityRegistry

_VALID_STATES = frozenset({
    "proposed", "sandboxed", "tested", "approved", "monitored",
    "suspended", "revoked",
})
_HEX_DIGEST = re.compile(r"^[0-9a-f]{64}$")
_TERMINAL = frozenset({"revoked"})


@dataclass(frozen=True)
class SkillQualification:
    agent_id: str
    skill_name: str
    version: str
    status: str
    evidence_digest: str
    actor_id: str
    revision: int


class SkillQualificationRegistry:
    """Thread-safe qualification ledger; no transition grants execution authority."""

    def __init__(
        self,
        *,
        authorize_approver: Callable[[str, str, str, str], bool] | None = None,
        identity_registry: IdentityRegistry | None = None,
        sqlite_path: str | None = None,
    ) -> None:
        if sqlite_path is not None:
            if type(sqlite_path) is not str or not sqlite_path.strip() or sqlite_path == ":memory:":
                raise ValueError("durable_skill_qualification_path_required")
            try:
                path_length = len(sqlite_path.encode("utf-8"))
            except UnicodeEncodeError:
                raise ValueError("durable_skill_qualification_path_invalid_unicode") from None
            if path_length > 4096:
                raise ValueError("durable_skill_qualification_path_invalid")
        if identity_registry is not None and type(identity_registry) is not IdentityRegistry:
            raise TypeError("invalid_skill_reviewer_identity_registry")
        self._authorize_approver = authorize_approver
        self._identity_registry = identity_registry
        self._reviewer_attestations: dict[tuple[str, str, str, int], AgentAttestation] = {}
        self._records: dict[tuple[str, str, str], SkillQualification] = {}
        self._lock = RLock()
        self._closed = False
        self._db = None
        if sqlite_path is not None:
            self._db = sqlite3.connect(sqlite_path, timeout=30, isolation_level=None, check_same_thread=False)
            enable_wal(self._db)
            self._db.execute("PRAGMA synchronous=FULL")
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS skill_qualifications ("
                "agent_id TEXT NOT NULL, skill_name TEXT NOT NULL, version TEXT NOT NULL, "
                "status TEXT NOT NULL, evidence_digest TEXT NOT NULL, actor_id TEXT NOT NULL, "
                "revision INTEGER NOT NULL, PRIMARY KEY(agent_id, skill_name, version))"
            )
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS skill_qualification_events ("
                "sequence INTEGER PRIMARY KEY AUTOINCREMENT, agent_id TEXT NOT NULL, "
                "skill_name TEXT NOT NULL, version TEXT NOT NULL, revision INTEGER NOT NULL, "
                "transition TEXT NOT NULL, status TEXT NOT NULL, evidence_digest TEXT NOT NULL, "
                "actor_id TEXT NOT NULL, previous_digest TEXT NOT NULL, event_digest TEXT NOT NULL)"
            )
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS skill_reviewer_attestations ("
                "agent_id TEXT NOT NULL, skill_name TEXT NOT NULL, version TEXT NOT NULL, "
                "revision INTEGER NOT NULL, reviewer_id TEXT NOT NULL, public_key BLOB NOT NULL, "
                "statement BLOB NOT NULL, signature BLOB NOT NULL, "
                "PRIMARY KEY(agent_id, skill_name, version, revision))"
            )
            for row in self._db.execute(
                "SELECT agent_id, skill_name, version, status, evidence_digest, actor_id, revision "
                "FROM skill_qualifications"
            ):
                record = self._record_from_row(row)
                self._records[(record.agent_id, record.skill_name, record.version)] = record
            # Existing databases receive an explicit snapshot anchor; it does not
            # pretend to reconstruct transitions that predate this audit ledger.
            if self._db.execute("SELECT 1 FROM skill_qualification_events LIMIT 1").fetchone() is None:
                for record in sorted(self._records.values(), key=lambda item: (
                    item.agent_id, item.skill_name, item.version
                )):
                    self._append_audit_event(record, "legacy_snapshot")
            self._validate_audit_chain()

    @staticmethod
    def _audit_digest(payload: dict[str, object]) -> str:
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(encoded.encode("utf-8", errors="strict")).hexdigest()

    def _append_audit_event(self, record: SkillQualification, transition: str) -> None:
        if self._db is None:
            return
        previous = self._db.execute(
            "SELECT event_digest FROM skill_qualification_events ORDER BY sequence DESC LIMIT 1"
        ).fetchone()
        previous_digest = previous[0] if previous else ""
        payload = {
            "agent_id": record.agent_id, "skill_name": record.skill_name,
            "version": record.version, "revision": record.revision,
            "transition": transition, "status": record.status,
            "evidence_digest": record.evidence_digest, "actor_id": record.actor_id,
            "previous_digest": previous_digest,
        }
        event_digest = self._audit_digest(payload)
        self._db.execute(
            "INSERT INTO skill_qualification_events "
            "(agent_id, skill_name, version, revision, transition, status, evidence_digest, "
            "actor_id, previous_digest, event_digest) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (record.agent_id, record.skill_name, record.version, record.revision,
             transition, record.status, record.evidence_digest, record.actor_id,
             previous_digest, event_digest),
        )

    def _validate_audit_chain(self) -> None:
        if self._db is None:
            return

        # Rebuild the durable snapshot on every guarded operation. This keeps
        # long-lived registry instances coherent with transitions committed by
        # other processes and prevents appending onto an unverified event tail.
        persisted = {}
        for row in self._db.execute(
            "SELECT agent_id, skill_name, version, status, evidence_digest, actor_id, revision "
            "FROM skill_qualifications"
        ):
            record = self._record_from_row(row)
            persisted[(record.agent_id, record.skill_name, record.version)] = record

        previous_digest = ""
        latest = {}
        expected_sequence = 1
        for row in self._db.execute(
            "SELECT sequence, agent_id, skill_name, version, revision, transition, status, "
            "evidence_digest, actor_id, previous_digest, event_digest "
            "FROM skill_qualification_events ORDER BY sequence"
        ):
            if type(row) is not tuple or len(row) != 11:
                raise RuntimeError("skill_qualification_audit_chain_invalid")
            (sequence, agent_id, skill_name, version, revision, transition, status,
             evidence_digest, actor_id, recorded_previous, recorded_digest) = row
            if type(sequence) is not int or sequence != expected_sequence:
                raise RuntimeError("skill_qualification_audit_chain_invalid")
            expected_sequence += 1
            payload = {
                "agent_id": agent_id, "skill_name": skill_name, "version": version,
                "revision": revision, "transition": transition, "status": status,
                "evidence_digest": evidence_digest, "actor_id": actor_id,
                "previous_digest": recorded_previous,
            }
            if (
                type(recorded_previous) is not str or recorded_previous != previous_digest
                or type(recorded_digest) is not str
                or recorded_digest != self._audit_digest(payload)
                or type(revision) is not int or revision < 1
                or transition not in {"legacy_snapshot", "proposed", "transition"}
                or not all(self._valid_text(value) for value in (agent_id, skill_name, version, actor_id))
                or type(status) is not str or status not in _VALID_STATES
                or (evidence_digest and not self._valid_digest(evidence_digest))
                or (status == "proposed" and evidence_digest != "")
                or (status != "proposed" and not evidence_digest)
            ):
                raise RuntimeError("skill_qualification_audit_chain_invalid")
            key = (agent_id, skill_name, version)
            prior = latest.get(key)
            if transition == "legacy_snapshot":
                if prior is not None:
                    raise RuntimeError("skill_qualification_audit_chain_invalid")
            elif transition == "proposed":
                if prior is not None or revision != 1 or status != "proposed":
                    raise RuntimeError("skill_qualification_audit_chain_invalid")
            else:
                allowed_transitions = {
                    "proposed": {"sandboxed", "suspended", "revoked"},
                    "sandboxed": {"tested", "suspended", "revoked"},
                    "tested": {"approved", "suspended", "revoked"},
                    "approved": {"monitored", "suspended", "revoked"},
                    "monitored": {"suspended", "revoked"},
                    "suspended": {"sandboxed", "revoked"},
                    "revoked": set(),
                }
                if (
                    prior is None
                    or revision != prior[0] + 1
                    or status not in allowed_transitions[prior[1]]
                ):
                    raise RuntimeError("skill_qualification_audit_chain_invalid")
            previous_digest = recorded_digest
            latest[key] = (revision, status, evidence_digest, actor_id)
        expected = {
            key: (record.revision, record.status, record.evidence_digest, record.actor_id)
            for key, record in persisted.items()
        }
        if latest != expected:
            raise RuntimeError("skill_qualification_audit_state_mismatch")
        self._validate_reviewer_attestations()
        self._records = persisted

    @classmethod
    def _record_from_row(cls, row) -> SkillQualification:
        """Validate durable qualification evidence without SQLite coercion."""
        try:
            if type(row) is not tuple or len(row) != 7:
                raise ValueError
            agent_id, skill_name, version, status, evidence_digest, actor_id, revision = row
            if (
                not all(cls._valid_text(value) for value in (agent_id, skill_name, version, actor_id))
                or type(status) is not str or status not in _VALID_STATES
                or type(evidence_digest) is not str
                or (evidence_digest and not cls._valid_digest(evidence_digest))
                or type(revision) is not int or revision < 1
            ):
                raise ValueError
            if status == "proposed" and evidence_digest:
                raise ValueError
            if status != "proposed" and not evidence_digest:
                raise ValueError
            return SkillQualification(
                agent_id, skill_name, version, status, evidence_digest, actor_id, revision,
            )
        except (TypeError, ValueError, UnicodeError):
            raise RuntimeError("persisted_skill_qualification_malformed") from None

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("skill_qualification_registry_closed")

    @staticmethod
    def _valid_text(value: str, limit: int = 256) -> bool:
        if type(value) is not str or not value.strip():
            return False
        try:
            return len(value.encode("utf-8")) <= limit
        except UnicodeEncodeError:
            return False

    @staticmethod
    def _valid_digest(value: str) -> bool:
        return type(value) is str and bool(_HEX_DIGEST.fullmatch(value))

    @staticmethod
    def reviewer_statement(
        agent_id: str, skill_name: str, version: str,
        evidence_digest: str, revision: int,
    ) -> bytes:
        if (
            not all(SkillQualificationRegistry._valid_text(value) for value in (agent_id, skill_name, version))
            or not SkillQualificationRegistry._valid_digest(evidence_digest)
            or type(revision) is not int or revision < 1
        ):
            raise ValueError("invalid_skill_reviewer_statement")
        payload = {
            "agent_id": agent_id, "skill_name": skill_name, "version": version,
            "evidence_digest": evidence_digest, "revision": revision,
        }
        encoded = json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        ).encode("utf-8", errors="strict")
        return b"noryx7/skill-review/v1\x00" + encoded

    def _validate_reviewer_attestations(self) -> None:
        if self._identity_registry is None:
            return
        if self._db is None:
            for key, record in self._records.items():
                if record.status not in {"approved", "monitored"}:
                    continue
                candidates = [
                    (revision, attestation)
                    for (agent_id, skill_name, version, revision), attestation
                    in self._reviewer_attestations.items()
                    if (agent_id, skill_name, version) == key
                ]
                if not candidates:
                    raise RuntimeError("skill_reviewer_attestation_missing")
                _revision, attestation = max(candidates, key=lambda item: item[0])
                if not AgentIdentityAuthority.verify(attestation):
                    raise RuntimeError("skill_reviewer_attestation_invalid")
            return
        approvals = self._db.execute(
            "SELECT agent_id, skill_name, version, revision, evidence_digest, actor_id "
            "FROM skill_qualification_events WHERE status='approved'"
        ).fetchall()
        stored_count = self._db.execute(
            "SELECT COUNT(*) FROM skill_reviewer_attestations"
        ).fetchone()
        if (
            type(stored_count) is not tuple or len(stored_count) != 1
            or type(stored_count[0]) is not int or stored_count[0] != len(approvals)
        ):
            raise RuntimeError("skill_reviewer_attestation_orphaned")
        for row in approvals:
            if type(row) is not tuple or len(row) != 6:
                raise RuntimeError("skill_reviewer_attestation_malformed")
            agent_id, skill_name, version, revision, digest, reviewer_id = row
            stored = self._db.execute(
                "SELECT public_key, statement, signature FROM skill_reviewer_attestations "
                "WHERE agent_id=? AND skill_name=? AND version=? AND revision=?",
                (agent_id, skill_name, version, revision),
            ).fetchone()
            if (
                stored is None or type(stored) is not tuple or len(stored) != 3
                or type(stored[0]) is not bytes or len(stored[0]) != 32
                or type(stored[1]) is not bytes or type(stored[2]) is not bytes
            ):
                raise RuntimeError("skill_reviewer_attestation_missing")
            attestation = AgentAttestation(
                AgentIdentity(reviewer_id, bytes(stored[0])),
                bytes(stored[1]), bytes(stored[2]),
            )
            if (
                stored[1] != self.reviewer_statement(
                    agent_id, skill_name, version, digest, revision,
                )
                or not AgentIdentityAuthority.verify(attestation)
            ):
                raise RuntimeError("skill_reviewer_attestation_invalid")

    def _reviewer_is_currently_trusted(self, record: SkillQualification) -> bool:
        if self._identity_registry is None:
            return True
        key = (record.agent_id, record.skill_name, record.version)
        if self._db is None:
            candidates = [
                (revision, attestation)
                for (agent_id, skill_name, version, revision), attestation
                in self._reviewer_attestations.items()
                if (agent_id, skill_name, version) == key
            ]
            if not candidates:
                return False
            _revision, attestation = max(candidates, key=lambda item: item[0])
            return AgentIdentityAuthority.verify(attestation, self._identity_registry)
        row = self._db.execute(
            "SELECT revision, actor_id FROM skill_qualification_events "
            "WHERE agent_id=? AND skill_name=? AND version=? AND status='approved' "
            "ORDER BY revision DESC LIMIT 1",
            key,
        ).fetchone()
        if row is None or type(row) is not tuple or len(row) != 2:
            return False
        revision, reviewer_id = row
        stored = self._db.execute(
            "SELECT public_key, statement, signature FROM skill_reviewer_attestations "
            "WHERE agent_id=? AND skill_name=? AND version=? AND revision=?",
            (*key, revision),
        ).fetchone()
        if (
            stored is None or type(stored) is not tuple or len(stored) != 3
            or type(stored[0]) is not bytes or len(stored[0]) != 32
            or type(stored[1]) is not bytes or type(stored[2]) is not bytes
        ):
            return False
        attestation = AgentAttestation(
            AgentIdentity(reviewer_id, bytes(stored[0])),
            bytes(stored[1]), bytes(stored[2]),
        )
        return AgentIdentityAuthority.verify(attestation, self._identity_registry)

    def propose(self, agent_id: str, skill_name: str, version: str, *, proposer_id: str) -> SkillQualification:
        if not all(self._valid_text(v) for v in (agent_id, skill_name, version, proposer_id)):
            raise ValueError("invalid_skill_qualification_identity")
        key = (agent_id, skill_name, version)
        with self._lock:
            self._ensure_open()
            if self._db is not None:
                self._validate_audit_chain()
            if key in self._records:
                raise ValueError("skill_qualification_already_exists")
            record = SkillQualification(agent_id, skill_name, version, "proposed", "", proposer_id, 1)
            if self._db is not None:
                self._db.execute("BEGIN IMMEDIATE")
                try:
                    self._validate_audit_chain()
                    if key in self._records:
                        raise ValueError("skill_qualification_already_exists")
                    self._db.execute(
                        "INSERT INTO skill_qualifications VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (record.agent_id, record.skill_name, record.version, record.status,
                         record.evidence_digest, record.actor_id, record.revision),
                    )
                    self._append_audit_event(record, "proposed")
                    self._db.execute("COMMIT")
                except sqlite3.IntegrityError as exc:
                    self._db.execute("ROLLBACK")
                    if "UNIQUE constraint failed" in str(exc) or "PRIMARY KEY" in str(exc):
                        raise ValueError("skill_qualification_already_exists") from exc
                    raise
                except BaseException:
                    if self._db.in_transaction:
                        self._db.execute("ROLLBACK")
                    raise
            self._records[key] = record
            return record

    def transition(
        self,
        agent_id: str,
        skill_name: str,
        version: str,
        *,
        expected_status: str,
        new_status: str,
        actor_id: str,
        evidence_digest: str,
        tests_passed: bool | None = None,
        reviewer_attestation: AgentAttestation | None = None,
    ) -> SkillQualification:
        if not all(self._valid_text(v) for v in (agent_id, skill_name, version, actor_id)):
            raise ValueError("invalid_skill_qualification_identity")
        if (
            type(expected_status) is not str or expected_status not in _VALID_STATES
            or type(new_status) is not str or new_status not in _VALID_STATES
        ):
            raise ValueError("invalid_skill_qualification_status")
        if not self._valid_digest(evidence_digest):
            raise ValueError("qualification_evidence_digest_required")

        allowed = {
            "proposed": {"sandboxed", "suspended", "revoked"},
            "sandboxed": {"tested", "suspended", "revoked"},
            "tested": {"approved", "suspended", "revoked"},
            "approved": {"monitored", "suspended", "revoked"},
            "monitored": {"suspended", "revoked"},
            "suspended": {"sandboxed", "revoked"},
            "revoked": set(),
        }
        if new_status not in allowed[expected_status]:
            raise PermissionError("invalid_skill_qualification_transition")
        if new_status == "tested" and tests_passed is not True:
            raise PermissionError("passing_test_evidence_required")
        key = (agent_id, skill_name, version)
        with self._lock:
            self._ensure_open()
            if self._db is not None:
                self._validate_audit_chain()
            current = self._records.get(key)
            if current is None:
                raise KeyError("skill_qualification_not_found")
            if current.status != expected_status:
                raise RuntimeError("skill_qualification_state_conflict")
            # Do not consult the approver for a stale or nonexistent transition.
            # Approval remains an additional gate, never a dispatch capability.
            if new_status == "approved":
                if actor_id == agent_id:
                    raise PermissionError("independent_approver_required")
                if self._identity_registry is not None:
                    expected_statement = self.reviewer_statement(
                        agent_id, skill_name, version, evidence_digest, current.revision + 1,
                    )
                    if (
                        type(reviewer_attestation) is not AgentAttestation
                        or reviewer_attestation.identity.agent_id != actor_id
                        or reviewer_attestation.statement != expected_statement
                        or not AgentIdentityAuthority.verify(
                            reviewer_attestation, self._identity_registry,
                        )
                    ):
                        raise PermissionError("signed_skill_reviewer_attestation_required")
                else:
                    if self._authorize_approver is None:
                        raise PermissionError("independent_approver_required")
                    try:
                        authorized = self._authorize_approver(
                            actor_id, agent_id, skill_name, evidence_digest
                        )
                    except Exception:
                        authorized = False
                    if authorized is not True:
                        raise PermissionError("skill_approval_not_authorized")
            updated = SkillQualification(
                agent_id, skill_name, version, new_status,
                evidence_digest, actor_id, current.revision + 1,
            )
            if self._db is not None:
                self._db.execute("BEGIN IMMEDIATE")
                try:
                    self._validate_audit_chain()
                    cursor = self._db.execute(
                        "UPDATE skill_qualifications SET status=?, evidence_digest=?, actor_id=?, revision=? "
                        "WHERE agent_id=? AND skill_name=? AND version=? AND status=? AND revision=?",
                        (updated.status, updated.evidence_digest, updated.actor_id, updated.revision,
                         agent_id, skill_name, version, expected_status, current.revision),
                    )
                    if cursor.rowcount != 1:
                        raise RuntimeError("skill_qualification_persistent_state_conflict")
                    self._append_audit_event(updated, "transition")
                    if new_status == "approved" and self._identity_registry is not None:
                        self._db.execute(
                            "INSERT INTO skill_reviewer_attestations "
                            "(agent_id, skill_name, version, revision, reviewer_id, public_key, statement, signature) "
                            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                            (agent_id, skill_name, version, updated.revision, actor_id,
                             reviewer_attestation.identity.public_key,
                             reviewer_attestation.statement, reviewer_attestation.signature),
                        )
                    self._db.execute("COMMIT")
                except BaseException:
                    if self._db.in_transaction:
                        self._db.execute("ROLLBACK")
                    raise
            self._records[key] = updated
            if new_status == "approved" and self._identity_registry is not None:
                self._reviewer_attestations[(agent_id, skill_name, version, updated.revision)] = reviewer_attestation
            return updated

    def get(self, agent_id: str, skill_name: str, version: str) -> SkillQualification | None:
        if not all(self._valid_text(value) for value in (agent_id, skill_name, version)):
            return None
        with self._lock:
            self._ensure_open()
            key = (agent_id, skill_name, version)
            if self._db is not None:
                # The audit chain and qualification row are one authorization
                # snapshot; a concurrent transition cannot split the read.
                owns_transaction = not self._db.in_transaction
                if owns_transaction:
                    self._db.execute("BEGIN")
                try:
                    self._validate_audit_chain()
                    row = self._db.execute(
                        "SELECT agent_id, skill_name, version, status, evidence_digest, actor_id, revision "
                        "FROM skill_qualifications WHERE agent_id=? AND skill_name=? AND version=?",
                        key,
                    ).fetchone()
                    record = None if row is None else self._record_from_row(row)
                    if owns_transaction:
                        self._db.execute("COMMIT")
                except BaseException:
                    if owns_transaction and self._db.in_transaction:
                        self._db.execute("ROLLBACK")
                    raise
                if record is None:
                    self._records.pop(key, None)
                    return None
                self._records[key] = record
                return record
            record = self._records.get(key)
            if (
                record is not None and self._identity_registry is not None
                and record.status in {"approved", "monitored"}
            ):
                self._validate_reviewer_attestations()
            return record

    def run_if_unchanged(self, snapshots, callback):
        """Run a bounded commit callback while approved qualification revisions stay pinned.

        The registry lock prevents local transitions from interleaving. With the
        SQLite backend, BEGIN IMMEDIATE also fences transitions from other
        registry instances/processes until the callback has returned.
        """
        if type(snapshots) not in (tuple, list) or not snapshots:
            raise ValueError("qualification_snapshots_required")
        if not callable(callback):
            raise TypeError("qualification_commit_callback_required")
        keys = set()
        for snapshot in snapshots:
            if (
                type(snapshot) is not SkillQualification
                or snapshot.status not in {"approved", "monitored"}
                or not all(self._valid_text(value) for value in (
                    snapshot.agent_id, snapshot.skill_name, snapshot.version,
                    snapshot.actor_id,
                ))
                or not self._valid_digest(snapshot.evidence_digest)
                or type(snapshot.revision) is not int or snapshot.revision < 1
            ):
                raise ValueError("invalid_qualification_commit_snapshot")
            key = (snapshot.agent_id, snapshot.skill_name, snapshot.version)
            if key in keys:
                raise ValueError("duplicate_qualification_commit_snapshot")
            keys.add(key)

        with self._lock:
            self._ensure_open()
            if self._db is not None:
                # Preserve an enclosing transaction: this method may pin
                # qualification state inside a larger canonical commit boundary.
                owns_transaction = not self._db.in_transaction
                if owns_transaction:
                    self._db.execute("BEGIN IMMEDIATE")
                try:
                    self._validate_audit_chain()
                    for snapshot in snapshots:
                        row = self._db.execute(
                            "SELECT agent_id, skill_name, version, status, evidence_digest, actor_id, revision "
                            "FROM skill_qualifications WHERE agent_id=? AND skill_name=? AND version=?",
                            (snapshot.agent_id, snapshot.skill_name, snapshot.version),
                        ).fetchone()
                        current = None if row is None else self._record_from_row(row)
                        if current != snapshot or current.status not in {"approved", "monitored"}:
                            raise PermissionError("skill_qualification_changed_before_commit")
                    result = callback()
                    if owns_transaction:
                        self._db.execute("COMMIT")
                    return result
                except BaseException:
                    if owns_transaction and self._db.in_transaction:
                        self._db.execute("ROLLBACK")
                    raise

            for snapshot in snapshots:
                current = self._records.get((snapshot.agent_id, snapshot.skill_name, snapshot.version))
                if current != snapshot or current.status not in {"approved", "monitored"}:
                    raise PermissionError("skill_qualification_changed_before_commit")
            return callback()

    def is_eligible(self, agent_id: str, skill_name: str, version: str = "1") -> bool:
        if not all(self._valid_text(value) for value in (agent_id, skill_name, version)):
            return False
        record = self.get(agent_id, skill_name, version)
        return (
            record is not None
            and record.status in {"approved", "monitored"}
            and self._reviewer_is_currently_trusted(record)
        )


    def close(self) -> None:
        """Close the optional durable qualification registry."""
        with self._lock:
            if self._db is not None and not self._closed:
                self._db.close()
            self._closed = True

    def __enter__(self) -> "SkillQualificationRegistry":
        self._ensure_open()
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()
