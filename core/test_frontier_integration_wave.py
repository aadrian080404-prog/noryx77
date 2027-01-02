import unittest
from unittest.mock import patch

from core.contracts import TaskSpec
from core.hypersynth_runtime import HypersynthRuntime
from core.llm.agent import LLMBackedAgent
from core.verification import VerificationEngine
from core.router import ResourceRouter


class FakeModel:
    name = "frontier-test-model"
    capabilities = frozenset({"text", "reasoning", "chat"})
    cost_per_call = 0.0
    expected_latency_ms = 1.0

    def generate(self, prompt, *, tools=()):
        return "verified frontier response"


class FrontierIntegrationWaveTests(unittest.TestCase):
    def test_capability_registry_contains_frontier_surface(self):
        runtime = HypersynthRuntime()
        names = runtime.tool_executor.capabilities.names()
        for name in ("web_research", "chess_analyze", "payments", "flights", "insurance"):
            self.assertIn(name, names)

    def test_web_capability_rejects_cleartext(self):
        runtime = HypersynthRuntime()
        handler = runtime.tool_executor.capabilities._handler_for_dispatch("web_research")
        with self.assertRaises(ValueError):
            handler("http://example.com", {})

    def test_web_capability_fails_closed_without_egress_controlled_transport(self):
        from core.frontier_capabilities import CapabilityUnavailable

        runtime = HypersynthRuntime()
        handler = runtime.tool_executor.capabilities._handler_for_dispatch("web_research")
        with self.assertRaisesRegex(
            CapabilityUnavailable,
            "egress_controlled_research_transport_required",
        ):
            handler("https://example.com", {})

    def test_external_providers_fail_closed(self):
        runtime = HypersynthRuntime()
        for name in ("payments", "flights", "insurance"):
            handler = runtime.tool_executor.capabilities._handler_for_dispatch(name)
            with self.assertRaises(RuntimeError):
                handler("operation", {})

    def test_configured_external_providers_fail_closed_without_controlled_transport(self):
        from core.frontier_capabilities import CapabilityUnavailable

        runtime = HypersynthRuntime()
        configurations = {
            "payments": ("NORYX7_PAYMENTS_ENDPOINT", "NORYX7_PAYMENTS_TOKEN"),
            "flights": ("NORYX7_FLIGHTS_ENDPOINT", "NORYX7_FLIGHTS_TOKEN"),
            "insurance": ("NORYX7_INSURANCE_ENDPOINT", "NORYX7_INSURANCE_TOKEN"),
        }
        for name, (endpoint_key, token_key) in configurations.items():
            handler = runtime.tool_executor.capabilities._handler_for_dispatch(name)
            with patch.dict(
                "os.environ",
                {endpoint_key: "https://provider.example/api", token_key: "test-token"},
            ):
                with self.subTest(provider=name):
                    with self.assertRaisesRegex(
                        CapabilityUnavailable,
                        f"{name}_egress_controlled_transport_required",
                    ):
                        handler("operation", {"execution_id": "exec-controlled-egress"})

    def test_primary_identity_metadata(self):
        from core.identity import AgentIdentityAuthority
        identity, _ = AgentIdentityAuthority.generate("noryx7-llm")
        agent = LLMBackedAgent(FakeModel(), verifier=VerificationEngine(), identity=identity)
        description = agent.describe()
        self.assertEqual(description["agent_id"], "noryx7-llm")
        self.assertEqual(description["creator"], "Adrian Aristodemo")
        self.assertIn("web_research", description["capabilities"])


if __name__ == "__main__":
    unittest.main()
