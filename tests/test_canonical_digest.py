import hashlib
import math

import pytest

from core.canonical_digest import canonical_json_bytes, canonical_sha256


def test_canonical_json_sorts_nested_object_keys_and_removes_whitespace():
    value = {"z": 1, "nested": {"b": True, "a": "ok"}, "a": [3, None]}
    assert canonical_json_bytes(value) == b'{"a":[3,null],"nested":{"a":"ok","b":true},"z":1}'


def test_canonical_digest_is_sha256_of_canonical_bytes():
    value = {"task": "step-1", "execution": "exec-1"}
    assert canonical_sha256(value) == hashlib.sha256(canonical_json_bytes(value)).hexdigest()


def test_tuple_is_encoded_as_json_array():
    assert canonical_json_bytes(("a", 2, False)) == b'["a",2,false]'


def test_unicode_is_encoded_as_utf8_without_ascii_escaping():
    assert canonical_json_bytes({"label": "città"}) == '{"label":"città"}'.encode("utf-8")


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_floats_are_rejected(value):
    with pytest.raises(ValueError, match="canonical_float_not_finite"):
        canonical_json_bytes({"value": value})


@pytest.mark.parametrize("value", [1 << 63, -(1 << 63) - 1])
def test_integers_outside_signed_64_bit_range_are_rejected(value):
    with pytest.raises(ValueError, match="canonical_integer_out_of_range"):
        canonical_json_bytes(value)


def test_non_string_object_keys_are_rejected():
    with pytest.raises(ValueError, match="canonical_object_key_not_string"):
        canonical_json_bytes({1: "not-json-object-key"})


def test_arbitrary_objects_are_rejected_without_string_coercion():
    class Unstable:
        def __str__(self):
            raise AssertionError("must not call __str__")
        def __repr__(self):
            raise AssertionError("must not call __repr__")

    with pytest.raises(ValueError, match="canonical_type_unsupported"):
        canonical_json_bytes(Unstable())


def test_custom_container_subclasses_are_rejected():
    class CustomDict(dict):
        pass

    with pytest.raises(ValueError, match="canonical_type_unsupported"):
        canonical_json_bytes(CustomDict({"x": 1}))


def test_invalid_unicode_surrogates_are_rejected():
    with pytest.raises(ValueError, match="canonical_string_invalid_utf8"):
        canonical_json_bytes({"value": "\ud800"})
