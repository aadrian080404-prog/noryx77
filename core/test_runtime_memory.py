import os
import tempfile
import unittest

from .crypto import AuthenticatedCipher, InMemoryKeyProvider
from .memory import MemoryItem
from .runtime import NORYXRuntime


class RuntimeEncryptedMemoryTests(unittest.TestCase):
    def _cipher(self):
        return AuthenticatedCipher(
            InMemoryKeyProvider({"runtime-memory-key": b"r" * 32})
        )

    def test_runtime_uses_durable_encrypted_memory_contract(self):
        with tempfile.TemporaryDirectory() as directory:
            database = os.path.join(directory, "memory.sqlite")
            first = NORYXRuntime(
                memory_store_path=database,
                memory_store_cipher=self._cipher(),
                memory_store_key_id="runtime-memory-key",
            )
            item = MemoryItem(
                "execution:exec-1:final",
                {"answer": "classified payload"},
                kind="working",
                source="task-1",
                importance=0.7,
                execution_id="exec-1",
            )
            first.memory.put(item)
            self.assertEqual(first.memory.get(item.memory_id, execution_id="exec-1"), item)
            self.assertEqual(first.memory.list(execution_id="exec-1"), (item,))
            self.assertIsNone(first.memory.get(item.memory_id, execution_id="exec-2"))
            first.close()

            with open(database, "rb") as handle:
                database_bytes = handle.read()
            self.assertNotIn(b"classified payload", database_bytes)

            second = NORYXRuntime(
                memory_store_path=database,
                memory_store_cipher=self._cipher(),
                memory_store_key_id="runtime-memory-key",
            )
            self.assertEqual(second.memory.get(item.memory_id, execution_id="exec-1"), item)
            second.close()

    def test_committed_memory_reconciliation_repairs_partial_batch_after_restart(self):
        from .state import NORYXState

        with tempfile.TemporaryDirectory() as directory:
            state_path = os.path.join(directory, "state.sqlite")
            memory_path = os.path.join(directory, "memory.sqlite")
            first = NORYXRuntime(
                state_journal_path=state_path,
                state_journal_cipher=self._cipher(),
                state_journal_key_id="runtime-memory-key",
                state_journal_require_encryption=True,
                memory_store_path=memory_path,
                memory_store_cipher=self._cipher(),
                memory_store_key_id="runtime-memory-key",
            )
            state = NORYXState(
                input_digest="a" * 64,
                goal="recover committed memory",
                final_answer="verified durable answer",
                status="verified",
            )
            first.state.commit(
                state,
                execution_id="reconcile-exec-1",
                task_id="reconcile-task-1",
                verification_valid=True,
                verification_stage="runtime_result",
                principal_id="runtime-principal",
                principal_key_fingerprint="b" * 64,
            )
            existing = MemoryItem(
                "task:reconcile-exec-1:reconcile-task-1",
                "verified durable answer",
                kind="working",
                source="reconcile-task-1",
                importance=0.5,
                execution_id="reconcile-exec-1",
            )
            first.memory.put_many((existing,))
            first.close()

            recovered = NORYXRuntime(
                state_journal_path=state_path,
                state_journal_cipher=self._cipher(),
                state_journal_key_id="runtime-memory-key",
                state_journal_require_encryption=True,
                memory_store_path=memory_path,
                memory_store_cipher=self._cipher(),
                memory_store_key_id="runtime-memory-key",
            )
            # Startup has already replayed the journal-authoritative memory
            # projection; a second reconciliation is an exact idempotent no-op.
            result = recovered.reconcile_committed_memory()
            self.assertEqual(
                result,
                {
                    "commits_checked": 1,
                    "commits_complete": 1,
                    "records_repaired": 0,
                },
            )
            self.assertEqual(
                recovered.memory.get(
                    "task:reconcile-exec-1:reconcile-task-1",
                    execution_id="reconcile-exec-1",
                ),
                existing,
            )
            self.assertEqual(
                recovered.memory.get(
                    "execution:reconcile-exec-1:final",
                    execution_id="reconcile-exec-1",
                ),
                MemoryItem(
                    "execution:reconcile-exec-1:final",
                    "verified durable answer",
                    kind="working",
                    source="reconcile-task-1",
                    importance=0.7,
                    execution_id="reconcile-exec-1",
                ),
            )
            self.assertEqual(
                recovered.reconcile_committed_memory(),
                {
                    "commits_checked": 1,
                    "commits_complete": 1,
                    "records_repaired": 0,
                },
            )
            recovered.close()

    def test_reconciliation_requires_atomic_insert_contract(self):
        from .memory import MemoryStore
        runtime = NORYXRuntime()
        class LegacyMemory:
            def get(self, memory_id):
                return None
            def put_many(self, items):
                raise AssertionError("unsafe_fallback_must_not_run")
        runtime.memory = LegacyMemory()
        with self.assertRaisesRegex(RuntimeError, "memory_reconciliation_atomic_insert_contract_required"):
            runtime.reconcile_committed_memory()
        runtime.memory = MemoryStore()
        runtime.close()

    def test_runtime_requires_cipher_and_key_for_durable_memory(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(TypeError):
                NORYXRuntime(memory_store_path=os.path.join(directory, "memory.sqlite"))


    def test_runtime_does_not_commit_legacy_unsigned_verifier_result(self):
        from .contracts import TaskSpec, VerificationResult
        from .memory import MemoryStore
        from .universal_intelligence import independent_verification_binding

        observed = {}

        def independent_verifier(task, assessments):
            observed["task_id"] = task.task_id
            observed["uncertainty"] = assessments[0].uncertainty
            return VerificationResult(
                True, "independent_semantic_verification", "test_external_verifier",
                independent_verification_binding(task, assessments),
            )

        runtime = NORYXRuntime(independent_verifier=independent_verifier)
        class CommitAwareMemory(MemoryStore):
            def put_many(inner_self, items):
                assert items
                assert all(runtime.state.get(item.execution_id) is not None for item in items)
                return super(CommitAwareMemory, inner_self).put_many(items)

        memory = CommitAwareMemory()
        runtime.memory = memory
        runtime.hypersynth.memory = memory
        result = runtime.run_hypersynth(
            TaskSpec(
                task_id="verified-post-commit",
                task_type="compute",
                objective="test objective",
                input="private input that must not be persisted",
            )
        )
        self.assertEqual(result["status"], "completed_uncommitted", result)
        self.assertIsNone(result["state_commit"])
        self.assertFalse(result["memory_persisted"])
        execution_id = result["execution_id"]
        committed = runtime.state.get(execution_id)
        self.assertIsNone(committed)
        self.assertEqual(len(memory.list(execution_id=execution_id)), 0)
        self.assertEqual(observed["task_id"], "verified-post-commit")
        self.assertEqual(observed["uncertainty"], 1.0)
        runtime.close()


    def test_runtime_commits_only_after_signed_verifier_attestation_bound_to_recovery_epoch(self):
        from dataclasses import replace
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from .contracts import TaskSpec
        from .memory import MemoryStore
        from .universal_intelligence import independent_verification_binding
        from .verifier_attestation import VerifierAttestation, VerifierKey, VerifierTrustStore

        private = Ed25519PrivateKey.generate()
        public = private.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        key = VerifierKey("runtime-independent-verifier", "runtime-key", 1, public)
        now = 1_800_000_000
        trust = VerifierTrustStore((key,), clock=lambda: now)
        observed = {}

        def attestation_provider(task, assessments, recovery_epoch):
            observed["recovery_epoch"] = recovery_epoch
            binding = independent_verification_binding(task, assessments)
            unsigned = VerifierAttestation(
                "runtime-independent-verifier", "runtime-key", 1,
                binding[0].split("=", 1)[1], binding[1].split("=", 1)[1],
                task.execution_id, recovery_epoch, now - 5, now + 60,
                True, b"\x00" * 64,
            )
            return replace(unsigned, signature=private.sign(unsigned.statement()))

        runtime = NORYXRuntime(
            independent_attestation_provider=attestation_provider,
            verifier_trust_store=trust,
        )
        result = runtime.run_hypersynth(TaskSpec(
            task_id="signed-runtime-commit",
            task_type="compute",
            objective="verify and commit only signed evidence",
            input="bounded input",
        ))
        self.assertEqual(result["status"], "completed", result)
        self.assertTrue(result["state_commit"])
        self.assertTrue(result["memory_persisted"])
        self.assertEqual(observed["recovery_epoch"], 0)
        self.assertTrue(result["universal_intelligence"].commit_eligible)
        self.assertEqual(
            result["universal_intelligence"].metadata["calibration_status"],
            "signed_independent_verified",
        )
        runtime.close()

    def test_runtime_rejects_signed_attestation_for_different_recovery_epoch(self):
        from dataclasses import replace
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from .contracts import TaskSpec
        from .universal_intelligence import independent_verification_binding
        from .verifier_attestation import VerifierAttestation, VerifierKey, VerifierTrustStore

        private = Ed25519PrivateKey.generate()
        public = private.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        key = VerifierKey("runtime-independent-verifier", "runtime-key", 1, public)
        now = 1_800_000_000
        trust = VerifierTrustStore((key,), clock=lambda: now)

        def stale_epoch_provider(task, assessments, recovery_epoch):
            binding = independent_verification_binding(task, assessments)
            unsigned = VerifierAttestation(
                "runtime-independent-verifier", "runtime-key", 1,
                binding[0].split("=", 1)[1], binding[1].split("=", 1)[1],
                task.execution_id, recovery_epoch + 1, now - 5, now + 60,
                True, b"\x00" * 64,
            )
            return replace(unsigned, signature=private.sign(unsigned.statement()))

        runtime = NORYXRuntime(
            independent_attestation_provider=stale_epoch_provider,
            verifier_trust_store=trust,
        )
        result = runtime.run_hypersynth(TaskSpec(
            task_id="stale-recovery-attestation",
            task_type="compute",
            objective="reject stale verifier evidence",
            input="bounded input",
        ))
        self.assertEqual(result["status"], "completed_uncommitted", result)
        self.assertFalse(result["universal_intelligence"].commit_eligible)
        self.assertIsNone(runtime.state.get(result["execution_id"]))
        self.assertFalse(result["memory_persisted"])
        runtime.close()

    def test_recovery_transition_between_verification_and_commit_blocks_commit(self):
        from .contracts import TaskSpec, VerificationResult
        from .universal_intelligence import independent_verification_binding

        runtime = NORYXRuntime(
            independent_verifier=lambda _task, _assessments: VerificationResult(
                True, "independent_semantic_verification", "test_external_verifier",
                independent_verification_binding(_task, _assessments),
            )
        )
        canonical_run = runtime.hypersynth.run

        def run_then_trigger_recovery(*args, **kwargs):
            result = canonical_run(*args, **kwargs)
            runtime.recovery.incident()
            return result

        runtime.hypersynth.run = run_then_trigger_recovery
        result = runtime.run_hypersynth(
            TaskSpec(
                task_id="recovery-race-before-commit",
                task_type="compute",
                objective="test objective",
                input="input",
            )
        )
        self.assertEqual(result["status"], "rejected", result)
        self.assertEqual(result["reason"], "uncommitted_result_authority_or_recovery_denied")
        self.assertIsNone(runtime.state.get(result["execution_id"]))
        self.assertEqual(len(runtime.memory.list(execution_id=result["execution_id"])), 0)
        runtime.close()

    def test_runtime_does_not_commit_when_independent_verifier_rejects(self):
        from .contracts import TaskSpec, VerificationResult

        runtime = NORYXRuntime(
            independent_verifier=lambda _task, _assessments: VerificationResult(
                False, "independent_semantic_verification", "external_rejection",
            )
        )
        result = runtime.run_hypersynth(
            TaskSpec(
                task_id="rejected-by-independent-verifier",
                task_type="compute",
                objective="test objective",
                input="input",
            )
        )
        self.assertEqual(result["status"], "completed_uncommitted", result)
        self.assertIsNone(result["state_commit"])
        self.assertIsNone(runtime.state.get(result["execution_id"]))
        self.assertFalse(result["memory_persisted"])
        runtime.close()

    def test_runtime_persists_memory_only_after_state_commit(self):
        from .memory import MemoryStore
        from .contracts import TaskSpec

        runtime = NORYXRuntime()

        class CommitAwareMemory(MemoryStore):
            def put_many(inner_self, items):
                assert items
                assert all(runtime.state.get(item.execution_id) is not None for item in items)
                return super(CommitAwareMemory, inner_self).put_many(items)

        memory = CommitAwareMemory()
        runtime.memory = memory
        runtime.hypersynth.memory = memory
        result = runtime.run_hypersynth(
            TaskSpec(
                task_id="post-commit-memory",
                task_type="compute",
                objective="test objective",
                input="input",
            )
        )
        self.assertEqual(result["status"], "completed_uncommitted", result)
        execution_id = result["execution_id"]
        self.assertFalse(result["memory_persisted"])
        self.assertIsNone(result["state_commit"])
        self.assertIsNone(runtime.state.get(execution_id))
        self.assertEqual(len(memory.list(execution_id=execution_id)), 0)
        runtime.close()



    def test_postcommit_memory_reconciliation_is_idempotent_across_runtime_connections(self):
        import threading
        from .state import NORYXState

        with tempfile.TemporaryDirectory() as directory:
            state_path = os.path.join(directory, "state.sqlite")
            memory_path = os.path.join(directory, "memory.sqlite")
            initial = NORYXRuntime(
                state_journal_path=state_path,
                state_journal_cipher=self._cipher(),
                state_journal_key_id="runtime-memory-key",
                state_journal_require_encryption=True,
                memory_store_path=memory_path,
                memory_store_cipher=self._cipher(),
                memory_store_key_id="runtime-memory-key",
            )
            initial.state.commit(
                NORYXState(
                    input_digest="c" * 64,
                    goal="concurrent postcommit repair",
                    final_answer="verified concurrent answer",
                    status="verified",
                ),
                execution_id="concurrent-reconcile-exec",
                task_id="concurrent-reconcile-task",
                verification_valid=True,
                verification_stage="runtime_result",
                principal_id="runtime-principal",
                principal_key_fingerprint="d" * 64,
            )
            initial.close()

            runtimes = [
                NORYXRuntime(
                    state_journal_path=state_path,
                    state_journal_cipher=self._cipher(),
                    state_journal_key_id="runtime-memory-key",
                    state_journal_require_encryption=True,
                    memory_store_path=memory_path,
                    memory_store_cipher=self._cipher(),
                    memory_store_key_id="runtime-memory-key",
                )
                for _ in range(2)
            ]
            # Simulate a crash after the durable state commit but before
            # memory projection publication. Both runtime connections must
            # observe the missing records and race to repair them atomically.
            missing_ids = (
                "task:concurrent-reconcile-exec:concurrent-reconcile-task",
                "execution:concurrent-reconcile-exec:final",
            )
            for memory_id in missing_ids:
                self.assertTrue(runtimes[0].memory.delete(memory_id))
                self.assertIsNone(
                    runtimes[1].memory.get(
                        memory_id,
                        execution_id="concurrent-reconcile-exec",
                    )
                )

            barrier = threading.Barrier(2)
            results = []
            failures = []

            def reconcile(runtime):
                try:
                    barrier.wait(timeout=5)
                    results.append(runtime.reconcile_committed_memory())
                except BaseException as exc:
                    failures.append(exc)

            threads = [
                threading.Thread(target=reconcile, args=(runtime,))
                for runtime in runtimes
            ]
            try:
                for thread in threads:
                    thread.start()
                for thread in threads:
                    thread.join(timeout=10)
                self.assertFalse(any(thread.is_alive() for thread in threads))
                self.assertEqual(failures, [])
                self.assertEqual(
                    sorted(result["records_repaired"] for result in results),
                    [0, 2],
                )
                expected = {
                    "task:concurrent-reconcile-exec:concurrent-reconcile-task",
                    "execution:concurrent-reconcile-exec:final",
                }
                for runtime in runtimes:
                    records = runtime.memory.list(
                        execution_id="concurrent-reconcile-exec",
                    )
                    self.assertEqual({item.memory_id for item in records}, expected)
                self.assertEqual(
                    runtimes[0].reconcile_committed_memory(),
                    {
                        "commits_checked": 1,
                        "commits_complete": 1,
                        "records_repaired": 0,
                    },
                )
            finally:
                for runtime in runtimes:
                    runtime.close()


if __name__ == "__main__":
    unittest.main()
