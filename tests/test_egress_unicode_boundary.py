import pytest

from core.egress import EgressPolicy, EgressRequest


def test_request_rejects_component_with_unencodable_unicode():
    with pytest.raises(ValueError, match="invalid_component"):
        EgressRequest("component\ud800", "example.com", 443)


def test_request_rejects_host_with_unencodable_unicode():
    with pytest.raises(ValueError, match="invalid_host"):
        EgressRequest("component", "bad\ud800.example", 443)


def test_canonical_host_rejects_unencodable_unicode():
    with pytest.raises(ValueError, match="invalid_host"):
        EgressPolicy._canonical_host("bad\ud800.example")


def test_network_lease_rejects_unencodable_identifier_without_mutation():
    policy = EgressPolicy()
    try:
        with pytest.raises(ValueError, match="invalid_network_lease_id"):
            policy.open_network_lease("lease\ud800", expires_at=100)
        assert policy.network_lease_id is None
    finally:
        policy.close()
