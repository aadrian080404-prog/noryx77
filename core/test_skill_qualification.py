import hashlib
import json
import pytest
import sqlite3

from core.skill_qualification import SkillQualificationRegistry


DIGEST_A = "a" * 64
DIGEST_B = "b" * 64


def qualify(registry, agent="agent-1", skill="research", version="1"):
    registry.propose(agent, skill, version, proposer_id="owner")
    registry.transition(agent, skill, version, expected_status="proposed",
                        new_status="sandboxed", actor_id="sandbox",
                        evidence_digest=DIGEST_A)
    registry.transition(agent, skill, version, expected_status="sandboxed",
                        new_status="tested", actor_id="test-runner",
                        evidence_digest=DIGEST_B, tests_passed=True)


def test_skill_is_not_dispatch_eligible_until_independently_approved():
    registry = SkillQualificationRegistry(
        authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer"
    )
    qualify(registry)
    assert not registry.is_eligible("agent-1", "research")
    approved = registry.transition(
        "agent-1", "research", "1", expected_status="tested",
        new_status="approved", actor_id="reviewer", evidence_digest=DIGEST_A,
    )
    assert approved.revision == 4
    assert registry.is_eligible("agent-1", "research")


def test_tested_transition_requires_explicit_passing_test_evidence():
    registry = SkillQualificationRegistry()
    registry.propose("agent-1", "research", "1", proposer_id="owner")
    registry.transition("agent-1", "research", "1", expected_status="proposed",
                        new_status="sandboxed", actor_id="sandbox",
                        evidence_digest=DIGEST_A)
    with pytest.raises(PermissionError, match="passing_test_evidence"):
        registry.transition("agent-1", "research", "1", expected_status="sandboxed",
                            new_status="tested", actor_id="runner",
                            evidence_digest=DIGEST_B, tests_passed=False)


def test_approval_requires_separate_authorized_reviewer():
    registry = SkillQualificationRegistry(
        authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer"
    )
    qualify(registry)
    with pytest.raises(PermissionError, match="independent_approver"):
        registry.transition("agent-1", "research", "1", expected_status="tested",
                            new_status="approved", actor_id="agent-1",
                            evidence_digest=DIGEST_A)
    with pytest.raises(PermissionError, match="not_authorized"):
        registry.transition("agent-1", "research", "1", expected_status="tested",
                            new_status="approved", actor_id="untrusted",
                            evidence_digest=DIGEST_A)


def test_suspension_immediately_removes_eligibility_and_revocation_is_terminal():
    registry = SkillQualificationRegistry(
        authorize_approver=lambda actor, agent, skill, digest: True
    )
    qualify(registry)
    registry.transition("agent-1", "research", "1", expected_status="tested",
                        new_status="approved", actor_id="reviewer",
                        evidence_digest=DIGEST_A)
    registry.transition("agent-1", "research", "1", expected_status="approved",
                        new_status="suspended", actor_id="security",
                        evidence_digest=DIGEST_B)
    assert not registry.is_eligible("agent-1", "research")
    registry.transition("agent-1", "research", "1", expected_status="suspended",
                        new_status="revoked", actor_id="security",
                        evidence_digest=DIGEST_A)
    with pytest.raises(PermissionError, match="invalid_skill_qualification_transition"):
        registry.transition("agent-1", "research", "1", expected_status="revoked",
                            new_status="approved", actor_id="reviewer",
                            evidence_digest=DIGEST_B)


def test_optimistic_state_conflict_prevents_stale_transition():
    registry = SkillQualificationRegistry()
    registry.propose("agent-1", "research", "1", proposer_id="owner")
    registry.transition("agent-1", "research", "1", expected_status="proposed",
                        new_status="sandboxed", actor_id="sandbox",
                        evidence_digest=DIGEST_A)
    with pytest.raises(RuntimeError, match="state_conflict"):
        registry.transition("agent-1", "research", "1", expected_status="proposed",
                            new_status="revoked", actor_id="security",
                            evidence_digest=DIGEST_B)


def test_two_registry_instances_reject_stale_cross_instance_transition(tmp_path):
    path = str(tmp_path / "qualification-race.sqlite")
    first = SkillQualificationRegistry(sqlite_path=path)
    second = SkillQualificationRegistry(sqlite_path=path)
    first.propose("agent-1", "research", "1", proposer_id="owner")
    assert second.get("agent-1", "research", "1") is not None

    first.transition(
        "agent-1", "research", "1", expected_status="proposed",
        new_status="sandboxed", actor_id="sandbox", evidence_digest=DIGEST_A,
    )
    with pytest.raises(RuntimeError, match="skill_qualification_state_conflict"):
        second.transition(
            "agent-1", "research", "1", expected_status="proposed",
            new_status="revoked", actor_id="security", evidence_digest=DIGEST_B,
        )
    assert second.get("agent-1", "research", "1").status == "sandboxed"
    first.close()
    second.close()


def test_sqlite_registry_recovers_qualification_and_revision(tmp_path):
    path = str(tmp_path / "qualifications.sqlite")
    first = SkillQualificationRegistry(
        sqlite_path=path,
        authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer",
    )
    qualify(first)
    approved = first.transition(
        "agent-1", "research", "1", expected_status="tested",
        new_status="approved", actor_id="reviewer", evidence_digest=DIGEST_A,
    )
    assert approved.revision == 4
    first.close()

    reopened = SkillQualificationRegistry(
        sqlite_path=path,
        authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer",
    )
    recovered = reopened.get("agent-1", "research", "1")
    assert recovered == approved
    assert reopened.is_eligible("agent-1", "research")
    with pytest.raises(RuntimeError, match="state_conflict"):
        reopened.transition(
            "agent-1", "research", "1", expected_status="tested",
            new_status="suspended", actor_id="security", evidence_digest=DIGEST_B,
        )
    reopened.close()


def test_sqlite_registry_rejects_memory_only_database_path():
    with pytest.raises(ValueError, match="durable_skill_qualification_path_required"):
        SkillQualificationRegistry(sqlite_path=":memory:")


def test_sqlite_registry_observes_revocation_from_another_process_view(tmp_path):
    path = str(tmp_path / "shared-qualifications.sqlite")
    authorizer = lambda actor, agent, skill, digest: actor == "reviewer"
    writer = SkillQualificationRegistry(sqlite_path=path, authorize_approver=authorizer)
    qualify(writer)
    writer.transition(
        "agent-1", "research", "1", expected_status="tested",
        new_status="approved", actor_id="reviewer", evidence_digest=DIGEST_A,
    )
    reader = SkillQualificationRegistry(sqlite_path=path, authorize_approver=authorizer)
    assert reader.is_eligible("agent-1", "research")

    writer.transition(
        "agent-1", "research", "1", expected_status="approved",
        new_status="suspended", actor_id="security", evidence_digest=DIGEST_B,
    )
    assert not reader.is_eligible("agent-1", "research")
    writer.close()
    reader.close()


def test_skill_qualification_rejects_unencodable_utf8_identity():
    registry = SkillQualificationRegistry()
    with pytest.raises(ValueError, match="invalid_skill_qualification_identity"):
        registry.propose("bad" + chr(0xD800), "research", "1", proposer_id="owner")
    assert registry.get("agent-1", "research", "1") is None


@pytest.mark.parametrize(
    ("column", "value"),
    [("status", "unknown"), ("revision", 0), ("evidence_digest", "bad-digest")],
)
def test_sqlite_registry_rejects_malformed_persisted_qualification(tmp_path, column, value):
    path = str(tmp_path / "malformed-qualification.sqlite")
    registry = SkillQualificationRegistry(sqlite_path=path)
    registry.propose("agent-1", "research", "1", proposer_id="owner")
    registry.close()
    with sqlite3.connect(path) as db:
        db.execute(
            f"UPDATE skill_qualifications SET {column}=? WHERE agent_id=?",
            (value, "agent-1"),
        )
    with pytest.raises(RuntimeError, match="persisted_skill_qualification_malformed"):
        SkillQualificationRegistry(sqlite_path=path)


def test_sqlite_registry_revalidates_qualification_on_live_read(tmp_path):
    path = str(tmp_path / "live-malformed-qualification.sqlite")
    registry = SkillQualificationRegistry(sqlite_path=path)
    registry.propose("agent-1", "research", "1", proposer_id="owner")
    with sqlite3.connect(path) as db:
        db.execute(
            "UPDATE skill_qualifications SET revision=? WHERE agent_id=?",
            (-1, "agent-1"),
        )
    with pytest.raises(RuntimeError, match="persisted_skill_qualification_malformed"):
        registry.get("agent-1", "research", "1")
    registry.close()


def test_stale_approval_does_not_invoke_approver():
    calls = []
    registry = SkillQualificationRegistry(
        authorize_approver=lambda actor, agent, skill, digest: calls.append(actor) or True
    )
    registry.propose("agent-1", "research", "1", proposer_id="owner")
    registry.transition(
        "agent-1", "research", "1", expected_status="proposed",
        new_status="sandboxed", actor_id="sandbox", evidence_digest=DIGEST_A,
    )
    # "tested" -> "approved" is a valid transition shape, but the persisted
    # state is still sandboxed: this exercises the stale-state guard itself.
    with pytest.raises(RuntimeError, match="state_conflict"):
        registry.transition(
            "agent-1", "research", "1", expected_status="tested",
            new_status="approved", actor_id="reviewer", evidence_digest=DIGEST_A,
        )
    assert calls == []


def test_sqlite_audit_chain_records_atomic_transitions_and_survives_restart(tmp_path):
    path = str(tmp_path / "qualification-audit.sqlite")
    registry = SkillQualificationRegistry(sqlite_path=path)
    registry.propose("agent-1", "research", "1", proposer_id="owner")
    registry.transition(
        "agent-1", "research", "1", expected_status="proposed",
        new_status="sandboxed", actor_id="sandbox", evidence_digest=DIGEST_A,
    )
    rows = registry._db.execute(
        "SELECT transition, revision, previous_digest, event_digest "
        "FROM skill_qualification_events ORDER BY sequence"
    ).fetchall()
    assert [row[0] for row in rows] == ["proposed", "transition"]
    assert [row[1] for row in rows] == [1, 2]
    assert rows[0][2] == ""
    assert rows[1][2] == rows[0][3]
    registry.close()

    reopened = SkillQualificationRegistry(sqlite_path=path)
    assert reopened.get("agent-1", "research", "1").status == "sandboxed"
    reopened.close()


def test_sqlite_audit_chain_rejects_tampered_event(tmp_path):
    path = str(tmp_path / "tampered-qualification-audit.sqlite")
    registry = SkillQualificationRegistry(sqlite_path=path)
    registry.propose("agent-1", "research", "1", proposer_id="owner")
    registry.close()
    with sqlite3.connect(path) as db:
        db.execute(
            "UPDATE skill_qualification_events SET actor_id=? WHERE sequence=1",
            ("attacker",),
        )
    with pytest.raises(RuntimeError, match="skill_qualification_audit_chain_invalid"):
        SkillQualificationRegistry(sqlite_path=path)


def test_sqlite_audit_event_and_state_rollback_together_on_event_failure(tmp_path):
    path = str(tmp_path / "qualification-audit-rollback.sqlite")
    registry = SkillQualificationRegistry(sqlite_path=path)
    registry._db.execute(
        "CREATE TRIGGER reject_qualification_audit BEFORE INSERT ON skill_qualification_events "
        "BEGIN SELECT RAISE(ABORT, 'audit_write_rejected'); END"
    )
    with pytest.raises(sqlite3.IntegrityError, match="audit_write_rejected"):
        registry.propose("agent-1", "research", "1", proposer_id="owner")
    assert registry.get("agent-1", "research", "1") is None
    assert registry._db.execute("SELECT COUNT(*) FROM skill_qualification_events").fetchone()[0] == 0
    registry.close()


def test_commit_callback_is_fenced_by_exact_qualification_revision():
    registry = SkillQualificationRegistry(
        authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer",
    )
    qualify(registry)
    snapshot = registry.transition(
        "agent-1", "research", "1", expected_status="tested",
        new_status="approved", actor_id="reviewer", evidence_digest=DIGEST_A,
    )
    assert registry.run_if_unchanged((snapshot,), lambda: "committed") == "committed"

    registry.transition(
        "agent-1", "research", "1", expected_status="approved",
        new_status="suspended", actor_id="security-reviewer",
        evidence_digest=DIGEST_B,
    )
    invoked = []
    with pytest.raises(PermissionError, match="skill_qualification_changed_before_commit"):
        registry.run_if_unchanged((snapshot,), lambda: invoked.append(True))
    assert invoked == []


def test_commit_callback_rejects_malformed_or_duplicate_snapshots():
    from core.skill_qualification import SkillQualification

    registry = SkillQualificationRegistry(
        authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer",
    )
    qualify(registry)
    snapshot = registry.transition(
        "agent-1", "research", "1", expected_status="tested",
        new_status="approved", actor_id="reviewer", evidence_digest=DIGEST_A,
    )
    with pytest.raises(ValueError, match="duplicate_qualification_commit_snapshot"):
        registry.run_if_unchanged((snapshot, snapshot), lambda: None)
    malformed = SkillQualification(
        snapshot.agent_id, snapshot.skill_name, snapshot.version,
        "suspended", snapshot.evidence_digest, snapshot.actor_id,
        snapshot.revision,
    )
    with pytest.raises(ValueError, match="invalid_qualification_commit_snapshot"):
        registry.run_if_unchanged((malformed,), lambda: None)


def test_sqlite_audit_chain_rejects_noncontiguous_sequence(tmp_path):
    path = str(tmp_path / "qualification-audit-sequence-gap.sqlite")
    registry = SkillQualificationRegistry(sqlite_path=path)
    registry.propose("agent-1", "research", "1", proposer_id="owner")
    registry.close()
    with sqlite3.connect(path) as db:
        db.execute(
            "UPDATE skill_qualification_events SET sequence=7 WHERE sequence=1"
        )
    with pytest.raises(RuntimeError, match="skill_qualification_audit_chain_invalid"):
        SkillQualificationRegistry(sqlite_path=path)


def test_skill_qualification_proposal_rolls_back_on_base_exception(tmp_path, monkeypatch):
    registry = SkillQualificationRegistry(
        sqlite_path=str(tmp_path / "qualification-base-exception.sqlite"),
    )
    def interrupt(*_args):
        raise KeyboardInterrupt()
    monkeypatch.setattr(registry, "_append_audit_event", interrupt)

    with pytest.raises(KeyboardInterrupt):
        registry.propose("agent-base", "research", "1", proposer_id="owner")

    assert registry._db.in_transaction is False
    assert registry._db.execute(
        "SELECT COUNT(*) FROM skill_qualifications WHERE agent_id=?",
        ("agent-base",),
    ).fetchone()[0] == 0
    assert registry.get("agent-base", "research", "1") is None
    registry.close()



def test_skill_qualification_audit_rejects_revision_gap_with_rehashed_event(tmp_path):
    path = str(tmp_path / "qualification-revision-gap.sqlite")
    registry = SkillQualificationRegistry(sqlite_path=path)
    registry.propose("agent-gap", "research", "1", proposer_id="owner")
    registry.transition(
        "agent-gap", "research", "1", expected_status="proposed",
        new_status="sandboxed", actor_id="sandbox", evidence_digest=DIGEST_A,
    )
    registry.close()

    with sqlite3.connect(path) as db:
        row = db.execute(
            "SELECT agent_id,skill_name,version,transition,status,evidence_digest,"
            "actor_id,previous_digest FROM skill_qualification_events WHERE sequence=2"
        ).fetchone()
        agent_id, skill_name, version, transition, status, evidence, actor, previous = row
        payload = {
            "agent_id": agent_id,
            "skill_name": skill_name,
            "version": version,
            "revision": 9,
            "transition": transition,
            "status": status,
            "evidence_digest": evidence,
            "actor_id": actor,
            "previous_digest": previous,
        }
        digest = hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        db.execute(
            "UPDATE skill_qualification_events SET revision=9,event_digest=? WHERE sequence=2",
            (digest,),
        )
        db.execute(
            "UPDATE skill_qualifications SET revision=9 WHERE agent_id=? AND skill_name=? AND version=?",
            ("agent-gap", "research", "1"),
        )

    with pytest.raises(RuntimeError, match="skill_qualification_audit_chain_invalid"):
        SkillQualificationRegistry(sqlite_path=path)



@pytest.mark.parametrize(
    "path, message",
    [
        ("bad-" + chr(0xD800) + ".sqlite", "durable_skill_qualification_path_invalid_unicode"),
        ("x" * 4097, "durable_skill_qualification_path_invalid"),
    ],
)
def test_skill_qualification_registry_rejects_malformed_or_oversized_paths(path, message):
    with pytest.raises(ValueError, match=message):
        SkillQualificationRegistry(sqlite_path=path)


def test_get_reads_qualification_and_audit_chain_in_one_snapshot(tmp_path):
    registry = SkillQualificationRegistry(sqlite_path=str(tmp_path / "qualification-read-snapshot.sqlite"))
    qualify(registry, agent="agent-snapshot", skill="skill-snapshot")
    expected = registry._records[("agent-snapshot", "skill-snapshot", "1")]
    original = registry._record_from_row

    def assert_snapshot(row):
        assert registry._db.in_transaction
        return original(row)

    registry._record_from_row = assert_snapshot
    assert registry.get("agent-snapshot", "skill-snapshot", "1") == expected
    assert not registry._db.in_transaction
    registry.close()


def test_run_if_unchanged_preserves_caller_owned_transaction(tmp_path):
    registry = SkillQualificationRegistry(
        sqlite_path=str(tmp_path / "qualification-caller-transaction.sqlite"),
        authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer",
    )
    qualify(registry, agent="agent-caller-tx", skill="skill-caller-tx")
    snapshot = registry.transition(
        "agent-caller-tx", "skill-caller-tx", "1",
        expected_status="tested", new_status="approved",
        actor_id="reviewer", evidence_digest=DIGEST_A,
    )

    registry._db.execute("BEGIN")
    try:
        assert registry.run_if_unchanged(
            (snapshot,), lambda: "nested-commit-checked",
        ) == "nested-commit-checked"
        assert registry._db.in_transaction
    finally:
        if registry._db.in_transaction:
            registry._db.execute("ROLLBACK")
    assert not registry._db.in_transaction
    registry.close()


def test_sqlite_skill_qualification_uses_shared_bounded_wal_initializer(tmp_path, monkeypatch):
    import core.skill_qualification as qualification_module

    calls = []
    original_enable_wal = qualification_module.enable_wal

    def tracked_enable_wal(db, **kwargs):
        calls.append(db)
        return original_enable_wal(db, **kwargs)

    monkeypatch.setattr(qualification_module, "enable_wal", tracked_enable_wal)
    registry = SkillQualificationRegistry(
        sqlite_path=str(tmp_path / "shared-wal-qualification.sqlite3")
    )
    try:
        assert calls == [registry._db]
        assert registry._db.execute("PRAGMA journal_mode").fetchone() == ("wal",)
    finally:
        registry.close()


def test_signed_reviewer_attestation_binds_exact_skill_revision_and_survives_restart(tmp_path):
    from core.identity import AgentIdentityAuthority, IdentityRegistry

    reviewer, private_key = AgentIdentityAuthority.generate("reviewer-signed")
    identities = IdentityRegistry()
    identities.register(reviewer)
    path = str(tmp_path / "signed-review.sqlite")
    registry = SkillQualificationRegistry(sqlite_path=path, identity_registry=identities)
    qualify(registry)
    statement = registry.reviewer_statement(
        "agent-1", "research", "1", DIGEST_A, 4,
    )
    attestation = AgentIdentityAuthority.sign(reviewer, private_key, statement)
    approved = registry.transition(
        "agent-1", "research", "1", expected_status="tested",
        new_status="approved", actor_id="reviewer-signed",
        evidence_digest=DIGEST_A, reviewer_attestation=attestation,
    )
    assert approved.status == "approved"
    assert registry.is_eligible("agent-1", "research")
    registry.close()

    reopened = SkillQualificationRegistry(sqlite_path=path, identity_registry=identities)
    assert reopened.is_eligible("agent-1", "research")
    reopened.close()
    identities.close()


def test_signed_reviewer_attestation_rejects_digest_revision_and_untrusted_reviewer():
    from core.identity import AgentIdentityAuthority, IdentityRegistry

    reviewer, private_key = AgentIdentityAuthority.generate("reviewer-bound")
    untrusted, untrusted_key = AgentIdentityAuthority.generate("reviewer-untrusted")
    identities = IdentityRegistry()
    identities.register(reviewer)
    registry = SkillQualificationRegistry(identity_registry=identities)
    qualify(registry)

    wrong_digest = AgentIdentityAuthority.sign(
        reviewer, private_key,
        registry.reviewer_statement("agent-1", "research", "1", DIGEST_B, 4),
    )
    with pytest.raises(PermissionError, match="signed_skill_reviewer_attestation_required"):
        registry.transition(
            "agent-1", "research", "1", expected_status="tested",
            new_status="approved", actor_id="reviewer-bound",
            evidence_digest=DIGEST_A, reviewer_attestation=wrong_digest,
        )

    wrong_revision = AgentIdentityAuthority.sign(
        reviewer, private_key,
        registry.reviewer_statement("agent-1", "research", "1", DIGEST_A, 5),
    )
    with pytest.raises(PermissionError, match="signed_skill_reviewer_attestation_required"):
        registry.transition(
            "agent-1", "research", "1", expected_status="tested",
            new_status="approved", actor_id="reviewer-bound",
            evidence_digest=DIGEST_A, reviewer_attestation=wrong_revision,
        )

    untrusted_attestation = AgentIdentityAuthority.sign(
        untrusted, untrusted_key,
        registry.reviewer_statement("agent-1", "research", "1", DIGEST_A, 4),
    )
    with pytest.raises(PermissionError, match="signed_skill_reviewer_attestation_required"):
        registry.transition(
            "agent-1", "research", "1", expected_status="tested",
            new_status="approved", actor_id="reviewer-untrusted",
            evidence_digest=DIGEST_A, reviewer_attestation=untrusted_attestation,
        )
    identities.close()


def test_signed_reviewer_attestation_tampering_is_detected_on_restart(tmp_path):
    from core.identity import AgentIdentityAuthority, IdentityRegistry

    reviewer, private_key = AgentIdentityAuthority.generate("reviewer-tamper")
    identities = IdentityRegistry()
    identities.register(reviewer)
    path = str(tmp_path / "tampered-review.sqlite")
    registry = SkillQualificationRegistry(sqlite_path=path, identity_registry=identities)
    qualify(registry)
    attestation = AgentIdentityAuthority.sign(
        reviewer, private_key,
        registry.reviewer_statement("agent-1", "research", "1", DIGEST_A, 4),
    )
    registry.transition(
        "agent-1", "research", "1", expected_status="tested",
        new_status="approved", actor_id="reviewer-tamper",
        evidence_digest=DIGEST_A, reviewer_attestation=attestation,
    )
    registry.close()
    with sqlite3.connect(path) as db:
        db.execute(
            "UPDATE skill_reviewer_attestations SET signature=?",
            (b"x" * 64,),
        )
    with pytest.raises(RuntimeError, match="skill_reviewer_attestation_invalid"):
        SkillQualificationRegistry(sqlite_path=path, identity_registry=identities)
    identities.close()


def test_in_memory_signed_approval_stops_qualifying_after_reviewer_revocation():
    from core.identity import AgentIdentityAuthority, IdentityRegistry

    reviewer, private_key = AgentIdentityAuthority.generate("reviewer-revocable")
    identities = IdentityRegistry()
    identities.register(reviewer)
    registry = SkillQualificationRegistry(identity_registry=identities)
    qualify(registry)
    attestation = AgentIdentityAuthority.sign(
        reviewer, private_key,
        registry.reviewer_statement("agent-1", "research", "1", DIGEST_A, 4),
    )
    registry.transition(
        "agent-1", "research", "1", expected_status="tested",
        new_status="approved", actor_id="reviewer-revocable",
        evidence_digest=DIGEST_A, reviewer_attestation=attestation,
    )
    assert registry.is_eligible("agent-1", "research")
    identities.revoke("reviewer-revocable")
    assert not registry.is_eligible("agent-1", "research")
    identities.close()


def test_sqlite_commit_callback_rechecks_qualification_revision_across_registry_instances(tmp_path):
    path = str(tmp_path / "qualification-cross-instance-fence.sqlite")
    first = SkillQualificationRegistry(
        sqlite_path=path,
        authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer",
    )
    qualify(first)
    snapshot = first.transition(
        "agent-1", "research", "1", expected_status="tested",
        new_status="approved", actor_id="reviewer", evidence_digest=DIGEST_A,
    )
    second = SkillQualificationRegistry(
        sqlite_path=path,
        authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer",
    )
    invoked = []
    try:
        second.transition(
            "agent-1", "research", "1", expected_status="approved",
            new_status="suspended", actor_id="security-reviewer",
            evidence_digest=DIGEST_B,
        )
        with pytest.raises(
            PermissionError, match="skill_qualification_changed_before_commit",
        ):
            first.run_if_unchanged((snapshot,), lambda: invoked.append(True))
        assert invoked == []
        assert first.get("agent-1", "research", "1").status == "suspended"
    finally:
        second.close()
        first.close()
