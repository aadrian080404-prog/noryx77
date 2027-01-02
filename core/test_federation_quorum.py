import pytest

from .federation_quorum import FederationQuorum, NodeVote


DIGEST = "a" * 64


def vote(node, approved=True, *, epoch=7, digest=DIGEST, signature=b"valid"):
    return NodeVote(node, epoch, digest, approved, signature, quorum().membership_digest)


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


def test_membership_digest_is_order_independent_and_epoch_content_sensitive():
    import hashlib
    import json

    first = FederationQuorum(
        ("node-a", "node-b", "node-c"), epoch=7, verify_signature=lambda _: True,
    )
    reordered = FederationQuorum(
        ("node-c", "node-a", "node-b"), epoch=7, verify_signature=lambda _: True,
    )
    changed = FederationQuorum(
        ("node-a", "node-b", "node-d"), epoch=7, verify_signature=lambda _: True,
    )
    expected_payload = json.dumps(
        ["node-a", "node-b", "node-c"], ensure_ascii=False, separators=(",", ":"),
    ).encode("utf-8")
    expected = hashlib.sha256(
        b"noryx7/federation-membership/v2\x00" + expected_payload
    ).hexdigest()
    assert first.membership_digest == expected
    assert first.membership_digest == reordered.membership_digest
    assert first.membership_digest != changed.membership_digest


def test_membership_digest_uses_unambiguous_canonical_encoding():
    first = FederationQuorum(
        ("a\\nb", "c", "d"), epoch=7, verify_signature=lambda _: True,
    )
    second = FederationQuorum(
        ("a", "b\\nc", "d"), epoch=7, verify_signature=lambda _: True,
    )
    assert first.membership_digest != second.membership_digest


def test_vote_batch_cannot_exceed_fixed_membership_size():
    with pytest.raises(ValueError, match="vote_count_exceeds_membership"):
        quorum().evaluate(
            (vote("node-a"), vote("node-b"), vote("node-c"), vote("node-a")),
            proposal_digest=DIGEST,
            epoch=7,
        )



def test_federation_vote_rejects_hostile_string_subclasses():
    class HostileString(str):
        def strip(self):
            raise AssertionError("hostile strip must not execute")

    digest = "a" * 64
    with pytest.raises(ValueError, match="invalid_node_id"):
        NodeVote(HostileString("node-a"), 1, digest, True, b"sig")
    with pytest.raises(ValueError, match="invalid_proposal_digest"):
        NodeVote("node-a", 1, HostileString(digest), True, b"sig")


def test_federation_vote_requires_exact_bytes_signature():
    class SignatureBytes(bytes):
        pass

    with pytest.raises(ValueError, match="invalid_vote_signature"):
        NodeVote("node-a", 1, "a" * 64, True, SignatureBytes(b"sig"))


def test_federation_rejects_derived_vote_and_sequence_types():
    class ExtendedVote(NodeVote):
        pass

    class ExtendedList(list):
        pass

    class ExtendedTuple(tuple):
        pass

    with pytest.raises(TypeError, match="node_vote_required"):
        quorum().evaluate(
            (ExtendedVote("node-a", 7, DIGEST, True, b"valid"),),
            proposal_digest=DIGEST,
            epoch=7,
        )
    with pytest.raises(TypeError, match="vote_sequence_required"):
        quorum().evaluate(
            ExtendedList((vote("node-a"),)),
            proposal_digest=DIGEST,
            epoch=7,
        )
    with pytest.raises(ValueError, match="three_or_more"):
        FederationQuorum(
            ExtendedTuple(("node-a", "node-b", "node-c")),
            epoch=7,
            verify_signature=lambda item: True,
        )


@pytest.mark.parametrize("epoch", [True, 7.0, -1])
def test_federation_requires_exact_nonnegative_integer_epochs(epoch):
    with pytest.raises(ValueError, match="invalid_membership_epoch"):
        NodeVote("node-a", epoch, DIGEST, True, b"sig")
    with pytest.raises(ValueError, match="invalid_membership_epoch"):
        FederationQuorum(
            ("node-a", "node-b", "node-c"),
            epoch=epoch,
            verify_signature=lambda item: True,
        )


@pytest.mark.parametrize("node_id", ["bad" + chr(0xD800), "x" * 257])
def test_federation_rejects_invalid_or_oversized_utf8_node_identity(node_id):
    with pytest.raises(ValueError, match="invalid_node_id"):
        NodeVote(node_id, 7, DIGEST, True, b"sig")
    with pytest.raises(ValueError, match="invalid_member_id"):
        FederationQuorum(
            (node_id, "node-b", "node-c"),
            epoch=7,
            verify_signature=lambda item: True,
        )


def test_vote_is_bound_to_exact_membership_not_only_epoch_and_proposal():
    original = quorum()
    changed = FederationQuorum(
        ("node-a", "node-b", "node-d"),
        epoch=7,
        verify_signature=lambda item: item.signature == b"valid",
    )
    signed_for_original = vote("node-a")
    with pytest.raises(PermissionError, match="vote_membership_mismatch"):
        changed.evaluate(
            (signed_for_original,),
            proposal_digest=DIGEST,
            epoch=7,
        )


def test_membership_binding_can_only_be_disabled_explicitly_for_legacy_votes():
    legacy = FederationQuorum(
        ("node-a", "node-b", "node-c"),
        epoch=7,
        verify_signature=lambda item: item.signature == b"valid",
        require_membership_binding=False,
    )
    unbound = NodeVote("node-a", 7, DIGEST, True, b"valid")
    result = legacy.evaluate((unbound,), proposal_digest=DIGEST, epoch=7)
    assert result.status == "no_quorum"
    assert result.membership_digest == legacy.membership_digest


@pytest.mark.parametrize("membership_digest", [None, 0, False, 1.0])
def test_vote_rejects_non_string_membership_digest(membership_digest):
    with pytest.raises(ValueError, match="invalid_vote_membership_digest"):
        NodeVote("node-a", 7, DIGEST, True, b"valid", membership_digest)


def test_federation_signature_verifier_requires_exact_true_and_fails_closed():
    truthy = FederationQuorum(
        ("node-a", "node-b", "node-c"), epoch=7,
        verify_signature=lambda _item: 1,
    )
    with pytest.raises(PermissionError, match="invalid_node_vote_signature"):
        truthy.evaluate((vote("node-a"),), proposal_digest=DIGEST, epoch=7)

    def unavailable(_item):
        raise RuntimeError("signature_service_unavailable")

    broken = FederationQuorum(
        ("node-a", "node-b", "node-c"), epoch=7,
        verify_signature=unavailable,
    )
    with pytest.raises(PermissionError, match="invalid_node_vote_signature"):
        broken.evaluate((vote("node-a"),), proposal_digest=DIGEST, epoch=7)
