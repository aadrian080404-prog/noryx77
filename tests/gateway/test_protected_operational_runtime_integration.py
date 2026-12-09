from gateway.principal_proof import PrincipalKeyRegistry, PrincipalProofAuthority
from core.contracts import AuthenticatedUserPrincipal
from gateway.runtime_adapter import RuntimeAdapter
from gateway.server import NoryxGateway
from core.operational_runtime import OperationalNORYXRuntime
from core.skill_qualification import SkillQualificationRegistry
from noryx7_runtime.model_fabric import ModelFabric


class _ProtectedProfileModel:
    name = "protected-profile-integration"
    capabilities = frozenset({"text"})
    cost_per_call = 0.0
    expected_latency_ms = 1

    def generate(self, prompt, *, tools=()):
        return "APPROVE: bounded integration-test response."


def test_authenticated_gateway_accepts_real_protected_operational_runtime(tmp_path):
    qualification = SkillQualificationRegistry(
        sqlite_path=str(tmp_path / "qualification.sqlite3"),
        authorize_approver=lambda actor, agent, skill, digest: actor == "independent-reviewer",
    )
    evidence_digest = "c" * 64
    for agent_id in OperationalNORYXRuntime.REQUIRED_AGENT_IDS:
        qualification.propose(
            agent_id, "browser_request", "1", proposer_id="qualification-bootstrap",
        )
        qualification.transition(
            agent_id, "browser_request", "1", expected_status="proposed",
            new_status="sandboxed", actor_id="sandbox-controller",
            evidence_digest=evidence_digest,
        )
        qualification.transition(
            agent_id, "browser_request", "1", expected_status="sandboxed",
            new_status="tested", actor_id="test-runner",
            evidence_digest=evidence_digest, tests_passed=True,
        )
        qualification.transition(
            agent_id, "browser_request", "1", expected_status="tested",
            new_status="approved", actor_id="independent-reviewer",
            evidence_digest=evidence_digest,
        )

    runtime = OperationalNORYXRuntime(
        model_fabric=ModelFabric(
            [_ProtectedProfileModel()],
            runtime_id="protected-gateway-integration",
        ),
        qualification_registry=qualification,
        require_worker_envelope=True,
    )
    proof_path = str(tmp_path / "principal-proof.sqlite3")
    key_registry = PrincipalKeyRegistry(sqlite_path=proof_path)
    authority = PrincipalProofAuthority(
        key_registry,
        audience="noryx7-gateway",
        sqlite_path=proof_path,
    )
    try:
        adapter = RuntimeAdapter(runtime)
        assert adapter.protected_profile_enabled is True
        assert runtime.hypersynth.kernel.require_worker_envelope is True
        assert (
            runtime.hypersynth.kernel.tool_executor.capabilities
            .metadata("agent_collaboration").effect_class == "pure"
        )
        assert runtime.runtime_principal_registry is not runtime.identity_registry

        gateway = NoryxGateway(
            runtime_adapter=adapter,
            bootstrap_token="bootstrap-test",
            signing_secret="signing-test",
            principal_proof_authority=authority,
        )
        assert gateway.principal_proof_authority is authority

        user_principal = AuthenticatedUserPrincipal(
            "user:integration", "device-key", 1, "challenge-integration",
            "noryx7-gateway", "browser-integration", "POST", "/v1/session",
            "a" * 64, 1, 2,
        )
        execution = adapter.execute(
            client_id="browser-integration",
            text="Return the bounded integration verification response.",
            execution_id="protected-runtime-integration-execution",
            user_principal=user_principal,
        )
        assert execution["status"] == "completed"
        assert execution["execution_id"] == "protected-runtime-integration-execution"
        assert execution["verification"]["stage"] == "runtime_result"
    finally:
        authority.close()
        runtime.close()
        qualification.close()
