import pytest

from core.state import NORYXState, StateStore


def _commit(store, state=None, *, execution_id="execution-1", confidence=0.5):
    state = state or NORYXState(input_digest="a" * 64, confidence=confidence)
    return store.commit(
        state,
        execution_id=execution_id,
        task_id="task-1",
        verification_valid=True,
        verification_stage="runtime_result",
        principal_id="runtime-principal",
        principal_key_fingerprint="b" * 64,
    )


def test_state_store_rejects_malformed_unicode_identity_without_mutation():
    store = StateStore()
    with pytest.raises(ValueError, match="invalid_execution_id"):
        _commit(store, execution_id="invalid-\ud800")
    assert len(store) == 0


def test_state_store_rejects_derived_string_identity():
    class HostileString(str):
        def strip(self, *args, **kwargs):
            raise AssertionError("hostile strip must not run")

    store = StateStore()
    with pytest.raises(ValueError, match="invalid_execution_id"):
        _commit(store, execution_id=HostileString("execution-1"))
    assert len(store) == 0


def test_state_store_rejects_derived_state_contract():
    class DerivedState(NORYXState):
        pass

    store = StateStore()
    state = DerivedState(input_digest="a" * 64)
    with pytest.raises(TypeError, match="state_required"):
        _commit(store, state)
    assert len(store) == 0


def test_state_store_rejects_unrepresentably_large_confidence():
    store = StateStore()
    with pytest.raises(ValueError, match="invalid_confidence"):
        _commit(store, confidence=10 ** 1000)
    assert len(store) == 0


def test_state_store_accepts_canonical_commit_after_validation():
    store = StateStore()
    commit = _commit(store)
    assert commit.sequence == 1
    assert commit.state.status == "committed"
    assert store.get("execution-1") == commit


def test_state_store_rejects_hostile_nested_containers_without_mutation():
    class HostileList(list):
        def __deepcopy__(self, memo):
            raise AssertionError("hostile deepcopy must not execute")

    class HostileDict(dict):
        def items(self):
            raise AssertionError("hostile items must not execute")

    store = StateStore()
    state = NORYXState(input_digest="a" * 64, confidence=0.5)
    state.verification_results = HostileList([{"valid": True}])
    with pytest.raises(ValueError, match="invalid_state_payload"):
        _commit(store, state)
    assert len(store) == 0

    state = NORYXState(input_digest="a" * 64, confidence=0.5)
    state.memory = [{"nested": HostileDict({"value": "x"})}]
    with pytest.raises(ValueError, match="invalid_state_payload"):
        _commit(store, state)
    assert len(store) == 0


def test_state_store_rejects_non_json_nested_values_and_cycles():
    store = StateStore()
    state = NORYXState(input_digest="a" * 64, confidence=0.5)
    state.memory = [{"value": object()}]
    with pytest.raises(ValueError, match="invalid_state_payload"):
        _commit(store, state)
    assert len(store) == 0

    state = NORYXState(input_digest="a" * 64, confidence=0.5)
    cyclic = []
    cyclic.append(cyclic)
    state.verification_results = [{"cycle": cyclic}]
    with pytest.raises(ValueError, match="invalid_state_payload"):
        _commit(store, state)
    assert len(store) == 0


def test_state_store_rejects_invalid_unicode_and_oversized_json_scalars():
    store = StateStore()
    state = NORYXState(input_digest="a" * 64, confidence=0.5)
    state.context = ["invalid-" + chr(0xD800)]
    with pytest.raises(ValueError, match="invalid_state_payload"):
        _commit(store, state)
    assert len(store) == 0

    state = NORYXState(input_digest="a" * 64, confidence=0.5)
    state.memory = [{"value": 2 ** 80}]
    with pytest.raises(ValueError, match="invalid_state_payload"):
        _commit(store, state)
    assert len(store) == 0


def test_state_store_rejects_aggregate_json_node_budget_without_mutation():
    store = StateStore()
    state = NORYXState(input_digest="a" * 64, confidence=0.5)
    state.memory = [{"values": [True] * StateStore.MAX_STATE_PAYLOAD_NODES}]
    with pytest.raises(ValueError, match="invalid_state_payload"):
        _commit(store, state)
    assert len(store) == 0


def test_state_store_rejects_aggregate_json_byte_budget_without_mutation():
    store = StateStore()
    state = NORYXState(input_digest="a" * 64, confidence=0.5)
    state.context = ["x" * 900_000 for _ in range(5)]
    with pytest.raises(ValueError, match="invalid_state_payload"):
        _commit(store, state)
    assert len(store) == 0


def test_state_store_accepts_payload_at_aggregate_limits():
    store = StateStore()
    state = NORYXState(input_digest="a" * 64, confidence=0.5)
    state.context = ["x" * 100]
    _commit(store, state)
    assert len(store) == 1


def test_state_store_preflights_oversized_top_level_list_before_item_validation():
    store = StateStore()
    state = NORYXState(input_digest="a" * 64, confidence=0.5)
    state.context = ["x"] * (StateStore.MAX_STATE_PAYLOAD_NODES + 1)
    with pytest.raises(ValueError, match="invalid_state_payload"):
        _commit(store, state)
    assert len(store) == 0


def test_state_store_preflights_oversized_nested_containers():
    store = StateStore()
    state = NORYXState(input_digest="a" * 64, confidence=0.5)
    state.memory = [{"items": [None] * (StateStore.MAX_STATE_PAYLOAD_NODES + 1)}]
    with pytest.raises(ValueError, match="invalid_state_payload"):
        _commit(store, state)
    assert len(store) == 0


def test_state_store_rejects_single_string_over_budget_before_encoding():
    store = StateStore()
    state = NORYXState(input_digest="a" * 64, confidence=0.5)
    state.final_answer = "x" * (StateStore.MAX_STATE_PAYLOAD_BYTES + 1)
    with pytest.raises(ValueError, match="invalid_state_payload"):
        _commit(store, state)
    assert len(store) == 0
