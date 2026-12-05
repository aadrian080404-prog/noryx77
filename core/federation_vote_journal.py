"""Durable vote evidence journal for fixed-epoch federation quorum evaluation.

This persists individually signed votes and allows a quorum to be recomputed
after process restart. It is not a consensus transport or membership service.
"""
from __future__ import annotations

import sqlite3
from threading import RLock
from typing import Sequence

from .federation_quorum import FederationQuorum, NodeVote, QuorumResult


class FederationVoteJournal:
    def __init__(self, path: str) -> None:
        if not isinstance(path, str) or not path.strip() or path == ":memory:":
            raise ValueError("durable_federation_vote_path_required")
        self._lock = RLock()
        self._closed = False
        self._db = sqlite3.connect(path, timeout=30, isolation_level=None, check_same_thread=False)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA synchronous=FULL")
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
        rows = self._db.execute(
            "SELECT node_id, epoch, proposal_digest, approved, signature "
            "FROM federation_votes WHERE epoch=? AND proposal_digest=? ORDER BY node_id",
            (epoch, proposal_digest),
        ).fetchall()
        return tuple(
            NodeVote(node_id, stored_epoch, digest, bool(approved), bytes(signature))
            for node_id, stored_epoch, digest, approved, signature in rows
        )

    def submit(
        self,
        quorum: FederationQuorum,
        votes: Sequence[NodeVote],
        *,
        proposal_digest: str,
        epoch: int,
    ) -> QuorumResult:
        if not isinstance(quorum, FederationQuorum):
            raise TypeError("federation_quorum_required")
        if not isinstance(votes, (tuple, list)):
            raise TypeError("vote_sequence_required")

        # Validate membership, epoch, proposal binding, duplicate input nodes and
        # signatures before writing any durable evidence.
        quorum.evaluate(votes, proposal_digest=proposal_digest, epoch=epoch)

        with self._lock:
            self._ensure_open()
            self._db.execute("BEGIN IMMEDIATE")
            try:
                for vote in votes:
                    row = self._db.execute(
                        "SELECT approved, signature FROM federation_votes "
                        "WHERE epoch=? AND proposal_digest=? AND node_id=?",
                        (epoch, proposal_digest, vote.node_id),
                    ).fetchone()
                    if row is not None:
                        if bool(row[0]) != vote.approved or bytes(row[1]) != vote.signature:
                            raise PermissionError("conflicting_persisted_node_vote")
                        continue
                    self._db.execute(
                        "INSERT INTO federation_votes "
                        "(epoch, proposal_digest, node_id, approved, signature) VALUES (?, ?, ?, ?, ?)",
                        (epoch, proposal_digest, vote.node_id, int(vote.approved), vote.signature),
                    )
                self._db.execute("COMMIT")
            except Exception:
                self._db.execute("ROLLBACK")
                raise
            persisted = self._load(epoch, proposal_digest)

        # Revalidate the complete durable set on every evaluation. A bad or
        # revoked signature verifier therefore fails closed after restart too.
        return quorum.evaluate(persisted, proposal_digest=proposal_digest, epoch=epoch)

    def votes(self, *, epoch: int, proposal_digest: str) -> tuple[NodeVote, ...]:
        with self._lock:
            self._ensure_open()
            return self._load(epoch, proposal_digest)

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
