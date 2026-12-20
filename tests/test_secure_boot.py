import hashlib

import pytest

from core.secure_boot import SecureBootChain, TrustAnchor


def _chain():
    artifacts = (
        ("firmware", b"firmware"),
        ("bootloader", b"bootloader"),
        ("kernel", b"kernel"),
    )
    stages = tuple((stage, hashlib.sha256(artifact).hexdigest()) for stage, artifact in artifacts)
    anchor_digest = SecureBootChain.chain_digest("platform-root", stages)
    return artifacts, stages, anchor_digest


def test_secure_boot_chain_requires_all_ordered_stages_and_trusted_anchor():
    artifacts, stages, anchor_digest = _chain()
    chain = SecureBootChain(
        TrustAnchor("platform-root", anchor_digest),
        required_stages=tuple(stage for stage, _ in stages),
        system_measurement=lambda: anchor_digest,
    )
    for (stage, artifact), (_, digest) in zip(artifacts, stages):
        assert chain.verify_stage(stage, artifact, digest) is True
    assert chain.admit() is True
    with pytest.raises(TypeError):
        chain.admit(anchor_digest)


def test_secure_boot_chain_rejects_missing_or_reordered_stage():
    artifacts, stages, anchor_digest = _chain()
    chain = SecureBootChain(
        TrustAnchor("platform-root", anchor_digest),
        required_stages=tuple(stage for stage, _ in stages),
        system_measurement=lambda: anchor_digest,
    )
    assert chain.verify_stage("bootloader", artifacts[1][1], stages[1][1]) is False
    assert chain.admit() is False


def test_secure_boot_chain_rejects_artifact_substitution_and_anchor_mismatch():
    artifacts, stages, anchor_digest = _chain()
    chain = SecureBootChain(
        TrustAnchor("platform-root", anchor_digest),
        required_stages=tuple(stage for stage, _ in stages),
        system_measurement=lambda: anchor_digest,
    )
    assert chain.verify_stage(stages[0][0], b"tampered", stages[0][1]) is False
    for (stage, artifact), (_, digest) in zip(artifacts, stages):
        assert chain.verify_stage(stage, artifact, digest) is True
    assert chain.admit() is False
    wrong_anchor = SecureBootChain(
        TrustAnchor("platform-root", "f" * 64),
        required_stages=tuple(stage for stage, _ in stages),
        system_measurement=lambda: anchor_digest,
    )
    for (stage, artifact), (_, digest) in zip(artifacts, stages):
        assert wrong_anchor.verify_stage(stage, artifact, digest) is True
    assert wrong_anchor.admit() is False


def test_secure_boot_chain_rejects_extra_stage_after_complete_chain():
    artifacts, stages, anchor_digest = _chain()
    chain = SecureBootChain(
        TrustAnchor("platform-root", anchor_digest),
        required_stages=tuple(stage for stage, _ in stages),
        system_measurement=lambda: anchor_digest,
    )
    for (stage, artifact), (_, digest) in zip(artifacts, stages):
        assert chain.verify_stage(stage, artifact, digest) is True
    extra = b"extra"
    assert chain.verify_stage("extra", extra, hashlib.sha256(extra).hexdigest()) is False
    assert chain.admit() is True
