import unittest

from dataclasses import replace

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from .identity import AgentIdentity, AgentAttestation, AgentIdentityAuthority, IdentityRegistry


class AgentIdentityTests(unittest.TestCase):
    def test_generate_and_verify_identity(self):
        identity, private_key = AgentIdentityAuthority.generate("agent-a")
        self.assertTrue(AgentIdentityAuthority.verify_identity(identity))
        self.assertIsInstance(private_key, Ed25519PrivateKey)

    def test_signed_attestation_verifies(self):
        identity, private_key = AgentIdentityAuthority.generate("agent-a")
        attestation = AgentIdentityAuthority.sign(identity, private_key, b"boot-state:v1")
        self.assertTrue(AgentIdentityAuthority.verify(attestation))

    def test_trusted_attestation_requires_registered_key(self):
        identity, private_key = AgentIdentityAuthority.generate("agent-a")
        registry = IdentityRegistry()
        attestation = AgentIdentityAuthority.sign(identity, private_key, b"boot-state:v1")
        self.assertFalse(AgentIdentityAuthority.verify(attestation, registry))
        registry.register(identity)
        self.assertTrue(AgentIdentityAuthority.verify(attestation, registry))

    def test_untrusted_key_substitution_is_rejected(self):
        trusted, trusted_private = AgentIdentityAuthority.generate("agent-a")
        attacker, _ = AgentIdentityAuthority.generate("attacker")
        registry = IdentityRegistry()
        registry.register(trusted)
        forged = replace(trusted, public_key=attacker.public_key)
        attestation = AgentIdentityAuthority.sign(trusted, trusted_private, b"boot-state:v1")
        forged_attestation = replace(attestation, identity=forged)
        self.assertFalse(AgentIdentityAuthority.verify(forged_attestation, registry))

    def test_statement_tampering_is_rejected(self):
        identity, private_key = AgentIdentityAuthority.generate("agent-a")
        attestation = AgentIdentityAuthority.sign(identity, private_key, b"boot-state:v1")
        forged = replace(attestation, statement=b"boot-state:forged")
        self.assertFalse(AgentIdentityAuthority.verify(forged))

    def test_signature_tampering_is_rejected(self):
        identity, private_key = AgentIdentityAuthority.generate("agent-a")
        attestation = AgentIdentityAuthority.sign(identity, private_key, b"boot-state:v1")
        forged = replace(attestation, signature=b"x" * len(attestation.signature))
        self.assertFalse(AgentIdentityAuthority.verify(forged))

    def test_identity_id_substitution_is_rejected(self):
        identity, private_key = AgentIdentityAuthority.generate("agent-a")
        attestation = AgentIdentityAuthority.sign(identity, private_key, b"boot-state:v1")
        forged_identity = replace(identity, agent_id="agent-b")
        forged = replace(attestation, identity=forged_identity)
        self.assertFalse(AgentIdentityAuthority.verify(forged))

    def test_public_key_substitution_is_rejected(self):
        identity, private_key = AgentIdentityAuthority.generate("agent-a")
        attestation = AgentIdentityAuthority.sign(identity, private_key, b"boot-state:v1")
        other_identity, _ = AgentIdentityAuthority.generate("agent-b")
        forged_identity = replace(identity, public_key=other_identity.public_key)
        forged = replace(attestation, identity=forged_identity)
        self.assertFalse(AgentIdentityAuthority.verify(forged))

    def test_private_key_identity_mismatch_is_rejected(self):
        identity, _ = AgentIdentityAuthority.generate("agent-a")
        _, wrong_private = AgentIdentityAuthority.generate("agent-b")
        with self.assertRaisesRegex(ValueError, "identity_private_key_mismatch"):
            AgentIdentityAuthority.sign(identity, wrong_private, b"boot-state:v1")

    def test_duplicate_trust_anchor_is_rejected(self):
        identity, _ = AgentIdentityAuthority.generate("agent-a")
        registry = IdentityRegistry()
        registry.register(identity)
        with self.assertRaisesRegex(ValueError, "agent_identity_already_registered"):
            registry.register(identity)

    def test_revocation_is_enforced(self):
        identity, private_key = AgentIdentityAuthority.generate("agent-a")
        registry = IdentityRegistry()
        registry.register(identity)
        attestation = AgentIdentityAuthority.sign(identity, private_key, b"boot-state:v1")
        self.assertTrue(AgentIdentityAuthority.verify(attestation, registry))
        registry.revoke("agent-a")
        self.assertFalse(AgentIdentityAuthority.verify(attestation, registry))

    def test_malformed_identity_is_rejected(self):
        identity, _ = AgentIdentityAuthority.generate("agent-a")
        forged = replace(identity, public_key=b"x")
        self.assertFalse(AgentIdentityAuthority.verify_identity(forged))

    def test_malformed_attestation_is_rejected(self):
        identity, private_key = AgentIdentityAuthority.generate("agent-a")
        attestation = AgentIdentityAuthority.sign(identity, private_key, b"boot-state:v1")
        forged = replace(attestation, signature=b"x")
        self.assertFalse(AgentIdentityAuthority.verify(forged))

    def test_wrong_identity_version_is_rejected(self):
        identity, private_key = AgentIdentityAuthority.generate("agent-a")
        attestation = AgentIdentityAuthority.sign(identity, private_key, b"boot-state:v1")
        forged_identity = replace(identity, version=2)
        forged = replace(attestation, identity=forged_identity)
        self.assertFalse(AgentIdentityAuthority.verify(forged))


    def test_identity_rejects_invalid_unicode_agent_ids(self):
        identity, _ = AgentIdentityAuthority.generate("agent-a")
        malformed = replace(identity, agent_id="agent-\ud800")
        self.assertFalse(malformed.is_well_formed())
        self.assertFalse(AgentIdentityAuthority.verify_identity(malformed))
        with self.assertRaisesRegex(ValueError, "invalid_agent_identity"):
            IdentityRegistry().register(malformed)
        with self.assertRaisesRegex(ValueError, "invalid_agent_id"):
            AgentIdentityAuthority.generate("agent-\ud800")

    def test_identity_rejects_boolean_version(self):
        identity, _ = AgentIdentityAuthority.generate("agent-a")
        forged = replace(identity, version=True)
        self.assertFalse(forged.is_well_formed())
        self.assertFalse(AgentIdentityAuthority.verify_identity(forged))

    def test_identity_rejects_string_subclass_agent_id(self):
        identity, _ = AgentIdentityAuthority.generate("agent-a")
        class HostileString(str):
            def strip(self, *args, **kwargs):
                raise AssertionError("untrusted_string_method_called")
        forged = replace(identity, agent_id=HostileString("agent-a"))
        self.assertFalse(forged.is_well_formed())

    def test_identity_rejects_bytes_subclass_public_key(self):
        identity, _ = AgentIdentityAuthority.generate("agent-a")
        class HostileBytes(bytes):
            pass
        forged = replace(identity, public_key=HostileBytes(identity.public_key))
        self.assertFalse(forged.is_well_formed())


    def test_attestation_rejects_bytes_subclasses(self):
        identity, private_key = AgentIdentityAuthority.generate("agent-a")
        attestation = AgentIdentityAuthority.sign(identity, private_key, b"boot-state:v1")

        class HostileBytes(bytes):
            pass

        forged_statement = replace(attestation, statement=HostileBytes(attestation.statement))
        forged_signature = replace(attestation, signature=HostileBytes(attestation.signature))
        self.assertFalse(forged_statement.is_well_formed())
        self.assertFalse(AgentIdentityAuthority.verify(forged_statement))
        self.assertFalse(forged_signature.is_well_formed())
        self.assertFalse(AgentIdentityAuthority.verify(forged_signature))

    def test_attestation_subclass_is_rejected(self):
        from core.identity import AgentAttestation

        identity, private_key = AgentIdentityAuthority.generate("agent-a")
        attestation = AgentIdentityAuthority.sign(identity, private_key, b"boot-state:v1")

        class ExtendedAttestation(AgentAttestation):
            pass

        forged = ExtendedAttestation(attestation.identity, attestation.statement, attestation.signature)
        self.assertFalse(AgentIdentityAuthority.verify(forged))


    def test_identity_registry_rejects_derived_identity_types(self):
        identity, _ = AgentIdentityAuthority.generate("agent-a")

        class ExtendedIdentity(AgentIdentity):
            pass

        derived = ExtendedIdentity(identity.agent_id, identity.public_key, identity.version)
        registry = IdentityRegistry()
        with self.assertRaisesRegex(ValueError, "invalid_agent_identity"):
            registry.register(derived)
        self.assertFalse(registry.is_trusted(derived))
        self.assertFalse(AgentIdentityAuthority.verify_identity(derived))

    def test_identity_registry_revoke_rejects_hostile_string_subclass(self):
        class HostileString(str):
            def strip(self, *args, **kwargs):
                raise AssertionError("untrusted_string_method_called")

        registry = IdentityRegistry()
        with self.assertRaisesRegex(ValueError, "invalid_agent_id"):
            registry.revoke(HostileString("agent-a"))

    def test_identity_authority_rejects_hostile_input_subclasses(self):
        class HostileString(str):
            def strip(self, *args, **kwargs):
                raise AssertionError("untrusted_string_method_called")

        class HostileBytes(bytes):
            pass

        with self.assertRaisesRegex(ValueError, "invalid_agent_id"):
            AgentIdentityAuthority.generate(HostileString("agent-a"))

        identity, private_key = AgentIdentityAuthority.generate("agent-a")
        with self.assertRaisesRegex(TypeError, "statement_must_be_exact_bytes"):
            AgentIdentityAuthority.sign(identity, private_key, HostileBytes(b"statement"))

    def test_identity_registry_rejects_extended_attestation_identity(self):
        identity, private_key = AgentIdentityAuthority.generate("agent-a")
        registry = IdentityRegistry()
        attestation = AgentIdentityAuthority.sign(identity, private_key, b"boot-state:v1")
        registry.register(identity)
        class ExtendedIdentity(AgentIdentity):
            pass
        extended = ExtendedIdentity(identity.agent_id, identity.public_key, identity.version)
        forged = AgentAttestation(extended, attestation.statement, attestation.signature)
        self.assertFalse(AgentIdentityAuthority.verify(forged, registry))


    def test_identity_verification_rejects_substituted_registry(self):
        identity, private_key = AgentIdentityAuthority.generate("agent-a")
        attestation = AgentIdentityAuthority.sign(identity, private_key, b"boot-state:v1")

        class ForgedRegistry:
            def is_trusted(self, candidate):
                return True

        forged_registry = ForgedRegistry()
        self.assertFalse(AgentIdentityAuthority.verify(attestation, forged_registry))
        self.assertFalse(AgentIdentityAuthority.verify_identity(identity, forged_registry))


    def test_revoked_identifier_cannot_be_rebound_after_restart(self):
        import tempfile
        from pathlib import Path

        original, _ = AgentIdentityAuthority.generate("permanently-revoked-agent")
        replacement, _ = AgentIdentityAuthority.generate("permanently-revoked-agent")
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "identity.sqlite")
            first = IdentityRegistry(sqlite_path=path)
            first.register(original)
            first.revoke(original.agent_id)
            first.close()

            second = IdentityRegistry(sqlite_path=path)
            with self.assertRaisesRegex(
                PermissionError, "agent_identity_id_permanently_revoked"
            ):
                second.register(replacement)
            self.assertFalse(second.is_trusted(original))
            self.assertFalse(second.is_trusted(replacement))
            second.close()

    def test_revocation_tombstone_is_visible_to_other_registry_instances(self):
        import tempfile
        from pathlib import Path

        original, _ = AgentIdentityAuthority.generate("cross-instance-revoked-id")
        replacement, _ = AgentIdentityAuthority.generate("cross-instance-revoked-id")
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "identity.sqlite")
            first = IdentityRegistry(sqlite_path=path)
            second = IdentityRegistry(sqlite_path=path)
            first.revoke(original.agent_id)
            with self.assertRaisesRegex(
                PermissionError, "agent_identity_id_permanently_revoked"
            ):
                second.register(replacement)
            first.close()
            second.close()


    def test_in_memory_revoked_identifier_cannot_be_rebound(self):
        original, _ = AgentIdentityAuthority.generate("memory-revoked-id")
        replacement, _ = AgentIdentityAuthority.generate("memory-revoked-id")
        registry = IdentityRegistry()
        registry.register(original)
        registry.revoke(original.agent_id)
        with self.assertRaisesRegex(
            PermissionError, "agent_identity_id_permanently_revoked"
        ):
            registry.register(replacement)
        self.assertFalse(registry.is_trusted(replacement))


    def test_rotation_requires_explicit_authorization_and_keeps_revocation_history(self):
        original, _ = AgentIdentityAuthority.generate("rotation-agent")
        replacement, _ = AgentIdentityAuthority.generate("rotation-agent")
        registry = IdentityRegistry()
        registry.register(original)
        with self.assertRaisesRegex(
            PermissionError, "identity_rotation_requires_revoked_identity"
        ):
            registry.rotate(replacement, authorize_rotation=lambda _identity: True)
        registry.revoke(original.agent_id)
        with self.assertRaisesRegex(PermissionError, "identity_rotation_not_authorized"):
            registry.rotate(replacement, authorize_rotation=lambda _identity: False)
        registry.rotate(replacement, authorize_rotation=lambda _identity: True)
        self.assertTrue(registry.is_trusted(replacement))
        with self.assertRaisesRegex(
            PermissionError, "agent_identity_id_permanently_revoked"
        ):
            registry.register(original)

    def test_durable_rotation_requires_revocation_and_authorization(self):
        import tempfile
        from pathlib import Path

        original, _ = AgentIdentityAuthority.generate("durable-rotation-agent")
        replacement, _ = AgentIdentityAuthority.generate("durable-rotation-agent")
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "identity.sqlite")
            registry = IdentityRegistry(sqlite_path=path)
            registry.register(original)
            registry.revoke(original.agent_id)
            with self.assertRaisesRegex(PermissionError, "identity_rotation_not_authorized"):
                registry.rotate(replacement, authorize_rotation=lambda _identity: False)
            registry.rotate(replacement, authorize_rotation=lambda _identity: True)
            self.assertTrue(registry.is_trusted(replacement))
            registry.close()
            reopened = IdentityRegistry(sqlite_path=path)
            self.assertTrue(reopened.is_trusted(replacement))
            with self.assertRaisesRegex(
                PermissionError, "agent_identity_id_permanently_revoked"
            ):
                reopened.register(original)
            reopened.close()

    def test_signed_rotation_requires_distinct_trusted_authority(self):
        original, _ = AgentIdentityAuthority.generate("signed-rotation-agent")
        replacement, _ = AgentIdentityAuthority.generate("signed-rotation-agent")
        authority, authority_key = AgentIdentityAuthority.generate("identity-rotation-authority")
        authority_registry = IdentityRegistry()
        authority_registry.register(authority)
        target_registry = IdentityRegistry()
        target_registry.register(original)
        target_registry.revoke(original.agent_id)

        approval = AgentIdentityAuthority.sign(
            authority, authority_key,
            IdentityRegistry.rotation_statement(replacement),
        )
        target_registry.rotate_with_attestation(
            replacement, attestation=approval,
            authority_registry=authority_registry,
        )
        self.assertTrue(target_registry.is_trusted(replacement))

        target_registry.close()
        authority_registry.close()

    def test_signed_rotation_rejects_wrong_key_untrusted_authority_and_self_approval(self):
        original, original_key = AgentIdentityAuthority.generate("signed-rotation-agent-2")
        replacement, _ = AgentIdentityAuthority.generate("signed-rotation-agent-2")
        other, _ = AgentIdentityAuthority.generate("signed-rotation-agent-2")
        authority, authority_key = AgentIdentityAuthority.generate("rotation-authority-2")
        untrusted, untrusted_key = AgentIdentityAuthority.generate("untrusted-rotation-authority")
        authority_registry = IdentityRegistry()
        authority_registry.register(authority)
        target_registry = IdentityRegistry()
        target_registry.register(original)
        target_registry.revoke(original.agent_id)

        wrong_key_approval = AgentIdentityAuthority.sign(
            authority, authority_key,
            IdentityRegistry.rotation_statement(other),
        )
        with self.assertRaisesRegex(PermissionError, "identity_rotation_attestation_invalid"):
            target_registry.rotate_with_attestation(
                replacement, attestation=wrong_key_approval,
                authority_registry=authority_registry,
            )
        untrusted_approval = AgentIdentityAuthority.sign(
            untrusted, untrusted_key,
            IdentityRegistry.rotation_statement(replacement),
        )
        with self.assertRaisesRegex(PermissionError, "identity_rotation_attestation_invalid"):
            target_registry.rotate_with_attestation(
                replacement, attestation=untrusted_approval,
                authority_registry=authority_registry,
            )
        self_approval = AgentIdentityAuthority.sign(
            original, original_key,
            IdentityRegistry.rotation_statement(replacement),
        )
        with self.assertRaisesRegex(PermissionError, "identity_rotation_attestation_invalid"):
            target_registry.rotate_with_attestation(
                replacement, attestation=self_approval,
                authority_registry=authority_registry,
            )
        self.assertFalse(target_registry.is_trusted(replacement))
        target_registry.close()
        authority_registry.close()



if __name__ == "__main__":
    unittest.main()


    def test_revocation_waits_for_trusted_identity_critical_section(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event

        identity, _ = AgentIdentityAuthority.generate("agent-fenced")
        registry = IdentityRegistry()
        registry.register(identity)
        entered = Event()
        release = Event()

        def guarded_callback(trusted_identity):
            self.assertEqual(trusted_identity, identity)
            entered.set()
            self.assertTrue(release.wait(5))
            return "commit-complete"

        with ThreadPoolExecutor(max_workers=2) as pool:
            commit = pool.submit(
                registry.with_trusted_identity, "agent-fenced", guarded_callback
            )
            self.assertTrue(entered.wait(5))
            revoke = pool.submit(registry.revoke, "agent-fenced")
            self.assertFalse(revoke.done())
            release.set()
            self.assertEqual(commit.result(timeout=5), "commit-complete")
            revoke.result(timeout=5)

        self.assertFalse(registry.is_trusted(identity))



class DurableIdentityRegistryTests(unittest.TestCase):
    def test_trust_anchor_survives_restart_and_revocation_survives_restart(self):
        import tempfile
        from pathlib import Path

        identity, private_key = AgentIdentityAuthority.generate("durable-agent")
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "identity.sqlite")
            registry = IdentityRegistry(sqlite_path=path)
            registry.register(identity)
            attestation = AgentIdentityAuthority.sign(identity, private_key, b"boot:v1")
            self.assertTrue(AgentIdentityAuthority.verify(attestation, registry))
            registry.close()

            reopened = IdentityRegistry(sqlite_path=path)
            self.assertTrue(AgentIdentityAuthority.verify(attestation, reopened))
            reopened.revoke("durable-agent")
            reopened.close()

            final = IdentityRegistry(sqlite_path=path)
            self.assertFalse(AgentIdentityAuthority.verify(attestation, final))
            final.close()

    def test_second_registry_instance_observes_external_revocation(self):
        import tempfile
        from pathlib import Path

        identity, _ = AgentIdentityAuthority.generate("cross-process-agent")
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "identity.sqlite")
            first = IdentityRegistry(sqlite_path=path)
            second = IdentityRegistry(sqlite_path=path)
            first.register(identity)
            self.assertTrue(second.is_trusted(identity))
            first.revoke(identity.agent_id)
            self.assertFalse(second.is_trusted(identity))
            first.close()
            second.close()

    def test_durable_trust_callback_rolls_back_on_failure(self):
        import tempfile
        from pathlib import Path

        identity, _ = AgentIdentityAuthority.generate("callback-agent")
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "identity.sqlite")
            registry = IdentityRegistry(sqlite_path=path)
            registry.register(identity)

            def fail(_identity):
                raise RuntimeError("verification_commit_failed")

            with self.assertRaisesRegex(RuntimeError, "verification_commit_failed"):
                registry.with_trusted_identity(identity.agent_id, fail)
            self.assertTrue(registry.is_trusted(identity))
            registry.close()

    def test_durable_registry_rejects_duplicate_and_hostile_identity(self):
        import tempfile
        from pathlib import Path

        identity, _ = AgentIdentityAuthority.generate("duplicate-agent")
        with tempfile.TemporaryDirectory() as directory:
            registry = IdentityRegistry(sqlite_path=str(Path(directory) / "identity.sqlite"))
            registry.register(identity)
            with self.assertRaisesRegex(ValueError, "agent_identity_already_registered"):
                registry.register(identity)

            class HostileString(str):
                def strip(self, *args, **kwargs):
                    raise AssertionError("untrusted_string_method_called")

            with self.assertRaisesRegex(ValueError, "invalid_agent_id"):
                registry.revoke(HostileString("duplicate-agent"))
            registry.close()

    def test_durable_registry_rejects_invalid_paths_and_closed_use(self):
        import tempfile
        from pathlib import Path

        with self.assertRaisesRegex(ValueError, "durable_identity_registry_path_required"):
            IdentityRegistry(sqlite_path=":memory:")
        with tempfile.TemporaryDirectory() as directory:
            registry = IdentityRegistry(sqlite_path=str(Path(directory) / "identity.sqlite"))
            registry.close()
            with self.assertRaisesRegex(RuntimeError, "identity_registry_closed"):
                registry.is_trusted(AgentIdentityAuthority.generate("closed-agent")[0])


    def test_signed_rotation_holds_authority_trust_fence_through_key_installation(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event
        from unittest.mock import patch

        original, _ = AgentIdentityAuthority.generate("rotation-fenced-agent")
        replacement, _ = AgentIdentityAuthority.generate("rotation-fenced-agent")
        authority, authority_key = AgentIdentityAuthority.generate("rotation-fenced-authority")
        authority_registry = IdentityRegistry()
        authority_registry.register(authority)
        target_registry = IdentityRegistry()
        target_registry.register(original)
        target_registry.revoke(original.agent_id)
        attestation = AgentIdentityAuthority.sign(
            authority, authority_key, IdentityRegistry.rotation_statement(replacement),
        )

        entered = Event()
        release = Event()
        original_rotate = target_registry.rotate

        def delayed_rotate(identity, *, authorize_rotation):
            entered.set()
            if not release.wait(5):
                raise TimeoutError("rotation_test_release_timeout")
            return original_rotate(identity, authorize_rotation=authorize_rotation)

        with patch.object(target_registry, "rotate", side_effect=delayed_rotate):
            with ThreadPoolExecutor(max_workers=2) as pool:
                commit = pool.submit(
                    target_registry.rotate_with_attestation,
                    replacement,
                    attestation=attestation,
                    authority_registry=authority_registry,
                )
                self.assertTrue(entered.wait(5))
                revoke = pool.submit(authority_registry.revoke, authority.agent_id)
                self.assertFalse(revoke.done())
                release.set()
                commit.result(timeout=5)
                revoke.result(timeout=5)

        self.assertTrue(target_registry.is_trusted(replacement))
        target_registry.close()
        authority_registry.close()
