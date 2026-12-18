import hashlib

from core.secure_boot import SecureBootChain, TrustAnchor


def _chain():
    stages = (
        ("firmware", hashlib.sha256(b"firmware").hexdigest()),
        ("bootloader", hashlib.sha256(b"bootloader").hexdigest()),
        ("kernel", hashlib.sha256(b"kernel").hexdigest()),
    )
    anchor_digest = SecureBootChain.chain_digest("platform-root", stages)
    return stages, anchor_digest


def test_secure_boot_chain_requires_all_ordered_stages_and_trusted_anchor():
    stages, anchor_digest = _chain()
    chain = SecureBootChain(
        TrustAnchor("platform-root", anchor_digest),
        required_stages=tuple(stage for stage, _ in stages),
    )
    for stage, digest in stages:
        assert chain.verify_stage(stage, digest, digest) is True
    assert chain.admit(anchor_digest) is True


def test_secure_boot_chain_rejects_missing_or_reordered_stage():
    stages, anchor_digest = _chain()
    chain = SecureBootChain(
        TrustAnchor("platform-root", anchor_digest),
        required_stages=tuple(stage for stage, _ in stages),
    )
    assert chain.verify_stage("bootloader", stages[1][1], stages[1][1]) is False
    assert chain.admit(anchor_digest) is False


def test_secure_boot_chain_rejects_artifact_substitution_and_anchor_mismatch():
    stages, anchor_digest = _chain()
    chain = SecureBootChain(
        TrustAnchor("platform-root", anchor_digest),
        required_stages=tuple(stage for stage, _ in stages),
    )
    assert chain.verify_stage(stages[0][0], hashlib.sha256(b"tampered").hexdigest(), stages[0][1]) is False
    for stage, digest in stages:
        assert chain.verify_stage(stage, digest, digest) is True
    assert chain.admit("0" * 64) is False
    wrong_anchor = SecureBootChain(
        TrustAnchor("platform-root", "f" * 64),
        required_stages=tuple(stage for stage, _ in stages),
    )
    for stage, digest in stages:
        assert wrong_anchor.verify_stage(stage, digest, digest) is True
    assert wrong_anchor.admit(anchor_digest) is False


def test_secure_boot_chain_rejects_extra_stage_after_complete_chain():
    stages, anchor_digest = _chain()
    chain = SecureBootChain(
        TrustAnchor("platform-root", anchor_digest),
        required_stages=tuple(stage for stage, _ in stages),
    )
    for stage, digest in stages:
        assert chain.verify_stage(stage, digest, digest) is True
    assert chain.verify_stage("extra", hashlib.sha256(b"extra").hexdigest(), hashlib.sha256(b"extra").hexdigest()) is False
    assert chain.admit(anchor_digest) is True
