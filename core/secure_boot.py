"""Measured-artifact chain commitment for the NORYX7 boot admission boundary.

This module verifies a precommitted software measurement chain. It does not
perform firmware measurement, TPM attestation, verified boot or OS enforcement;
those require a trusted platform adapter to supply the measured system digest.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import hmac
import json
from typing import Callable

DEFAULT_REQUIRED_STAGES = (
    "firmware",
    "bootloader",
    "kernel",
    "initramfs",
    "noryx7-runtime",
)


@dataclass(frozen=True)
class TrustAnchor:
    anchor_id: str
    digest: str

    def __post_init__(self) -> None:
        if (
            type(self.anchor_id) is not str
            or not self.anchor_id.strip()
            or len(self.anchor_id.encode("utf-8")) > 256
        ):
            raise ValueError("invalid_trust_anchor_id")
        if (
            type(self.digest) is not str
            or len(self.digest) != 64
            or any(char not in "0123456789abcdef" for char in self.digest)
        ):
            raise ValueError("invalid_trust_anchor_digest")


class SecureBootChain:
    """Fail-closed verifier for an ordered chain committed by a trusted anchor.

    The anchor digest must be provisioned by an external trusted authority.
    The final system digest must come from a trusted platform measurement
    adapter, never from an untrusted request or application-provided string.
    """

    def __init__(
        self,
        anchor: TrustAnchor,
        *,
        required_stages: tuple[str, ...] = DEFAULT_REQUIRED_STAGES,
        system_measurement: Callable[[], str] | None = None,
    ) -> None:
        if type(anchor) is not TrustAnchor:
            raise TypeError("trust_anchor_required")
        if (
            type(required_stages) is not tuple
            or not required_stages
            or len(required_stages) > 32
            or any(
                type(stage) is not str
                or not stage.strip()
                or len(stage.encode("utf-8")) > 128
                for stage in required_stages
            )
            or len(set(required_stages)) != len(required_stages)
        ):
            raise ValueError("invalid_required_boot_stages")
        if system_measurement is not None and not callable(system_measurement):
            raise TypeError("system_measurement_provider_required")
        self.anchor = anchor
        self.required_stages = required_stages
        # Bind the measurement source at trusted composition time; never accept
        # the final digest from an execution/request caller.
        self._system_measurement = system_measurement
        self._verified: list[tuple[str, str]] = []

    @staticmethod
    def chain_digest(
        anchor_id: str,
        stages: tuple[tuple[str, str], ...],
    ) -> str:
        if type(anchor_id) is not str or not anchor_id.strip():
            raise ValueError("invalid_trust_anchor_id")
        if type(stages) is not tuple or not stages or len(stages) > 32:
            raise ValueError("invalid_boot_stage_chain")
        normalized = []
        for stage, digest in stages:
            if (
                type(stage) is not str
                or not stage.strip()
                or len(stage.encode("utf-8")) > 128
                or type(digest) is not str
                or len(digest) != 64
                or any(char not in "0123456789abcdef" for char in digest)
            ):
                raise ValueError("invalid_boot_stage_measurement")
            normalized.append((stage, digest))
        if len({stage for stage, _ in normalized}) != len(normalized):
            raise ValueError("duplicate_boot_stage")
        payload = json.dumps(
            {
                "domain": "noryx7/secure-boot-chain/v2",
                "anchor_id": anchor_id,
                "stages": normalized,
            },
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()

    def verify_stage(self, stage: str, artifact: bytes, expected_digest: str) -> bool:
        if len(self._verified) >= len(self.required_stages):
            return False
        expected_stage = self.required_stages[len(self._verified)]
        if type(stage) is not str or stage != expected_stage:
            return False
        if (
            type(artifact) is not bytes
            or not artifact
            or type(expected_digest) is not str
            or len(expected_digest) != 64
            or any(char not in "0123456789abcdef" for char in expected_digest)
        ):
            return False
        artifact_digest = hashlib.sha256(artifact).hexdigest()
        if not hmac.compare_digest(artifact_digest, expected_digest):
            return False
        self._verified.append((stage, artifact_digest))
        return True

    def admit(self) -> bool:
        if self._system_measurement is None or len(self._verified) != len(self.required_stages):
            return False
        if tuple(stage for stage, _ in self._verified) != self.required_stages:
            return False
        try:
            system_digest = self._system_measurement()
        except Exception:
            return False
        if (
            type(system_digest) is not str
            or len(system_digest) != 64
            or any(char not in "0123456789abcdef" for char in system_digest)
        ):
            return False
        measured_chain = self.chain_digest(self.anchor.anchor_id, tuple(self._verified))
        return (
            hmac.compare_digest(measured_chain, self.anchor.digest)
            and hmac.compare_digest(system_digest, measured_chain)
        )
