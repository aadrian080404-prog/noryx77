import base64
import json
import threading
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from gateway.principal_proof import (
    PrincipalKeyRecord,
    PrincipalKeyRegistry,
    PrincipalProofAuthority,
)
from gateway.runtime_adapter import RuntimeAdapter
from gateway.server import NoryxGateway
from core.crypto import AuthenticatedCipher, InMemoryKeyProvider
from core.operational_runtime import OperationalNORYXRuntime
from core.skill_qualification import SkillQualificationRegistry
from core.recovery import RecoveryController
from noryx7_runtime.model_fabric import ModelFabric


class _ProtectedProfileModel:
    name = "protected-profile-integration"
    capabilities = frozenset({"text"})
    cost_per_call = 0.0
    expected_latency_ms = 1

    def generate(self, prompt, *, tools=()):
        return "APPROVE: bounded integration-test response."


def test_authenticated_gateway_protected_runtime_never_commits_uncommitted_output(tmp_path):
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

    recovery = RecoveryController(
        sqlite_path=str(tmp_path / "protected-recovery.sqlite3"),
    )
    runtime = OperationalNORYXRuntime(
        recovery_controller=recovery,
        model_fabric=ModelFabric(
            [_ProtectedProfileModel()],
            runtime_id="protected-gateway-integration",
        ),
        qualification_registry=qualification,
        state_journal_path=str(tmp_path / "protected-state.sqlite3"),
        state_journal_cipher=AuthenticatedCipher(
            InMemoryKeyProvider({"protected-state-key": b"s" * 32})
        ),
        state_journal_key_id="protected-state-key",
        memory_store_path=str(tmp_path / "protected-memory.sqlite3"),
        memory_store_cipher=AuthenticatedCipher(
            InMemoryKeyProvider({"protected-memory-key": b"m" * 32})
        ),
        memory_store_key_id="protected-memory-key",
        require_persistent_memory=True,
        independent_verifier=lambda task, assessments: None,
        require_worker_envelope=True,
    )
    proof_path = str(tmp_path / "principal-proof.sqlite3")
    key_registry = PrincipalKeyRegistry(sqlite_path=proof_path)
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    key_registry.register(PrincipalKeyRecord(
        "user:integration", "device-key", 1, public_key, "integration-enrollment",
    ))
    authority = PrincipalProofAuthority(
        key_registry,
        audience="noryx7-gateway",
        sqlite_path=proof_path,
    )
    server = None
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

        captured = {}
        original_run = runtime.run_hypersynth

        def capture_runtime_result(task, *args, **kwargs):
            captured["user_principal"] = kwargs.get("authenticated_user_principal")
            captured["session_client_id"] = kwargs.get("session_client_id")
            captured["result"] = original_run(task, *args, **kwargs)
            return captured["result"]

        runtime.run_hypersynth = capture_runtime_result
        server = ThreadingHTTPServer(("127.0.0.1", 0), gateway.handler_class())
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base_url = f"http://127.0.0.1:{server.server_port}"

        session_body = json.dumps(
            {"client_id": "browser-integration"}, separators=(",", ":"),
        ).encode("utf-8")
        challenge_body = json.dumps({
            "key_id": "device-key",
            "key_version": 1,
            "session_body_b64": base64.b64encode(session_body).decode("ascii"),
        }, separators=(",", ":")).encode("utf-8")
        challenge_request = Request(
            base_url + "/v1/session/challenge",
            data=challenge_body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(challenge_request) as response:
            challenge = json.loads(response.read().decode("utf-8"))

        statement = base64.b64decode(challenge["statement_b64"], validate=True)
        signature = base64.urlsafe_b64encode(private_key.sign(statement)).decode("ascii").rstrip("=")
        session_request = Request(
            base_url + "/v1/session",
            data=session_body,
            headers={
                "Content-Type": "application/json",
                "X-NORYX7-Challenge-ID": challenge["challenge_id"],
                "X-NORYX7-Signature": signature,
            },
            method="POST",
        )
        with urlopen(session_request) as response:
            session = json.loads(response.read().decode("utf-8"))

        assert session["status"] == "session_issued"
        assert session["identity_kind"] == "authenticated_user_principal"

        # The HTTP boundary must preserve the single-use challenge contract,
        # not merely rely on unit coverage of PrincipalProofAuthority.
        replay_request = Request(
            base_url + "/v1/session",
            data=session_body,
            headers={
                "Content-Type": "application/json",
                "X-NORYX7-Challenge-ID": challenge["challenge_id"],
                "X-NORYX7-Signature": signature,
            },
            method="POST",
        )
        with pytest.raises(HTTPError) as replay:
            urlopen(replay_request)
        # The proof authority raises PermissionError for a consumed
        # challenge; the HTTP gateway deliberately maps that to 403.
        assert replay.value.code == 403
        replay_payload = json.loads(replay.value.read().decode("utf-8"))
        assert replay_payload["reason"] == "principal_challenge_unknown_or_replayed"

        execute_request = Request(
            base_url + "/v1/execute",
            data=json.dumps({
                "input": "Return the bounded integration verification response.",
                "execution_id": "protected-runtime-integration-execution",
            }, separators=(",", ":")).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + session["session_token"],
            },
            method="POST",
        )
        with urlopen(execute_request) as response:
            execution = json.loads(response.read().decode("utf-8"))
        assert execution["status"] == "completed_uncommitted"
        assert execution["commit_state"] == "not_committed"
        assert execution["verification"] == {
            "stage": "runtime_result",
            "valid": True,
            "reason": "output_present",
        }

        principal = captured["user_principal"]
        assert principal.principal_id == "user:integration"
        assert principal.key_id == "device-key"
        assert principal.challenge_id == challenge["challenge_id"]
        assert principal.session_client_id == "browser-integration"
        assert captured["session_client_id"] == "browser-integration"
        assert captured["result"]["status"] == "completed_uncommitted"
        assert captured["result"]["state_commit"] is None
        assert captured["result"]["memory_persisted"] is False
    finally:
        if server is not None:
            server.shutdown()
            server.server_close()
        authority.close()
        runtime.close()
        recovery.close()
        qualification.close()
