import pytest

from core.federation_quorum import FederationQuorum, NodeVote
from core.federation_vote_journal import FederationVoteJournal


DIGEST = "d" * 64


def make_vote(node_id, approved=True, signature=b"valid"):
    return NodeVote(node_id, 12, DIGEST, approved, signature, make_quorum().membership_digest)


def make_quorum():
    return FederationQuorum(
        ("node-a", "node-b", "node-c"),
        epoch=12,
        verify_signature=lambda vote: vote.signature == b"valid",
    )


def test_durable_votes_accumulate_to_quorum_across_submissions(tmp_path):
    journal = FederationVoteJournal(str(tmp_path / "votes.sqlite"))
    quorum = make_quorum()

    first = journal.submit(quorum, (make_vote("node-a"),), proposal_digest=DIGEST, epoch=12)
    assert first.status == "no_quorum"
    second = journal.submit(quorum, (make_vote("node-b"),), proposal_digest=DIGEST, epoch=12)
    assert second.status == "approved"
    assert second.agreeing_nodes == ("node-a", "node-b")
    journal.close()


def test_vote_journal_recovers_votes_after_restart(tmp_path):
    path = str(tmp_path / "votes.sqlite")
    first = FederationVoteJournal(path)
    first.submit(make_quorum(), (make_vote("node-a"),), proposal_digest=DIGEST, epoch=12)
    first.close()

    reopened = FederationVoteJournal(path)
    result = reopened.submit(make_quorum(), (make_vote("node-b"),), proposal_digest=DIGEST, epoch=12)
    assert result.status == "approved"
    assert tuple(v.node_id for v in reopened.votes(epoch=12, proposal_digest=DIGEST)) == ("node-a", "node-b")
    reopened.close()


def test_vote_journal_rejects_conflicting_second_vote_from_same_node(tmp_path):
    journal = FederationVoteJournal(str(tmp_path / "votes.sqlite"))
    quorum = make_quorum()
    journal.submit(quorum, (make_vote("node-a"),), proposal_digest=DIGEST, epoch=12)

    with pytest.raises(PermissionError, match="conflicting_persisted_node_vote"):
        journal.submit(
            quorum, (make_vote("node-a", approved=False),),
            proposal_digest=DIGEST, epoch=12,
        )
    assert len(journal.votes(epoch=12, proposal_digest=DIGEST)) == 1
    journal.close()


def test_invalid_signature_is_not_persisted(tmp_path):
    journal = FederationVoteJournal(str(tmp_path / "votes.sqlite"))
    with pytest.raises(PermissionError, match="invalid_node_vote_signature"):
        journal.submit(
            make_quorum(), (make_vote("node-a", signature=b"forged"),),
            proposal_digest=DIGEST, epoch=12,
        )
    assert journal.votes(epoch=12, proposal_digest=DIGEST) == ()
    journal.close()


def test_conflicting_votes_from_two_journal_instances_have_single_winner(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    path = str(tmp_path / "concurrent-votes.sqlite")
    first = FederationVoteJournal(path)
    second = FederationVoteJournal(path)
    quorum = make_quorum()

    def submit(journal, vote):
        try:
            return journal.submit(quorum, (vote,), proposal_digest=DIGEST, epoch=12)
        except PermissionError as exc:
            return exc

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(
            lambda pair: submit(*pair),
            ((first, make_vote("node-a", approved=True)),
             (second, make_vote("node-a", approved=False))),
        ))

    successes = [result for result in results if not isinstance(result, Exception)]
    failures = [result for result in results if isinstance(result, Exception)]
    assert len(successes) == 1
    assert len(failures) == 1
    assert "conflicting_persisted_node_vote" in str(failures[0])
    persisted = first.votes(epoch=12, proposal_digest=DIGEST)
    assert len(persisted) == 1
    assert persisted[0].approved is not isinstance(results[0], Exception)
    first.close()
    second.close()


def test_journal_pins_membership_to_epoch_and_rejects_reconfiguration(tmp_path):
    journal = FederationVoteJournal(str(tmp_path / "membership-pinned.sqlite"))
    first = make_quorum()
    journal.submit(first, (make_vote("node-a"),), proposal_digest=DIGEST, epoch=12)
    changed = FederationQuorum(
        ("node-a", "node-b", "node-d"), epoch=12,
        verify_signature=lambda vote: vote.signature == b"valid",
    )
    with pytest.raises(PermissionError, match="federation_membership_changed_within_epoch"):
        journal.submit(
            changed, (NodeVote("node-b", 12, DIGEST, True, b"valid", changed.membership_digest),),
            proposal_digest=DIGEST, epoch=12,
        )
    assert tuple(v.node_id for v in journal.votes(epoch=12, proposal_digest=DIGEST)) == ("node-a",)
    journal.close()


def test_journal_fails_closed_on_legacy_votes_without_epoch_membership_binding(tmp_path):
    journal = FederationVoteJournal(str(tmp_path / "legacy-membership.sqlite"))
    journal._db.execute(
        "INSERT INTO federation_votes (epoch, proposal_digest, node_id, approved, signature) "
        "VALUES (?, ?, ?, ?, ?)", (12, DIGEST, "node-a", 1, b"valid"),
    )
    with pytest.raises(RuntimeError, match="persisted_federation_membership_unbound"):
        journal.submit(
            make_quorum(), (make_vote("node-b"),), proposal_digest=DIGEST, epoch=12,
        )
    assert tuple(v.node_id for v in journal.votes(epoch=12, proposal_digest=DIGEST)) == ("node-a",)
    journal.close()


def test_vote_journal_requires_file_backed_storage():
    with pytest.raises(ValueError, match="durable_federation_vote_path_required"):
        FederationVoteJournal(":memory:")

@pytest.mark.parametrize(
    ("column", "value"),
    [("approved", 2), ("signature", "not-a-binary-signature")],
)
def test_vote_journal_rejects_malformed_persisted_evidence(tmp_path, column, value):
    journal = FederationVoteJournal(str(tmp_path / "tampered-votes.sqlite"))
    journal.submit(
        make_quorum(), (make_vote("node-a"),),
        proposal_digest=DIGEST, epoch=12,
    )
    journal._db.execute(
        f"UPDATE federation_votes SET {column}=? WHERE node_id=?",
        (value, "node-a"),
    )

    with pytest.raises(RuntimeError, match="persisted_federation_vote_malformed"):
        journal.votes(epoch=12, proposal_digest=DIGEST)
    journal.close()



def test_vote_journal_rejects_malformed_duplicate_before_comparison(tmp_path):
    journal = FederationVoteJournal(str(tmp_path / "duplicate-tamper.sqlite"))
    quorum = make_quorum()
    vote = make_vote("node-a")
    journal.submit(quorum, (vote,), proposal_digest=DIGEST, epoch=12)
    journal._db.execute(
        "UPDATE federation_votes SET approved=2 WHERE node_id=?", ("node-a",),
    )
    with pytest.raises(RuntimeError, match="persisted_federation_vote_malformed"):
        journal.submit(quorum, (vote,), proposal_digest=DIGEST, epoch=12)
    journal.close()


def test_corrupt_existing_vote_rolls_back_new_submission(tmp_path):
    journal = FederationVoteJournal(str(tmp_path / "corrupt-existing-vote.sqlite"))
    quorum = make_quorum()
    journal.submit(
        quorum, (make_vote("node-a"),),
        proposal_digest=DIGEST, epoch=12,
    )
    journal._db.execute(
        "UPDATE federation_votes SET approved=2 WHERE node_id=?", ("node-a",)
    )

    with pytest.raises(RuntimeError, match="persisted_federation_vote_malformed"):
        journal.submit(
            quorum, (make_vote("node-b"),),
            proposal_digest=DIGEST, epoch=12,
        )

    rows = journal._db.execute(
        "SELECT node_id FROM federation_votes WHERE epoch=? AND proposal_digest=? ORDER BY node_id",
        (12, DIGEST),
    ).fetchall()
    assert rows == [("node-a",)]
    journal.close()

def test_evaluate_persisted_revalidates_current_signature_verifier(tmp_path):
    journal = FederationVoteJournal(str(tmp_path / "verified-read.sqlite"))
    original = make_quorum()
    journal.submit(original, (make_vote("node-a"), make_vote("node-b")), proposal_digest=DIGEST, epoch=12)
    rejecting = FederationQuorum(("node-a", "node-b", "node-c"), epoch=12, verify_signature=lambda vote: False)
    with pytest.raises(PermissionError, match="invalid_node_vote_signature"):
        journal.evaluate_persisted(rejecting, epoch=12, proposal_digest=DIGEST)
    journal.close()


def test_evaluate_persisted_rejects_changed_membership_even_on_read(tmp_path):
    journal = FederationVoteJournal(str(tmp_path / "verified-membership-read.sqlite"))
    journal.submit(make_quorum(), (make_vote("node-a"),), proposal_digest=DIGEST, epoch=12)
    changed = FederationQuorum(("node-a", "node-b", "node-d"), epoch=12, verify_signature=lambda vote: vote.signature == b"valid")
    with pytest.raises(PermissionError, match="federation_membership_changed_within_epoch"):
        journal.evaluate_persisted(changed, epoch=12, proposal_digest=DIGEST)
    journal.close()


def test_evaluate_persisted_requires_membership_binding_for_existing_votes(tmp_path):
    journal = FederationVoteJournal(str(tmp_path / "unbound-read.sqlite"))
    journal._db.execute(
        "INSERT INTO federation_votes (epoch, proposal_digest, node_id, approved, signature) VALUES (?, ?, ?, ?, ?)",
        (12, DIGEST, "node-a", 1, b"valid"),
    )
    with pytest.raises(RuntimeError, match="persisted_federation_membership_unbound"):
        journal.evaluate_persisted(make_quorum(), epoch=12, proposal_digest=DIGEST)
    journal.close()


def test_vote_journal_rejects_derived_quorum_and_vote_containers(tmp_path):
    class DerivedQuorum(FederationQuorum):
        def evaluate(self, votes, *, proposal_digest, epoch):
            raise AssertionError("derived quorum must not execute")

    class DerivedVotes(list):
        pass

    journal = FederationVoteJournal(str(tmp_path / "derived-inputs.sqlite"))
    derived = DerivedQuorum(
        ("node-a", "node-b", "node-c"), epoch=12,
        verify_signature=lambda vote: vote.signature == b"valid",
    )
    with pytest.raises(TypeError, match="federation_quorum_required"):
        journal.submit(derived, (), proposal_digest=DIGEST, epoch=12)
    with pytest.raises(TypeError, match="vote_sequence_required"):
        journal.submit(make_quorum(), DerivedVotes(), proposal_digest=DIGEST, epoch=12)
    assert journal.votes(epoch=12, proposal_digest=DIGEST) == ()
    journal.close()


def test_vote_journal_rejects_string_subclass_path():
    class DerivedPath(str):
        pass

    with pytest.raises(ValueError, match="durable_federation_vote_path_required"):
        FederationVoteJournal(DerivedPath("/tmp/derived-votes.sqlite"))


def test_vote_journal_rolls_back_submission_on_base_exception(tmp_path, monkeypatch):
    journal = FederationVoteJournal(str(tmp_path / "vote-base-exception.sqlite"))
    def interrupt(*_args, **_kwargs):
        raise KeyboardInterrupt()
    monkeypatch.setattr(journal, "_load", interrupt)

    with pytest.raises(KeyboardInterrupt):
        journal.submit(
            make_quorum(), (make_vote("node-a"), make_vote("node-b")),
            proposal_digest=DIGEST, epoch=12,
        )

    assert journal._db.in_transaction is False
    assert journal._db.execute(
        "SELECT COUNT(*) FROM federation_epoch_memberships WHERE epoch=12"
    ).fetchone()[0] == 0
    assert journal._db.execute(
        "SELECT COUNT(*) FROM federation_votes WHERE epoch=12"
    ).fetchone()[0] == 0
    journal.close()



def test_federation_vote_journal_rejects_malformed_unicode_database_path():
    with pytest.raises(ValueError, match="durable_federation_vote_path_invalid_unicode"):
        FederationVoteJournal("bad-" + chr(0xD800) + ".sqlite")


def test_federation_vote_journal_rejects_oversized_database_path():
    with pytest.raises(ValueError, match="durable_federation_vote_path_invalid"):
        FederationVoteJournal("x" * 4097)


def test_evaluate_persisted_reads_membership_and_votes_in_one_snapshot(tmp_path):
    journal = FederationVoteJournal(str(tmp_path / "votes-read-snapshot.sqlite"))
    quorum = make_quorum()
    journal.submit(quorum, (make_vote("node-a"),), proposal_digest=DIGEST, epoch=12)
    original = journal._load

    def assert_snapshot(epoch, proposal_digest):
        assert journal._db.in_transaction
        return original(epoch, proposal_digest)

    journal._load = assert_snapshot
    result = journal.evaluate_persisted(quorum, epoch=12, proposal_digest=DIGEST)
    assert result.status == "no_quorum"
    assert not journal._db.in_transaction
    journal.close()


def test_evaluate_persisted_rejects_caller_owned_transaction(tmp_path):
    journal = FederationVoteJournal(str(tmp_path / "votes-caller-transaction.sqlite"))
    quorum = make_quorum()
    journal.submit(quorum, (make_vote("node-a"),), proposal_digest=DIGEST, epoch=12)

    journal._db.execute("BEGIN")
    try:
        with pytest.raises(
            RuntimeError, match="federation_evaluation_inside_caller_transaction",
        ):
            journal.evaluate_persisted(quorum, epoch=12, proposal_digest=DIGEST)
        assert journal._db.in_transaction
    finally:
        if journal._db.in_transaction:
            journal._db.execute("ROLLBACK")
    assert not journal._db.in_transaction
    journal.close()


def test_signature_verifier_runs_without_journal_lock_during_submit(tmp_path):
    journal = FederationVoteJournal(str(tmp_path / "verifier-outside-lock.sqlite"))
    calls = []

    def verify(vote):
        calls.append(vote.node_id)
        assert not journal._lock._is_owned()
        assert not journal._db.in_transaction
        return vote.signature == b"valid"

    quorum = FederationQuorum(
        ("node-a", "node-b", "node-c"), epoch=12,
        verify_signature=verify,
    )
    vote = NodeVote("node-a", 12, DIGEST, True, b"valid", quorum.membership_digest)
    result = journal.submit(quorum, (vote,), proposal_digest=DIGEST, epoch=12)
    assert result.status == "no_quorum"
    assert calls.count("node-a") >= 2
    assert not journal._db.in_transaction
    journal.close()


def test_signature_verifier_runs_without_journal_lock_during_persisted_evaluation(tmp_path):
    journal = FederationVoteJournal(str(tmp_path / "read-verifier-outside-lock.sqlite"))
    initial = make_quorum()
    journal.submit(
        initial, (make_vote("node-a"),),
        proposal_digest=DIGEST, epoch=12,
    )
    calls = []

    def verify(vote):
        calls.append(vote.node_id)
        assert not journal._lock._is_owned()
        assert not journal._db.in_transaction
        return vote.signature == b"valid"

    quorum = FederationQuorum(
        ("node-a", "node-b", "node-c"), epoch=12,
        verify_signature=verify,
    )
    result = journal.evaluate_persisted(
        quorum, epoch=12, proposal_digest=DIGEST,
    )
    assert result.status == "no_quorum"
    assert calls == ["node-a"]
    assert not journal._db.in_transaction
    journal.close()


def test_concurrent_distinct_votes_retry_and_preserve_both_submissions(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    path = str(tmp_path / "concurrent-distinct-votes.sqlite")
    first = FederationVoteJournal(path)
    second = FederationVoteJournal(path)
    quorum = make_quorum()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(
            lambda pair: pair[0].submit(
                quorum, (pair[1],), proposal_digest=DIGEST, epoch=12,
            ),
            ((first, make_vote("node-a")), (second, make_vote("node-b"))),
        ))

    assert len(results) == 2
    assert {vote.node_id for vote in first.votes(epoch=12, proposal_digest=DIGEST)} == {
        "node-a", "node-b",
    }
    assert first.evaluate_persisted(
        quorum, epoch=12, proposal_digest=DIGEST,
    ).status == "approved"
    first.close()
    second.close()


def test_signature_verifier_cannot_mutate_the_vote_list_that_will_be_committed(tmp_path):
    journal = FederationVoteJournal(str(tmp_path / "immutable-input-snapshot.sqlite"))
    supplied = [make_vote("node-a")]
    mutated = {"done": False}

    def verify(vote):
        if not mutated["done"]:
            mutated["done"] = True
            supplied.append(make_vote("node-b"))
        return vote.signature == b"valid"

    quorum = FederationQuorum(
        ("node-a", "node-b", "node-c"), epoch=12,
        verify_signature=verify,
    )
    result = journal.submit(
        quorum, supplied, proposal_digest=DIGEST, epoch=12,
    )
    assert result.status == "no_quorum"
    assert [vote.node_id for vote in journal.votes(
        epoch=12, proposal_digest=DIGEST,
    )] == ["node-a"]
    assert len(supplied) == 2
    journal.close()


def test_submit_freezes_mutable_vote_list_before_external_signature_verifier(tmp_path):
    journal = FederationVoteJournal(str(tmp_path / "mutable-vote-input.sqlite"))
    supplied = []
    injected = False

    def verify(vote):
        nonlocal injected
        if not injected:
            injected = True
            supplied.append(make_vote("node-b"))
        return vote.signature == b"valid"

    quorum = FederationQuorum(
        ("node-a", "node-b", "node-c"), epoch=12,
        verify_signature=verify,
    )
    supplied.append(NodeVote(
        "node-a", 12, DIGEST, True, b"valid", quorum.membership_digest,
    ))

    journal.submit(
        quorum, supplied, proposal_digest=DIGEST, epoch=12,
    )

    persisted = journal.votes(epoch=12, proposal_digest=DIGEST)
    assert tuple(vote.node_id for vote in persisted) == ("node-a",)
    assert {vote.node_id for vote in supplied} == {"node-a", "node-b"}
    journal.close()


def test_submit_rejects_caller_owned_transaction_before_signature_verifier(tmp_path):
    journal = FederationVoteJournal(str(tmp_path / "submit-caller-transaction.sqlite"))
    calls = []

    def verify(vote):
        calls.append(vote.node_id)
        return True

    quorum = FederationQuorum(
        ("node-a", "node-b", "node-c"), epoch=12,
        verify_signature=verify,
    )
    vote = NodeVote("node-a", 12, DIGEST, True, b"valid", quorum.membership_digest)
    journal._db.execute("BEGIN")
    try:
        with pytest.raises(
            RuntimeError, match="federation_submission_inside_caller_transaction",
        ):
            journal.submit(quorum, (vote,), proposal_digest=DIGEST, epoch=12)
        assert calls == []
        assert journal._db.in_transaction
    finally:
        if journal._db.in_transaction:
            journal._db.execute("ROLLBACK")
    journal.close()


def test_federation_membership_cannot_change_inside_persisted_epoch_after_restart(tmp_path):
    path = str(tmp_path / "membership-epoch-pin.sqlite")
    first = FederationVoteJournal(path)
    original = make_quorum()
    first.submit(
        original, (make_vote("node-a"),),
        proposal_digest=DIGEST, epoch=12,
    )
    first.close()

    reopened = FederationVoteJournal(path)
    substituted = FederationQuorum(
        ("node-a", "node-b", "node-d"),
        epoch=12,
        verify_signature=lambda vote: vote.signature == b"valid",
    )
    substituted_vote = NodeVote(
        "node-b", 12, DIGEST, True, b"valid",
        substituted.membership_digest,
    )
    with pytest.raises(
        PermissionError, match="federation_membership_changed_within_epoch",
    ):
        reopened.submit(
            substituted, (substituted_vote,),
            proposal_digest=DIGEST, epoch=12,
        )
    assert reopened.votes(epoch=12, proposal_digest=DIGEST) == (
        make_vote("node-a"),
    )
    reopened.close()


def test_membership_epoch_initialization_is_single_winner_across_journals(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    path = str(tmp_path / "membership-race.sqlite")
    first = FederationVoteJournal(path)
    second = FederationVoteJournal(path)
    original = make_quorum()
    competing = FederationQuorum(
        ("node-a", "node-b", "node-d"),
        epoch=12,
        verify_signature=lambda vote: vote.signature == b"valid",
    )
    proposals = ("a" * 64, "b" * 64)

    def submit(journal, quorum, proposal):
        vote = NodeVote(
            "node-a", 12, proposal, True, b"valid", quorum.membership_digest,
        )
        try:
            return journal.submit(
                quorum, (vote,), proposal_digest=proposal, epoch=12,
            )
        except PermissionError as exc:
            return exc

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(
            lambda args: submit(*args),
            ((first, original, proposals[0]), (second, competing, proposals[1])),
        ))

    accepted = [item for item in results if not isinstance(item, Exception)]
    denied = [item for item in results if isinstance(item, PermissionError)]
    assert len(accepted) == 1
    assert len(denied) == 1
    assert "federation_membership_changed_within_epoch" in str(denied[0])

    # The epoch pin is global to the epoch, not scoped to one proposal.
    winning = original if first._db.execute(
        "SELECT membership_digest FROM federation_epoch_memberships WHERE epoch=12"
    ).fetchone()[0] == original.membership_digest else competing
    other_proposal = proposals[1] if winning is original else proposals[0]
    with pytest.raises(PermissionError, match="federation_membership_changed_within_epoch"):
        first.submit(
            competing if winning is original else original,
            (), proposal_digest=other_proposal, epoch=12,
        )
    first.close()
    second.close()

