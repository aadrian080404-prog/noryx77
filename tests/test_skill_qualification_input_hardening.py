import pytest

from core.skill_qualification import SkillQualificationRegistry


class HostileString(str):
    def strip(self):
        raise AssertionError("hostile strip must not execute")

    def encode(self, *args, **kwargs):
        raise AssertionError("hostile encode must not execute")


def test_qualification_registry_rejects_hostile_identity_strings():
    registry = SkillQualificationRegistry()
    with pytest.raises(ValueError, match="invalid_skill_qualification_identity"):
        registry.propose(HostileString("agent-1"), "research", "1", proposer_id="reviewer-1")


def test_qualification_registry_rejects_hostile_status_and_digest_strings():
    registry = SkillQualificationRegistry()
    registry.propose("agent-1", "research", "1", proposer_id="reviewer-1")

    with pytest.raises(ValueError, match="invalid_skill_qualification_status"):
        registry.transition(
            "agent-1", "research", "1",
            expected_status=HostileString("proposed"),
            new_status="sandboxed",
            actor_id="reviewer-1",
            evidence_digest="a" * 64,
        )

    with pytest.raises(ValueError, match="qualification_evidence_digest_required"):
        registry.transition(
            "agent-1", "research", "1",
            expected_status="proposed",
            new_status="sandboxed",
            actor_id="reviewer-1",
            evidence_digest=HostileString("a" * 64),
        )


def test_qualification_registry_rejects_hostile_sqlite_path():
    with pytest.raises(ValueError, match="durable_skill_qualification_path_required"):
        SkillQualificationRegistry(sqlite_path=HostileString("/tmp/qualification.sqlite"))


def test_qualification_lookup_fails_closed_for_hostile_identity_strings():
    registry = SkillQualificationRegistry()
    assert registry.get(HostileString("agent-1"), "research", "1") is None
    assert not registry.is_eligible("agent-1", HostileString("research"), "1")

def test_qualification_registry_detects_live_audit_tampering_before_read(tmp_path):
    import sqlite3

    path = str(tmp_path / "live-qualification-audit-tamper.sqlite3")
    registry = SkillQualificationRegistry(sqlite_path=path)
    registry.propose("agent-1", "research", "1", proposer_id="reviewer-1")
    with sqlite3.connect(path) as db:
        db.execute(
            "UPDATE skill_qualification_events SET status=? WHERE sequence=1",
            ("approved",),
        )
    with pytest.raises(RuntimeError, match="skill_qualification_audit_chain_invalid"):
        registry.get("agent-1", "research", "1")
    registry.close()


def test_qualification_registry_refreshes_live_records_across_instances(tmp_path):
    path = str(tmp_path / "qualification-live-instances.sqlite3")
    first = SkillQualificationRegistry(sqlite_path=path)
    first.propose("agent-1", "research", "1", proposer_id="reviewer-1")
    second = SkillQualificationRegistry(sqlite_path=path)
    updated = second.transition(
        "agent-1", "research", "1",
        expected_status="proposed", new_status="sandboxed",
        actor_id="reviewer-2", evidence_digest="a" * 64,
    )
    assert first.get("agent-1", "research", "1") == updated
    first.close()
    second.close()
