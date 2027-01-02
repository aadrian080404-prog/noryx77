import unittest

from .actions import ActionGate, AuthorizationAuthority, AuthorizationGrant
from .contracts import ActionSpec
from .limits import RuntimeLimits
from .policy import PolicyEngine
from .security import SecurityBoundary
from .verification import VerificationEngine


class AuthorizationGrantTests(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        self.clock = lambda: self.now
        self.authority = AuthorizationAuthority(b"k" * 32, clock=self.clock)
        policy = PolicyEngine()
        security = SecurityBoundary(policy, VerificationEngine())
        self.gate = ActionGate(policy, security, RuntimeLimits(max_actions_per_task=4), self.authority)

    def _action(self, execution="exec-a", action_id="a", *, parameters=None, risk_class="normal"):
        return ActionSpec(
            action_id,
            "compute",
            target="local",
            parameters={} if parameters is None else parameters,
            risk_class=risk_class,
            requires_authorization=True,
            execution_id=execution,
        )

    def test_valid_grant_allows_exact_action_once(self):
        action = self._action()
        grant = self.authority.issue(action, "exec-a")
        first = self.gate.authorize(action, execution_id="exec-a", grant=grant)
        second = self.gate.authorize(action, execution_id="exec-a", grant=grant)
        self.assertTrue(first.allowed)
        self.assertFalse(second.allowed)
        self.assertEqual(second.verification.reason, "invalid_authorization_grant")

    def test_grant_cannot_cross_execution(self):
        action_a = self._action("exec-a")
        grant = self.authority.issue(action_a, "exec-a")
        action_b = self._action("exec-b")
        decision = self.gate.authorize(action_b, execution_id="exec-b", grant=grant)
        self.assertFalse(decision.allowed)

    def test_grant_cannot_cross_action_id(self):
        action = self._action(action_id="a")
        grant = self.authority.issue(action, "exec-a")
        altered = self._action(action_id="b")
        decision = self.gate.authorize(altered, execution_id="exec-a", grant=grant)
        self.assertFalse(decision.allowed)

    def test_grant_cannot_cross_action_target(self):
        action = self._action()
        grant = self.authority.issue(action, "exec-a")
        altered = ActionSpec("a", "compute", target="remote", requires_authorization=True, execution_id="exec-a")
        decision = self.gate.authorize(altered, execution_id="exec-a", grant=grant)
        self.assertFalse(decision.allowed)

    def test_grant_cannot_cross_parameters(self):
        action = self._action(parameters={"amount": 10, "target": "alice"})
        grant = self.authority.issue(action, "exec-a")
        altered = self._action(parameters={"amount": 1000, "target": "alice"})
        decision = self.gate.authorize(altered, execution_id="exec-a", grant=grant)
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.verification.reason, "invalid_authorization_grant")

    def test_grant_cannot_cross_risk_class(self):
        action = self._action(risk_class="normal")
        grant = self.authority.issue(action, "exec-a")
        altered = self._action(risk_class="sensitive")
        decision = self.gate.authorize(altered, execution_id="exec-a", grant=grant)
        self.assertFalse(decision.allowed)

    def test_noncanonical_action_parameters_cannot_receive_grant(self):
        action = self._action(parameters={"payload": object()})
        with self.assertRaises(ValueError):
            self.authority.issue(action, "exec-a")

    def test_valid_grant_allows_canonical_mapping_order(self):
        action = self._action(parameters={"b": 2, "a": 1})
        grant = self.authority.issue(action, "exec-a")
        equivalent = self._action(parameters={"a": 1, "b": 2})
        first = self.gate.authorize(equivalent, execution_id="exec-a", grant=grant)
        self.assertTrue(first.allowed)

    def test_expired_grant_is_denied(self):
        action = self._action()
        grant = self.authority.issue(action, "exec-a", ttl=1)
        self.now = 101.0
        decision = self.gate.authorize(action, execution_id="exec-a", grant=grant)
        self.assertFalse(decision.allowed)

    def test_tampered_signature_is_denied(self):
        action = self._action()
        grant = self.authority.issue(action, "exec-a")
        tampered = type(grant)(
            grant.action_id,
            grant.action_type,
            grant.target,
            grant.execution_id,
            grant.principal_id,
            grant.principal_key_fingerprint,
            grant.nonce,
            grant.expires_at,
            "00" * 32,
        )
        decision = self.gate.authorize(action, execution_id="exec-a", grant=tampered)
        self.assertFalse(decision.allowed)

    def test_grant_metadata_fields_cannot_diverge_from_signed_action(self):
        action = self._action()
        grant = self.authority.issue(action, "exec-a")
        forged = AuthorizationGrant(
            "different-action",
            grant.action_type,
            grant.target,
            grant.execution_id,
            grant.principal_id,
            grant.principal_key_fingerprint,
            grant.nonce,
            grant.expires_at,
            grant.signature,
        )

        self.assertFalse(self.authority.verify(action, "exec-a", forged))

    def test_grant_rejects_noncanonical_nonce_and_signature_shapes(self):
        action = self._action()
        grant = self.authority.issue(action, "exec-a")
        malformed_nonce = AuthorizationGrant(
            grant.action_id, grant.action_type, grant.target,
            grant.execution_id, grant.principal_id,
            grant.principal_key_fingerprint, "short",
            grant.expires_at, grant.signature,
        )
        malformed_signature = AuthorizationGrant(
            grant.action_id, grant.action_type, grant.target,
            grant.execution_id, grant.principal_id,
            grant.principal_key_fingerprint, grant.nonce,
            grant.expires_at, "A" * 64,
        )

        self.assertFalse(self.authority.verify(action, "exec-a", malformed_nonce))
        self.assertFalse(self.authority.verify(action, "exec-a", malformed_signature))

    def test_missing_grant_is_denied_for_authorized_action(self):
        action = self._action()
        decision = self.gate.authorize(action, execution_id="exec-a")
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.verification.reason, "authorization_required")

    def test_short_secret_rejected(self):
        with self.assertRaises(ValueError):
            AuthorizationAuthority(b"short")


    def test_identity_grant_admission_is_ordered_with_cross_instance_sqlite_revocation(self):
        import tempfile
        import threading
        from pathlib import Path

        from .identity import AgentIdentityAuthority, IdentityRegistry

        entered = threading.Event()
        release = threading.Event()
        revoke_started = threading.Event()
        revoke_finished = threading.Event()

        class BlockingIdentityRegistry(IdentityRegistry):
            def with_trusted_identity(self, agent_id, callback):
                def hold_transaction(identity):
                    entered.set()
                    if not release.wait(5):
                        raise TimeoutError("test_transaction_release_timeout")
                    return callback(identity)

                return super().with_trusted_identity(agent_id, hold_transaction)

        with tempfile.TemporaryDirectory() as directory:
            database = str(Path(directory) / "identity.sqlite")
            registry = BlockingIdentityRegistry(sqlite_path=database)
            revoker = IdentityRegistry(sqlite_path=database)
            identity, _ = AgentIdentityAuthority.generate("cross-process-agent")
            registry.register(identity)

            authority = AuthorizationAuthority(
                b"z" * 32, clock=lambda: 100.0, identity_registry=registry,
            )
            action = ActionSpec(
                "cross-process-action", "compute", target="local",
                requires_authorization=True, execution_id="cross-process-exec",
            )
            grant = authority.issue(
                action, "cross-process-exec", principal=identity,
            )
            dispatch_result = []

            dispatch_thread = threading.Thread(
                target=lambda: dispatch_result.append(
                    authority.consume_and_execute(
                        action, "cross-process-exec", grant, identity,
                        lambda: "effect-dispatched",
                    )
                )
            )
            dispatch_thread.start()
            self.assertTrue(entered.wait(2), "dispatch did not enter SQLite trust transaction")

            def revoke():
                revoke_started.set()
                revoker.revoke(identity.agent_id)
                revoke_finished.set()

            revoke_thread = threading.Thread(target=revoke)
            revoke_thread.start()
            self.assertTrue(revoke_started.wait(2))
            # The second registry must wait while admission owns BEGIN IMMEDIATE.
            self.assertFalse(revoke_finished.wait(0.1))

            release.set()
            dispatch_thread.join(5)
            revoke_thread.join(5)
            self.assertFalse(dispatch_thread.is_alive())
            self.assertFalse(revoke_thread.is_alive())
            self.assertTrue(revoke_finished.is_set())
            self.assertEqual(dispatch_result, [(True, "effect-dispatched")])
            self.assertFalse(registry.is_trusted(identity))
            registry.close()
            revoker.close()

    def test_revocation_from_second_sqlite_registry_denies_grant_before_dispatch(self):
        import tempfile
        from pathlib import Path

        from .identity import AgentIdentityAuthority, IdentityRegistry

        with tempfile.TemporaryDirectory() as directory:
            database = str(Path(directory) / "identity.sqlite")
            registry = IdentityRegistry(sqlite_path=database)
            revoker = IdentityRegistry(sqlite_path=database)
            identity, _ = AgentIdentityAuthority.generate("revoked-before-dispatch")
            registry.register(identity)
            authority = AuthorizationAuthority(
                b"r" * 32, clock=lambda: 100.0, identity_registry=registry,
            )
            action = ActionSpec(
                "revoked-action", "compute", target="local",
                requires_authorization=True, execution_id="revoked-exec",
            )
            grant = authority.issue(action, "revoked-exec", principal=identity)
            revoker.revoke(identity.agent_id)
            executed = []

            accepted, result = authority.consume_and_execute(
                action, "revoked-exec", grant, identity,
                lambda: executed.append("must-not-run"),
            )

            self.assertFalse(accepted)
            self.assertIsNone(result)
            self.assertEqual(executed, [])
            registry.close()
            revoker.close()


    def test_action_spec_subclass_is_rejected_at_authority_and_gate_boundaries(self):
        class ForgedActionSpec(ActionSpec):
            def is_well_formed(self):
                return True

        forged = ForgedActionSpec(
            "forged-action", "compute", target="local",
            requires_authorization=True, execution_id="exec-forged",
        )
        with self.assertRaisesRegex(ValueError, "invalid action"):
            self.authority.issue(forged, "exec-forged")
        decision = self.gate.authorize(forged, execution_id="exec-forged")
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.verification.reason, "invalid_action_contract")


    def test_nested_mapping_subclass_is_rejected_without_running_override(self):
        class HostileDict(dict):
            def items(self):
                raise AssertionError("mapping subclass code must not execute")

        action = self._action(parameters={"nested": HostileDict({"value": 1})})
        with self.assertRaisesRegex(ValueError, "unsupported_action_parameter_type"):
            self.authority.issue(action, "exec-a")

    def test_list_subclass_is_rejected_at_authorization_boundary(self):
        class HostileList(list):
            def __iter__(self):
                raise AssertionError("list subclass code must not execute")

        action = self._action(parameters={"nested": HostileList([1, 2])})
        with self.assertRaisesRegex(ValueError, "unsupported_action_parameter_type"):
            self.authority.issue(action, "exec-a")

    def test_cyclic_action_parameters_fail_closed_with_bounded_error(self):
        cyclic = {}
        cyclic["self"] = cyclic
        action = self._action(parameters={"nested": cyclic})
        with self.assertRaisesRegex(ValueError, "action_parameter_depth_limit_exceeded"):
            self.authority.issue(action, "exec-a")

    def test_excessively_deep_action_parameters_are_rejected(self):
        nested = "leaf"
        for _ in range(34):
            nested = {"child": nested}
        action = self._action(parameters={"nested": nested})
        with self.assertRaisesRegex(ValueError, "action_parameter_depth_limit_exceeded"):
            self.authority.issue(action, "exec-a")

    def test_oversized_action_parameter_string_is_rejected(self):
        action = self._action(parameters={"payload": "x" * 16385})
        with self.assertRaisesRegex(ValueError, "action_parameter_string_too_large"):
            self.authority.issue(action, "exec-a")

    def test_oversized_action_parameter_document_is_rejected(self):
        action = self._action(parameters={"payload": ["x" * 12000] * 6})
        with self.assertRaisesRegex(ValueError, "action_parameter_payload_too_large"):
            self.authority.issue(action, "exec-a")

if __name__ == "__main__":
    unittest.main()


    def test_identity_bound_grant_replay_survives_authority_restart(self):
        import tempfile
        from pathlib import Path

        from .identity import AgentIdentityAuthority, IdentityRegistry

        with tempfile.TemporaryDirectory() as directory:
            database = str(Path(directory) / "identity.sqlite")
            identity, _ = AgentIdentityAuthority.generate("restart-bound-agent")
            registry = IdentityRegistry(sqlite_path=database)
            registry.register(identity)
            authority = AuthorizationAuthority(
                b"s" * 32, clock=lambda: 100.0, identity_registry=registry,
            )
            action = ActionSpec(
                "restart-bound-action", "transfer", target="ledger",
                parameters={"amount": 25}, risk_class="sensitive",
                requires_authorization=True, execution_id="restart-bound-exec",
            )
            grant = authority.issue(
                action, "restart-bound-exec", principal=identity,
            )
            accepted, result = authority.consume_and_execute(
                action, "restart-bound-exec", grant, identity,
                lambda: "effect-admitted",
            )
            self.assertTrue(accepted)
            self.assertEqual(result, "effect-admitted")
            self.assertTrue(registry.authorization_nonce_consumed(grant.nonce))
            registry.close()

            # A fresh process-local authority and registry must still reject
            # the already-admitted nonce using only durable registry state.
            restarted_registry = IdentityRegistry(sqlite_path=database)
            restarted_authority = AuthorizationAuthority(
                b"s" * 32, clock=lambda: 100.0,
                identity_registry=restarted_registry,
            )
            self.assertFalse(
                restarted_authority.verify(
                    action, "restart-bound-exec", grant, principal=identity,
                )
            )
            effects = []
            accepted_again, result_again = restarted_authority.consume_and_execute(
                action, "restart-bound-exec", grant, identity,
                lambda: effects.append("must-not-run"),
            )
            self.assertFalse(accepted_again)
            self.assertIsNone(result_again)
            self.assertEqual(effects, [])
            restarted_registry.close()

    def test_identity_bound_grant_nonce_is_unique_across_registry_instances(self):
        import tempfile
        from pathlib import Path

        from .identity import AgentIdentityAuthority, IdentityRegistry

        with tempfile.TemporaryDirectory() as directory:
            database = str(Path(directory) / "identity.sqlite")
            registry_a = IdentityRegistry(sqlite_path=database)
            registry_b = IdentityRegistry(sqlite_path=database)
            identity, _ = AgentIdentityAuthority.generate("shared-replay-agent")
            registry_a.register(identity)
            authority_a = AuthorizationAuthority(
                b"t" * 32, clock=lambda: 100.0, identity_registry=registry_a,
            )
            authority_b = AuthorizationAuthority(
                b"t" * 32, clock=lambda: 100.0, identity_registry=registry_b,
            )
            action = ActionSpec(
                "shared-replay-action", "transfer", target="ledger",
                requires_authorization=True, execution_id="shared-replay-exec",
            )
            grant = authority_a.issue(
                action, "shared-replay-exec", principal=identity,
            )
            self.assertTrue(
                authority_a.consume_and_execute(
                    action, "shared-replay-exec", grant, identity,
                    lambda: "first",
                )[0]
            )
            self.assertFalse(
                authority_b.consume_and_execute(
                    action, "shared-replay-exec", grant, identity,
                    lambda: "second",
                )[0]
            )
            registry_a.close()
            registry_b.close()
