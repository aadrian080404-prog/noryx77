import unittest

from .egress import EgressPolicy, EgressRequest

class EgressTests(unittest.TestCase):
    def test_default_deny_and_explicit_allow(self):
        policy = EgressPolicy()
        request = EgressRequest("agent", "Example.COM.", 443)
        policy.allow("agent", "example.com", 443)
        self.assertFalse(policy.authorize(request, now=10))
        policy.open_network_lease("lease-1", expires_at=20)
        self.assertTrue(policy.authorize(request, now=10))

    def test_protocol_and_port_are_bound(self):
        policy = EgressPolicy()
        policy.allow("agent", "example.com", 443, "tcp")
        policy.open_network_lease("lease-1", expires_at=20)
        self.assertTrue(policy.authorize(EgressRequest("agent", "example.com", 443, "tcp"), now=10))
        self.assertFalse(policy.authorize(EgressRequest("agent", "example.com", 443, "udp"), now=10))
        self.assertFalse(policy.authorize(EgressRequest("agent", "example.com", 80, "tcp"), now=10))

    def test_ip_addresses_are_canonicalized(self):
        policy = EgressPolicy()
        policy.allow("agent", "2001:0db8:0:0:0:0:0:1", 443)
        policy.open_network_lease("lease-1", expires_at=20)
        self.assertTrue(policy.authorize(EgressRequest("agent", "2001:db8::1", 443), now=10))

    def test_capacity_is_bounded(self):
        policy = EgressPolicy(max_rules=1)
        policy.allow("agent", "example.com", 443)
        with self.assertRaises(OverflowError):
            policy.allow("agent", "example.net", 443)

    def test_revocation_is_immediate(self):
        policy = EgressPolicy()
        policy.allow("agent", "example.com", 443)
        policy.open_network_lease("lease-1", expires_at=20)
        policy.revoke("agent", "example.com", 443)
        self.assertFalse(policy.authorize(EgressRequest("agent", "example.com", 443), now=10))

if __name__ == "__main__":
    unittest.main()


    def test_network_lease_expires_and_can_be_closed_immediately(self):
        policy = EgressPolicy()
        request = EgressRequest("agent", "example.com", 443)
        policy.allow("agent", "example.com", 443)
        self.assertFalse(policy.authorize(request, now=10))
        policy.open_network_lease("short-lease", expires_at=20)
        self.assertTrue(policy.authorize(request, now=20))
        self.assertFalse(policy.authorize(request, now=21))
        policy.open_network_lease("renewed-lease", expires_at=40)
        self.assertTrue(policy.authorize(request, now=30))
        policy.close_network_lease()
        self.assertFalse(policy.authorize(request, now=30))

    def test_network_lease_requires_valid_expiry_and_identity(self):
        policy = EgressPolicy()
        with self.assertRaises(ValueError):
            policy.open_network_lease("", expires_at=10)
        with self.assertRaises(ValueError):
            policy.open_network_lease("lease", expires_at=True)
