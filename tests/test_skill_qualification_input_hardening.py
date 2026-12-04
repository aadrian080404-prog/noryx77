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
