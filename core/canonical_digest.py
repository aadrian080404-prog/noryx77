"""Deterministic, fail-closed JSON encoding for NORYX7 evidence digests.

This is a Python-runtime canonicalization contract, not an RFC 8785 claim.
Only JSON primitives and exact built-in containers are accepted; arbitrary
objects are never coerced with repr(), str(), or custom serialization hooks.
"""
from __future__ import annotations

import hashlib
import json
import math
from typing import Any


_MAX_INTEGER = (1 << 63) - 1
_MIN_INTEGER = -(1 << 63)


def _validate_json_value(value: Any, *, path: str = "$") -> None:
    value_type = type(value)

    if value is None or value_type is bool:
        return
    if value_type is str:
        try:
            value.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise ValueError(f"canonical_string_invalid_utf8:{path}") from exc
        return
    if value_type is int:
        if not _MIN_INTEGER <= value <= _MAX_INTEGER:
            raise ValueError(f"canonical_integer_out_of_range:{path}")
        return
    if value_type is float:
        if not math.isfinite(value):
            raise ValueError(f"canonical_float_not_finite:{path}")
        return
    if value_type is list or value_type is tuple:
        for index, item in enumerate(value):
            _validate_json_value(item, path=f"{path}[{index}]")
        return
    if value_type is dict:
        for key, item in value.items():
            if type(key) is not str:
                raise ValueError(f"canonical_object_key_not_string:{path}")
            _validate_json_value(key, path=f"{path}.<key>")
            _validate_json_value(item, path=f"{path}.{key}")
        return
    raise ValueError(f"canonical_type_unsupported:{path}:{value_type.__name__}")


def canonical_json_bytes(value: Any) -> bytes:
    """Encode supported values deterministically or reject them.

    Dict keys are sorted, whitespace is removed, UTF-8 is used directly, and
    NaN/Infinity are forbidden. Tuples are encoded as JSON arrays. The accepted
    type set is intentionally narrow to avoid unstable object representations.
    """
    _validate_json_value(value)
    try:
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeEncodeError) as exc:
        raise ValueError("canonical_json_encoding_failed") from exc


def canonical_sha256(value: Any) -> str:
    """Return the lowercase SHA-256 digest of the canonical JSON bytes."""
    return hashlib.sha256(canonical_json_bytes(value)).hexdigest()
