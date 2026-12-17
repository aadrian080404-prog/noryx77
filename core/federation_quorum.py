"""Local validation primitive for majority-intersection federation votes.

This module verifies caller-supplied node signatures and computes a quorum
against one fixed membership epoch. It is not a transport, membership service,
distributed consensus protocol, or durable replication layer.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import re
from typing import Callable, Sequence

_DIGEST = re.compile(r"^[0-9a-f]{64}$")
MAX_MEMBERS = 1024
MAX_SIGNATURE_BYTES = 4096


def _identity(value: str, field: str) -> str:
    if type(value) is not str or not value.strip():
        raise ValueError(f"invalid_{field}")
    try:
        encoded_length = len(value.encode("utf-8"))
    except UnicodeEncodeError:
        raise ValueError(f"invalid_{field}") from None
    if encoded_length > 256:
        raise ValueError(f"invalid_{field}")
    return value


@dataclass(frozen=True)
class NodeVote:
    node_id: str
    epoch: int
    proposal_digest: str
    approved: bool
    signature: bytes
    membership_digest: str = ""

    def __post_init__(self) -> None:
        _identity(self.node_id, "node_id")
        if type(self.epoch) is not int or self.epoch < 0:
            raise ValueError("invalid_membership_epoch")
        if type(self.proposal_digest) is not str or not _DIGEST.fullmatch(self.proposal_digest):
            raise ValueError("invalid_proposal_digest")
        if type(self.approved) is not bool:
            raise ValueError("invalid_vote_decision")
        if type(self.signature) is not bytes or not 1 <= len(self.signature) <= MAX_SIGNATURE_BYTES:
            raise ValueError("invalid_vote_signature")
        if (
            type(self.membership_digest) is not str
            or (self.membership_digest and not _DIGEST.fullmatch(self.membership_digest))
        ):
            raise ValueError("invalid_vote_membership_digest")


@dataclass(frozen=True)
class QuorumResult:
    proposal_digest: str
    membership_digest: str
    epoch: int
    status: str
    approved: bool | None
    quorum_size: int
    agreeing_nodes: tuple[str, ...]
    dissenting_nodes: tuple[str, ...]


class FederationQuorum:
    """Fail-closed majority vote evaluator for one immutable membership epoch."""

    def __init__(
        self,
        members: Sequence[str],
        *,
        epoch: int,
        verify_signature: Callable[[NodeVote], bool],
        require_membership_binding: bool = True,
    ) -> None:
        if type(members) not in (tuple, list) or not 3 <= len(members) <= MAX_MEMBERS:
            raise ValueError("federation_requires_three_or_more_members")
        normalized = tuple(_identity(member, "member_id") for member in members)
        if len(set(normalized)) != len(normalized):
            raise ValueError("duplicate_federation_member")
        if type(epoch) is not int or epoch < 0:
            raise ValueError("invalid_membership_epoch")
        if not callable(verify_signature):
            raise TypeError("vote_signature_verifier_required")
        if type(require_membership_binding) is not bool:
            raise ValueError("invalid_membership_binding_policy")
        self._members = frozenset(normalized)
        self.epoch = epoch
        self.quorum_size = len(normalized) // 2 + 1
        self._verify_signature = verify_signature
        self.require_membership_binding = require_membership_binding

    @property
    def members(self) -> tuple[str, ...]:
        return tuple(sorted(self._members))

    @property
    def membership_digest(self) -> str:
        """Stable commitment to the exact sorted membership for this epoch."""
        payload = json.dumps(
            list(self.members), ensure_ascii=False, separators=(",", ":"),
        ).encode("utf-8")
        return hashlib.sha256(b"noryx7/federation-membership/v2\x00" + payload).hexdigest()

    def evaluate(
        self,
        votes: Sequence[NodeVote],
        *,
        proposal_digest: str,
        epoch: int,
    ) -> QuorumResult:
        if type(proposal_digest) is not str or not _DIGEST.fullmatch(proposal_digest):
            raise ValueError("invalid_proposal_digest")
        if type(epoch) is not int or epoch != self.epoch:
            raise PermissionError("membership_epoch_mismatch")
        if type(votes) not in (tuple, list):
            raise TypeError("vote_sequence_required")
        if len(votes) > len(self._members):
            raise ValueError("vote_count_exceeds_membership")

        seen: set[str] = set()
        approvals: list[str] = []
        rejections: list[str] = []
        for vote in votes:
            if type(vote) is not NodeVote:
                raise TypeError("node_vote_required")
            if vote.node_id not in self._members:
                raise PermissionError("vote_from_nonmember")
            if vote.node_id in seen:
                raise PermissionError("duplicate_node_vote")
            seen.add(vote.node_id)
            if vote.epoch != self.epoch:
                raise PermissionError("vote_epoch_mismatch")
            if vote.proposal_digest != proposal_digest:
                raise PermissionError("vote_proposal_mismatch")
            if self.require_membership_binding and vote.membership_digest != self.membership_digest:
                raise PermissionError("vote_membership_mismatch")
            try:
                valid = self._verify_signature(vote)
            except Exception:
                valid = False
            if valid is not True:
                raise PermissionError("invalid_node_vote_signature")
            (approvals if vote.approved else rejections).append(vote.node_id)

        approvals = sorted(approvals)
        rejections = sorted(rejections)
        if len(approvals) >= self.quorum_size:
            status, approved = "approved", True
        elif len(rejections) >= self.quorum_size:
            status, approved = "rejected", False
        else:
            status, approved = "no_quorum", None
        return QuorumResult(
            proposal_digest=proposal_digest,
            membership_digest=self.membership_digest,
            epoch=self.epoch,
            status=status,
            approved=approved,
            quorum_size=self.quorum_size,
            agreeing_nodes=tuple(approvals),
            dissenting_nodes=tuple(rejections),
        )
