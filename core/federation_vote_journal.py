"""Durable vote evidence journal for fixed-epoch federation quorum evaluation.

This persists individually signed votes and allows a quorum to be recomputed
after process restart. It is not a consensus transport or membership service.
"""
from __future__ import annotations

import sqlite3
from threading import RLock
from typing import Sequence

from .federation_quorum import FederationQuorum, NodeVote, QuorumResult

from .sqlite_utils import enable_wal


class FederationVoteJournal:
    def __init__(self, path: str) -> None:
        if type(path) is not str or not path.strip() or path == ":memory:":
            raise ValueError("durable_federation_vote_path_required")
        try:
            if len(path.encode("utf-8")) > 4096:
                raise ValueError("durable_federation_vote_path_invalid")
        except UnicodeEncodeError:
            raise ValueError("durable_federation_vote_path_invalid_unicode") from None
        self._lock = RLock()
        self._closed = False
        self._db = sqlite3.connect(path, timeout=30, isolation_level=None, check_same_thread=False)
        enable_wal(self._db)
        self._db.execute("PRAGMA synchronous=FULL")
        self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS federation_epoch_memberships (
                epoch INTEGER PRIMARY KEY,
                membership_digest TEXT NOT NULL
            )
            """
        )
        self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS federation_votes (
                epoch INTEGER NOT NULL,
                proposal_digest TEXT NOT NULL,
                node_id TEXT NOT NULL,
                approved INTEGER NOT NULL,
                signature BLOB NOT NULL,
                PRIMARY KEY(epoch, proposal_digest, node_id)
            )
            """
        )

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("federation_vote_journal_closed")

    def _load(self, epoch: int, proposal_digest: str) -> tuple[NodeVote, ...]:
        membership = self._db.execute(
            "SELECT membership_digest FROM federation_epoch_memberships WHERE epoch=?",
            (epoch,),
        ).fetchone()
        membership_digest = ""
        if membership is not None:
            if (
                type(membership) is not tuple or len(membership) != 1
                or type(membership[0]) is not str or len(membership[0]) != 64
                or any(ch not in "0123456789abcdef" for ch in membership[0])
            ):
                raise RuntimeError("persisted_federation_membership_malformed")
            membership_digest = membership[0]
        rows = self._db.execute(
            "SELECT node_id, epoch, proposal_digest, approved, signature "
            "FROM federation_votes WHERE epoch=? AND proposal_digest=? ORDER BY node_id",
            (epoch, proposal_digest),
        ).fetchall()
        votes: list[NodeVote] = []
        for node_id, stored_epoch, digest, approved, signature in rows:
            # SQLite values are untrusted persisted evidence. Do not coerce
            # truthy integers, text signatures, or buffer-like values into a
            # valid-looking vote during recovery.
            if (
                type(node_id) is not str
                or type(stored_epoch) is not int
                or type(digest) is not str
                or type(approved) is not int
                or approved not in (0, 1)
                or type(signature) is not bytes
                or not signature
            ):
                raise RuntimeError("persisted_federation_vote_malformed")
            try:
                votes.append(NodeVote(node_id, stored_epoch, digest, approved == 1, signature, membership_digest))
            except (TypeError, ValueError):
                raise RuntimeError("persisted_federation_vote_malformed") from None
        return tuple(votes)

    def submit(
        self,
        quorum: FederationQuorum,
        votes: Sequence[NodeVote],
        *,
        proposal_digest: str,
        epoch: int,
    ) -> QuorumResult:
        if type(quorum) is not FederationQuorum:
            raise TypeError("federation_quorum_required")
        if type(votes) not in (tuple, list):
            raise TypeError("vote_sequence_required")

        # Freeze the caller's mutable list before invoking its signature
        # verifier. A verifier is external composition code and must not be
        # able to append/replace votes that later enter the durable snapshot.
        incoming_votes = tuple(votes)
        # Reject an outer transaction before invoking caller-supplied signature
        # verification. Otherwise submit() could execute external code while a
        # caller-owned SQLite transaction retains locks on this connection.
        with self._lock:
            self._ensure_open()
            if self._db.in_transaction:
                raise RuntimeError("federation_submission_inside_caller_transaction")
        # Verify caller-supplied signatures before acquiring the journal lock.
        quorum.evaluate(incoming_votes, proposal_digest=proposal_digest, epoch=epoch)

        # Signature verification is caller-supplied code. Read a stable durable
        # snapshot, release every journal/SQLite lock, verify the merged set,
        # then compare-and-commit only if the snapshot is still unchanged.
        # Retry a small bounded number of times when another journal instance
        # concurrently appends evidence.
        for _attempt in range(3):
            with self._lock:
                self._ensure_open()
                self._db.execute("BEGIN IMMEDIATE")
                try:
                    membership = self._db.execute(
                        "SELECT membership_digest FROM federation_epoch_memberships WHERE epoch=?",
                        (epoch,),
                    ).fetchone()
                    if membership is None:
                        legacy = self._db.execute(
                            "SELECT 1 FROM federation_votes WHERE epoch=? LIMIT 1", (epoch,),
                        ).fetchone()
                        if legacy is not None:
                            raise RuntimeError("persisted_federation_membership_unbound")
                        membership_digest = None
                    elif (
                        type(membership) is not tuple or len(membership) != 1
                        or type(membership[0]) is not str
                        or len(membership[0]) != 64
                        or any(ch not in "0123456789abcdef" for ch in membership[0])
                    ):
                        raise RuntimeError("persisted_federation_membership_malformed")
                    else:
                        membership_digest = membership[0]
                        if membership_digest != quorum.membership_digest:
                            raise PermissionError("federation_membership_changed_within_epoch")
                    persisted_before = self._load(epoch, proposal_digest)
                    self._db.execute("COMMIT")
                except BaseException:
                    if self._db.in_transaction:
                        self._db.execute("ROLLBACK")
                    raise

            merged = {vote.node_id: vote for vote in persisted_before}
            for vote in incoming_votes:
                previous = merged.get(vote.node_id)
                if previous is not None:
                    if previous.approved != vote.approved or previous.signature != vote.signature:
                        raise PermissionError("conflicting_persisted_node_vote")
                    continue
                merged[vote.node_id] = vote
            candidate = tuple(merged[key] for key in sorted(merged))
            result = quorum.evaluate(
                candidate, proposal_digest=proposal_digest, epoch=epoch,
            )

            with self._lock:
                self._ensure_open()
                self._db.execute("BEGIN IMMEDIATE")
                try:
                    current_membership = self._db.execute(
                        "SELECT membership_digest FROM federation_epoch_memberships WHERE epoch=?",
                        (epoch,),
                    ).fetchone()
                    if current_membership is None:
                        current_membership_digest = None
                        legacy = self._db.execute(
                            "SELECT 1 FROM federation_votes WHERE epoch=? LIMIT 1", (epoch,),
                        ).fetchone()
                        if legacy is not None:
                            raise RuntimeError("persisted_federation_membership_unbound")
                    elif (
                        type(current_membership) is not tuple or len(current_membership) != 1
                        or type(current_membership[0]) is not str
                        or len(current_membership[0]) != 64
                        or any(ch not in "0123456789abcdef" for ch in current_membership[0])
                    ):
                        raise RuntimeError("persisted_federation_membership_malformed")
                    else:
                        current_membership_digest = current_membership[0]
                    persisted_now = self._load(epoch, proposal_digest)
                    if (
                        current_membership_digest != membership_digest
                        or persisted_now != persisted_before
                    ):
                        self._db.execute("ROLLBACK")
                        continue

                    if membership_digest is None:
                        self._db.execute(
                            "INSERT INTO federation_epoch_memberships (epoch, membership_digest) VALUES (?, ?)",
                            (epoch, quorum.membership_digest),
                        )
                    existing_ids = {vote.node_id for vote in persisted_before}
                    for vote in incoming_votes:
                        if vote.node_id in existing_ids:
                            continue
                        self._db.execute(
                            "INSERT INTO federation_votes "
                            "(epoch, proposal_digest, node_id, approved, signature) VALUES (?, ?, ?, ?, ?)",
                            (epoch, proposal_digest, vote.node_id, int(vote.approved), vote.signature),
                        )
                    self._db.execute("COMMIT")
                    return result
                except BaseException:
                    if self._db.in_transaction:
                        self._db.execute("ROLLBACK")
                    raise

        raise RuntimeError("federation_vote_snapshot_changed_retry")

    def votes(self, *, epoch: int, proposal_digest: str) -> tuple[NodeVote, ...]:
        """Return structurally validated persisted votes, without asserting quorum."""
        with self._lock:
            self._ensure_open()
            return self._load(epoch, proposal_digest)

    def evaluate_persisted(self, quorum: FederationQuorum, *, epoch: int, proposal_digest: str) -> QuorumResult:
        """Verify one pinned durable snapshot without holding journal locks."""
        if type(quorum) is not FederationQuorum:
            raise TypeError("federation_quorum_required")
        if type(epoch) is not int or epoch != quorum.epoch:
            raise PermissionError("membership_epoch_mismatch")

        with self._lock:
            self._ensure_open()
            # Never run the caller-supplied signature verifier while this
            # connection is inside a caller-owned transaction. Such a transaction
            # could retain SQLite locks across external verification and create
            # cross-connection lock inversion. Require a clean boundary instead.
            if self._db.in_transaction:
                raise RuntimeError("federation_evaluation_inside_caller_transaction")
            self._db.execute("BEGIN")
            try:
                membership = self._db.execute(
                    "SELECT membership_digest FROM federation_epoch_memberships WHERE epoch=?", (epoch,),
                ).fetchone()
                if membership is None:
                    legacy = self._db.execute(
                        "SELECT 1 FROM federation_votes WHERE epoch=? LIMIT 1", (epoch,),
                    ).fetchone()
                    if legacy is not None:
                        raise RuntimeError("persisted_federation_membership_unbound")
                    raise RuntimeError("persisted_federation_membership_missing")
                if (
                    type(membership) is not tuple or len(membership) != 1
                    or type(membership[0]) is not str or len(membership[0]) != 64
                    or any(ch not in "0123456789abcdef" for ch in membership[0])
                ):
                    raise RuntimeError("persisted_federation_membership_malformed")
                if membership[0] != quorum.membership_digest:
                    raise PermissionError("federation_membership_changed_within_epoch")
                persisted = self._load(epoch, proposal_digest)
                self._db.execute("COMMIT")
            except BaseException:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise

        # Never invoke a supplied signature verifier while holding the journal
        # lock or any SQLite transaction on this journal connection. The result is a
        # point-in-time evaluation of the immutable snapshot read above.
        return quorum.evaluate(persisted, proposal_digest=proposal_digest, epoch=epoch)

    def close(self) -> None:
        with self._lock:
            if not self._closed:
                self._db.close()
                self._closed = True

    def __enter__(self) -> "FederationVoteJournal":
        self._ensure_open()
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()
