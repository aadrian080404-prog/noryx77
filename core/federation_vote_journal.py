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

        # Validate membership, epoch, proposal binding, duplicate input nodes and
        # signatures before writing any durable evidence.
        quorum.evaluate(votes, proposal_digest=proposal_digest, epoch=epoch)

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
                    self._db.execute(
                        "INSERT INTO federation_epoch_memberships (epoch, membership_digest) VALUES (?, ?)",
                        (epoch, quorum.membership_digest),
                    )
                elif (
                    type(membership) is not tuple or len(membership) != 1
                    or type(membership[0]) is not str
                    or len(membership[0]) != 64
                    or any(ch not in "0123456789abcdef" for ch in membership[0])
                ):
                    raise RuntimeError("persisted_federation_membership_malformed")
                elif membership[0] != quorum.membership_digest:
                    raise PermissionError("federation_membership_changed_within_epoch")
                for vote in votes:
                    row = self._db.execute(
                        "SELECT approved, signature FROM federation_votes "
                        "WHERE epoch=? AND proposal_digest=? AND node_id=?",
                        (epoch, proposal_digest, vote.node_id),
                    ).fetchone()
                    if row is not None:
                        if (
                            type(row) is not tuple or len(row) != 2
                            or type(row[0]) is not int or row[0] not in (0, 1)
                            or type(row[1]) is not bytes or not row[1]
                        ):
                            raise RuntimeError("persisted_federation_vote_malformed")
                        if (row[0] == 1) != vote.approved or row[1] != vote.signature:
                            raise PermissionError("conflicting_persisted_node_vote")
                        continue
                    self._db.execute(
                        "INSERT INTO federation_votes "
                        "(epoch, proposal_digest, node_id, approved, signature) VALUES (?, ?, ?, ?, ?)",
                        (epoch, proposal_digest, vote.node_id, int(vote.approved), vote.signature),
                    )
                # Validate the complete durable set before committing the new
                # evidence. If an existing row is corrupt or its signature is
                # no longer trusted, this submission must leave no partial write.
                persisted = self._load(epoch, proposal_digest)
                result = quorum.evaluate(
                    persisted, proposal_digest=proposal_digest, epoch=epoch
                )
                self._db.execute("COMMIT")
            except BaseException:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise

        # The result is derived from the exact durable snapshot validated
        # inside the same write transaction.
        return result

    def votes(self, *, epoch: int, proposal_digest: str) -> tuple[NodeVote, ...]:
        """Return structurally validated persisted votes, without asserting quorum."""
        with self._lock:
            self._ensure_open()
            return self._load(epoch, proposal_digest)

    def evaluate_persisted(self, quorum: FederationQuorum, *, epoch: int, proposal_digest: str) -> QuorumResult:
        """Revalidate durable membership and every stored signature before returning a quorum result."""
        if type(quorum) is not FederationQuorum:
            raise TypeError("federation_quorum_required")
        if type(epoch) is not int or epoch != quorum.epoch:
            raise PermissionError("membership_epoch_mismatch")
        with self._lock:
            self._ensure_open()
            # Membership binding and the durable vote set form one decision.
            # Pin both reads to one SQLite snapshot across concurrent writers.
            owns_transaction = not self._db.in_transaction
            if owns_transaction:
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
                result = quorum.evaluate(persisted, proposal_digest=proposal_digest, epoch=epoch)
                if owns_transaction:
                    self._db.execute("COMMIT")
                return result
            except BaseException:
                if owns_transaction and self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise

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
