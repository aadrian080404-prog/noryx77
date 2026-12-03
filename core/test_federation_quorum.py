import pytest

from .federation_quorum import FederationQuorum, NodeVote


DIGEST = "a" * 64


def vote(node, approved=True, *, epoch=7, digest=DIGEST, signature=b"valid"):
    return NodeVote(node, epoch, digest, approved, signature)


def quorum():
    return FederationQuorum(
        ("node-a", "node-b", "node-c"),
        epoch=7,
        verify_signature=lambda item: item.signature == b"valid",
    )


def test_majority_approval_requires_distinct_member_signatures():
    result = quorum().evaluate(
        (vote("node-a"), vote("node-b")),
        proposal_digest=DIGEST,
        epoch=7,
    )
    assert result.status == "approved"
    assert result.approved is True
    assert result.quorum_size == 2
    assert result.agreeing_nodes == ("node-a", "node-b")


def test_majority_rejection_is_a_terminal_negative_decision():
    result = quorum().evaluate(
        (vote("node-a", False), vote("node-b", False)),
        proposal_digest=DIGEST,
        epoch=7,
    )
    assert result.status == "rejected"
    assert result.approved is False
    assert result.dissenting_nodes == ("node-a", "node-b")


def test_split_or_insufficient_votes_do_not_produce_a_decision():
    result = quorum().evaluate(
        (vote("node-a"), vote("node-b", False)),
        proposal_digest=DIGEST,
        epoch=7,
    )
    assert result.status == "no_quorum"
    assert result.approved is None


def test_stale_epoch_and_proposal_votes_are_rejected():
    with pytest.raises(PermissionError, match="membership_epoch_mismatch"):
        quorum().evaluate((vote("node-a"),), proposal_digest=DIGEST, epoch=8)
    with pytest.raises(PermissionError, match="vote_proposal_mismatch"):
        quorum().evaluate((vote("node-a", digest="b" * 64),), proposal_digest=DIGEST, epoch=7)


def test_duplicate_or_nonmember_votes_are_rejected():
    with pytest.raises(PermissionError, match="duplicate_node_vote"):
        quorum().evaluate((vote("node-a"), vote("node-a")), proposal_digest=DIGEST, epoch=7)
    with pytest.raises(PermissionError, match="vote_from_nonmember"):
        quorum().evaluate((vote("node-x"),), proposal_digest=DIGEST, epoch=7)


def test_invalid_signature_fails_closed():
    with pytest.raises(PermissionError, match="invalid_node_vote_signature"):
        quorum().evaluate((vote("node-a", signature=b"forged"),), proposal_digest=DIGEST, epoch=7)


def test_federation_requires_three_unique_members():
    with pytest.raises(ValueError, match="three_or_more"):
        FederationQuorum(("node-a", "node-b"), epoch=1, verify_signature=lambda _: True)
    with pytest.raises(ValueError, match="duplicate_federation_member"):
        FederationQuorum(("node-a", "node-b", "node-a"), epoch=1, verify_signature=lambda _: True)


def test_vote_batch_cannot_exceed_fixed_membership_size():
    with pytest.raises(ValueError, match="vote_count_exceeds_membership"):
        quorum().evaluate(
            (vote("node-a"), vote("node-b"), vote("node-c"), vote("node-a")),
            proposal_digest=DIGEST,
            epoch=7,
        )
