from types import MappingProxyType

import pytest

from core.context import ContextSnapshot
from core.contracts import ActionSpec
from core.evidence_digest import action_spec_digest, context_snapshot_digest


def test_context_snapshot_digest_is_stable_for_equivalent_snapshots():
    left = ContextSnapshot("task-1", {"b": 2, "a": [1, True]}, ("source-1",), 3)
    right = ContextSnapshot("task-1", {"a": [1, True], "b": 2}, ("source-1",), 3)
    assert context_snapshot_digest(left) == context_snapshot_digest(right)


def test_context_snapshot_digest_binds_version_and_sources():
    base = ContextSnapshot("task-1", {"value": 1}, ("source-1",), 1)
    changed_version = ContextSnapshot("task-1", {"value": 1}, ("source-1",), 2)
    changed_source = ContextSnapshot("task-1", {"value": 1}, ("source-2",), 1)
    assert context_snapshot_digest(base) != context_snapshot_digest(changed_version)
    assert context_snapshot_digest(base) != context_snapshot_digest(changed_source)


def test_context_snapshot_digest_rejects_arbitrary_values():
    class Unstable:
        def __repr__(self):
            raise AssertionError("repr must not be called")

    snapshot = ContextSnapshot("task-1", {"value": Unstable()}, (), 1)
    with pytest.raises(ValueError, match="canonical_type_unsupported"):
        context_snapshot_digest(snapshot)


def test_context_snapshot_digest_rejects_non_builtin_values_mapping():
    snapshot = ContextSnapshot("task-1", MappingProxyType({"value": 1}), (), 1)
    with pytest.raises(ValueError, match="context_snapshot_values_must_be_builtin_dict"):
        context_snapshot_digest(snapshot)


def test_action_spec_digest_binds_all_action_fields_and_parameters():
    base = ActionSpec(
        action_id="act:step-1",
        action_type="capability.read",
        target="resource-1",
        parameters={"task_id": "step-1", "limit": 4},
        risk_class="normal",
        requires_authorization=True,
        execution_id="exec-1",
    )
    changed_parameters = ActionSpec(
        action_id="act:step-1",
        action_type="capability.read",
        target="resource-1",
        parameters={"task_id": "step-1", "limit": 5},
        risk_class="normal",
        requires_authorization=True,
        execution_id="exec-1",
    )
    assert action_spec_digest(base) != action_spec_digest(changed_parameters)


def test_action_spec_digest_is_stable_for_equivalent_parameter_order():
    first = ActionSpec("act:1", "read", "target", {"a": 1, "b": 2}, "normal", True, "exec-1")
    second = ActionSpec("act:1", "read", "target", {"b": 2, "a": 1}, "normal", True, "exec-1")
    assert action_spec_digest(first) == action_spec_digest(second)


def test_action_spec_digest_rejects_custom_mapping_implementation():
    action = ActionSpec("act:1", "read", "target", MappingProxyType({"a": 1}), "normal", True, "exec-1")
    with pytest.raises(ValueError, match="action_spec_parameters_must_be_builtin_dict"):
        action_spec_digest(action)

def test_context_snapshot_digest_rejects_subclasses():
    class ExtendedSnapshot(ContextSnapshot):
        pass

    snapshot = ExtendedSnapshot("task-1", {}, (), 1)
    with pytest.raises(ValueError, match="context_snapshot_required"):
        context_snapshot_digest(snapshot)


def test_action_spec_digest_rejects_subclasses():
    class ExtendedAction(ActionSpec):
        pass

    action = ExtendedAction("act:1", "read", "target", {}, "normal", True, "exec-1")
    with pytest.raises(ValueError, match="action_spec_invalid"):
        action_spec_digest(action)

def test_action_spec_digest_rejects_string_subclasses_before_contract_methods():
    class HostileString(str):
        def strip(self):
            raise AssertionError("custom string method must not be called")

    action = ActionSpec(HostileString("act:1"), "read", "target", {}, "normal", True, "exec-1")
    with pytest.raises(ValueError, match="action_spec_text_field_must_be_builtin_string"):
        action_spec_digest(action)


def test_context_snapshot_digest_rejects_string_subclasses():
    class HostileString(str):
        def strip(self):
            raise AssertionError("custom string method must not be called")

    snapshot = ContextSnapshot(HostileString("task-1"), {}, (), 1)
    with pytest.raises(ValueError, match="context_snapshot_task_id_required"):
        context_snapshot_digest(snapshot)
