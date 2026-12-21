import pytest

from core.agent_runtime import AgentRuntime
from core.identity import AgentIdentity


class Agent:
    def __init__(self):
        self.identity = AgentIdentity("agent-1", b"\x01" * 32)
        self.role = "worker"
        self.creator = "test"
        self.purpose = "bounded execution"
        self.capabilities = ("local.read",)


class Router:
    def __init__(self):
        self.agent = Agent()

    def available(self):
        return ("agent-1",)

    def get(self, agent_id):
        if agent_id != "agent-1":
            raise KeyError(agent_id)
        return self.agent


class IdentityRegistry:
    def __init__(self):
        self.trusted = True

    def is_trusted(self, identity):
        return self.trusted


def test_require_online_rechecks_revocation_after_cached_heartbeat():
    router = Router()
    registry = IdentityRegistry()
    runtime = AgentRuntime(router, registry, clock=lambda: 10)

    assert runtime.start()[0].state == "ONLINE"
    registry.trusted = False

    with pytest.raises(RuntimeError, match="agent_identity_not_trusted"):
        runtime.require_online("agent-1")

    assert runtime.status()[0].state == "UNTRUSTED"
    assert runtime.online is False


def test_require_online_requires_exact_boolean_trust_result():
    router = Router()

    class NonBooleanRegistry:
        def is_trusted(self, identity):
            return 1

    runtime = AgentRuntime(router, NonBooleanRegistry(), clock=lambda: 10)
    assert runtime.start()[0].state == "UNTRUSTED"
    with pytest.raises(RuntimeError, match="agent_offline"):
        runtime.require_online("agent-1")


def test_require_online_fails_closed_on_invalid_clock():
    router = Router()
    registry = IdentityRegistry()
    clock_values = iter((10, float("nan")))
    runtime = AgentRuntime(router, registry, clock=lambda: next(clock_values))
    assert runtime.start()[0].state == "ONLINE"

    with pytest.raises(RuntimeError, match="agent_runtime_clock_invalid"):
        runtime.require_online("agent-1")

    assert runtime.status()[0].state == "UNTRUSTED"
    assert runtime.online is False



def test_agent_runtime_heartbeat_marks_agent_untrusted_when_registry_raises():
    router = Router()
    registry = IdentityRegistry()
    runtime = AgentRuntime(router, registry, clock=lambda: 10)
    runtime.start()
    registry.is_trusted = lambda identity: (_ for _ in ()).throw(RuntimeError("registry unavailable"))

    statuses = runtime.heartbeat()

    assert statuses[0].state == "UNTRUSTED"
    assert runtime.online is False
    with pytest.raises(RuntimeError, match="agent_offline"):
        runtime.require_online("agent-1")



def test_agent_runtime_start_rejects_invalid_clock():
    runtime = AgentRuntime(Router(), IdentityRegistry(), clock=lambda: float("nan"))

    with pytest.raises(RuntimeError, match="agent_runtime_clock_invalid"):
        runtime.start()

    assert runtime.online is False
    assert runtime.status() == ()


def test_agent_runtime_heartbeat_marks_all_agents_untrusted_on_invalid_clock():
    clock_values = iter((10, float("inf")))
    runtime = AgentRuntime(Router(), IdentityRegistry(), clock=lambda: next(clock_values))
    assert runtime.start()[0].state == "ONLINE"

    with pytest.raises(RuntimeError, match="agent_runtime_clock_invalid"):
        runtime.heartbeat()

    assert runtime.status()[0].state == "UNTRUSTED"
    assert runtime.online is False



def test_agent_runtime_heartbeat_marks_agent_untrusted_when_router_lookup_raises():
    router = Router()
    runtime = AgentRuntime(router, IdentityRegistry(), clock=lambda: 10)
    assert runtime.start()[0].state == "ONLINE"
    router.get = lambda agent_id: (_ for _ in ()).throw(RuntimeError("router unavailable"))

    statuses = runtime.heartbeat()

    assert statuses[0].state == "UNTRUSTED"
    assert runtime.online is False


def test_agent_runtime_start_fails_closed_when_router_inventory_raises():
    router = Router()
    runtime = AgentRuntime(router, IdentityRegistry(), clock=lambda: 10)
    assert runtime.start()[0].state == "ONLINE"
    router.available = lambda: (_ for _ in ()).throw(RuntimeError("router unavailable"))

    with pytest.raises(RuntimeError, match="agent_router_unavailable"):
        runtime.start()

    assert runtime.online is False
    assert runtime.status()[0].state == "UNTRUSTED"



def test_agent_runtime_start_marks_agent_untrusted_when_metadata_property_raises():
    router = Router()
    runtime = AgentRuntime(router, IdentityRegistry(), clock=lambda: 10)
    assert runtime.start()[0].state == "ONLINE"

    class BrokenMetadataAgent:
        identity = object()
        creator = "test"
        purpose = "bounded execution"
        capabilities = ("local.read",)

        @property
        def role(self):
            raise RuntimeError("metadata unavailable")

    router.agent = BrokenMetadataAgent()
    statuses = runtime.start()

    assert statuses[0].state == "UNTRUSTED"
    assert runtime.online is False


def test_agent_runtime_start_rejects_malformed_router_inventory():
    router = Router()
    runtime = AgentRuntime(router, IdentityRegistry(), clock=lambda: 10)
    assert runtime.start()[0].state == "ONLINE"
    router.available = lambda: ["agent-1"]

    with pytest.raises(RuntimeError, match="agent_router_unavailable"):
        runtime.start()

    assert runtime.online is False
    assert runtime.status()[0].state == "UNTRUSTED"



def test_agent_runtime_start_marks_cached_agents_untrusted_when_clock_integer_overflows_float():
    clock_values = iter((10, 10 ** 10000))
    runtime = AgentRuntime(Router(), IdentityRegistry(), clock=lambda: next(clock_values))
    assert runtime.start()[0].state == "ONLINE"

    with pytest.raises(RuntimeError, match="agent_runtime_clock_invalid"):
        runtime.start()

    assert runtime.status()[0].state == "UNTRUSTED"
    assert runtime.online is False


def test_agent_runtime_rejects_trusted_identity_bound_to_another_router_id():
    router = Router()
    runtime = AgentRuntime(router, IdentityRegistry(), clock=lambda: 10)
    assert runtime.start()[0].state == "ONLINE"

    router.agent.identity = AgentIdentity("agent-2", b"\\x02" * 32)

    with pytest.raises(RuntimeError, match="agent_identity_not_trusted"):
        runtime.require_online("agent-1")

    assert runtime.status()[0].state == "UNTRUSTED"
    assert runtime.start()[0].state == "UNTRUSTED"
    assert runtime.online is False
