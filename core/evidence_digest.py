"""Canonical evidence digests for existing NORYX7 runtime contracts.

These functions identify the exact context snapshot and action specification
presented to the worker. They do not authenticate the producer, authorize an
action, or prove that a qualification/route/provider reference is trusted.
"""
from __future__ import annotations

from .canonical_digest import canonical_sha256
from .context import ContextSnapshot
from .contracts import ActionSpec


def context_snapshot_digest(snapshot: ContextSnapshot) -> str:
    """Digest a ContextSnapshot or fail closed on unsupported context values."""
    if type(snapshot) is not ContextSnapshot:
        raise ValueError("context_snapshot_required")
    if type(snapshot.task_id) is not str or not snapshot.task_id.strip():
        raise ValueError("context_snapshot_task_id_required")
    if type(snapshot.values) is not dict:
        raise ValueError("context_snapshot_values_must_be_builtin_dict")
    if type(snapshot.source_ids) is not tuple:
        raise ValueError("context_snapshot_source_ids_must_be_tuple")
    if any(type(source_id) is not str or not source_id.strip() for source_id in snapshot.source_ids):
        raise ValueError("context_snapshot_source_id_invalid")
    if isinstance(snapshot.version, bool) or type(snapshot.version) is not int or snapshot.version < 1:
        raise ValueError("context_snapshot_version_invalid")

    return canonical_sha256({
        "schema": "noryx7.context-snapshot.v1",
        "task_id": snapshot.task_id,
        "values": snapshot.values,
        "source_ids": snapshot.source_ids,
        "version": snapshot.version,
    })


def action_spec_digest(action: ActionSpec) -> str:
    """Digest the complete action contract, including all parameters."""
    if type(action) is not ActionSpec:
        raise ValueError("action_spec_invalid")
    for field_name in ("action_id", "action_type", "target", "risk_class", "execution_id"):
        if type(getattr(action, field_name)) is not str:
            raise ValueError("action_spec_text_field_must_be_builtin_string")
    if type(action.requires_authorization) is not bool:
        raise ValueError("action_spec_authorization_flag_must_be_boolean")
    # ActionSpec permits any Mapping by contract. This digest boundary accepts
    # only a built-in dict to avoid executing arbitrary Mapping implementations.
    if type(action.parameters) is not dict:
        raise ValueError("action_spec_parameters_must_be_builtin_dict")
    if not action.is_well_formed():
        raise ValueError("action_spec_invalid")

    return canonical_sha256({
        "schema": "noryx7.action-spec.v1",
        "action_id": action.action_id,
        "action_type": action.action_type,
        "target": action.target,
        "parameters": action.parameters,
        "risk_class": action.risk_class,
        "requires_authorization": action.requires_authorization,
        "execution_id": action.execution_id,
    })
