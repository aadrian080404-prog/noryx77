import pytest
import tempfile
import threading
import time
import unittest

from .recovery import RecoveryController, RecoveryState


class RecoveryConcurrencyTests(unittest.TestCase):
    def test_independent_operations_overlap_within_configured_bound(self):
        recovery = RecoveryController(max_concurrent_operations=2)
        barrier = threading.Barrier(2, timeout=3)
        results = []
        failures = []

        def worker(value):
            try:
                results.append(recovery.run_concurrent_if_normal(
                    lambda: (barrier.wait(), value)[1],
                    expected_epoch=0,
                ))
            except Exception as exc:
                failures.append(exc)

        threads = [threading.Thread(target=worker, args=(value,)) for value in ("a", "b")]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=4)

        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertEqual(failures, [])
        self.assertCountEqual(results, ["a", "b"])
        self.assertEqual(recovery.active_operations, 0)

    def test_concurrency_bound_is_never_exceeded(self):
        recovery = RecoveryController(max_concurrent_operations=2)
        lock = threading.Lock()
        active = 0
        peak = 0
        two_active = threading.Event()
        release = threading.Event()
        errors = []

        def operation():
            nonlocal active, peak
            with lock:
                active += 1
                peak = max(peak, active)
                if active == 2:
                    two_active.set()
            if not release.wait(timeout=4):
                raise TimeoutError("test_release_timeout")
            with lock:
                active -= 1

        def worker():
            self._capture(
                errors,
                lambda: recovery.run_concurrent_if_normal(operation, expected_epoch=0),
            )

        threads = [threading.Thread(target=worker) for _ in range(3)]
        for thread in threads:
            thread.start()
        self.assertTrue(two_active.wait(timeout=2))
        self.assertEqual(recovery.active_operations, 2)
        release.set()
        for thread in threads:
            thread.join(timeout=4)

        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertEqual(errors, [])
        self.assertEqual(peak, 2)
        self.assertEqual(recovery.active_operations, 0)

    def test_transition_fences_new_work_and_waits_for_inflight_operation(self):
        recovery = RecoveryController(max_concurrent_operations=2)
        entered = threading.Event()
        release = threading.Event()
        operation_errors = []

        def operation():
            entered.set()
            if not release.wait(timeout=4):
                raise TimeoutError("test_release_timeout")
            return "finished"

        worker = threading.Thread(
            target=lambda: self._capture(
                operation_errors,
                lambda: recovery.run_concurrent_if_normal(operation, expected_epoch=0),
            )
        )
        worker.start()
        self.assertTrue(entered.wait(timeout=2))

        transition_errors = []
        transition = threading.Thread(
            target=lambda: self._capture(transition_errors, recovery.incident)
        )
        transition.start()

        deadline = time.monotonic() + 2
        while not recovery.transitioning and time.monotonic() < deadline:
            time.sleep(0.005)
        self.assertTrue(recovery.transitioning)
        self.assertEqual(recovery.active_operations, 1)
        with self.assertRaisesRegex(PermissionError, "recovery_transition_in_progress"):
            recovery.run_concurrent_if_normal(lambda: "must-not-run", expected_epoch=0)

        release.set()
        worker.join(timeout=3)
        transition.join(timeout=3)

        self.assertFalse(worker.is_alive())
        self.assertFalse(transition.is_alive())
        self.assertEqual(operation_errors, [])
        self.assertEqual(transition_errors, [])
        self.assertEqual(recovery.state, RecoveryState.INCIDENT)
        self.assertEqual(recovery.epoch, 1)
        self.assertEqual(recovery.active_operations, 0)
        with self.assertRaisesRegex(PermissionError, "recovery_state_denies_execution"):
            recovery.run_concurrent_if_normal(lambda: "must-not-run")

    def test_failed_operation_releases_admission_slot(self):
        recovery = RecoveryController(max_concurrent_operations=1)

        def fail():
            raise RuntimeError("expected_failure")

        with self.assertRaisesRegex(RuntimeError, "expected_failure"):
            recovery.run_concurrent_if_normal(fail, expected_epoch=0)

        self.assertEqual(recovery.active_operations, 0)
        self.assertEqual(
            recovery.run_concurrent_if_normal(lambda: "next", expected_epoch=0),
            "next",
        )


    def test_stale_epoch_is_rejected_after_verified_recovery_resume(self):
        recovery = RecoveryController(max_concurrent_operations=1)
        original_state, original_epoch = recovery.snapshot()
        self.assertEqual(original_state, RecoveryState.NORMAL)
        self.assertEqual(original_epoch, 0)

        recovery.incident()
        recovery.lockdown()
        recovery.trusted_only()
        recovery.recover()
        recovery.verify(True)
        recovery.resume()

        self.assertEqual(recovery.state, RecoveryState.NORMAL)
        self.assertEqual(recovery.epoch, 6)
        executed = []
        with self.assertRaisesRegex(PermissionError, "recovery_state_changed"):
            recovery.run_concurrent_if_normal(
                lambda: executed.append("must-not-run"),
                expected_epoch=original_epoch,
            )
        self.assertEqual(executed, [])
        self.assertEqual(recovery.active_operations, 0)

    def test_durable_close_waits_for_guarded_transaction_and_reopens_cleanly(self):
        with tempfile.TemporaryDirectory() as directory:
            path = directory + "/recovery.sqlite"
            recovery = RecoveryController(sqlite_path=path)
            entered = threading.Event()
            release = threading.Event()
            close_done = threading.Event()
            close_started = threading.Event()
            operation_errors = []
            close_errors = []

            def operation():
                entered.set()
                if not release.wait(timeout=4):
                    raise TimeoutError("test_release_timeout")
                return "committed"

            worker = threading.Thread(
                target=lambda: self._capture(
                    operation_errors,
                    lambda: recovery.run_if_normal(operation, expected_epoch=0),
                )
            )
            worker.start()
            self.assertTrue(entered.wait(timeout=2))

            def close_controller():
                close_started.set()
                try:
                    recovery.close()
                except Exception as exc:
                    close_errors.append(exc)
                finally:
                    close_done.set()

            closer = threading.Thread(target=close_controller)
            closer.start()
            self.assertTrue(close_started.wait(timeout=2))
            self.assertFalse(close_done.is_set())

            release.set()
            worker.join(timeout=3)
            closer.join(timeout=3)

            self.assertFalse(worker.is_alive())
            self.assertFalse(closer.is_alive())
            self.assertEqual(operation_errors, [])
            self.assertEqual(close_errors, [])
            with self.assertRaisesRegex(RuntimeError, "recovery_controller_closed"):
                recovery.snapshot()

            reopened = RecoveryController(sqlite_path=path)
            try:
                self.assertEqual(reopened.snapshot(), (RecoveryState.NORMAL, 0))
            finally:
                reopened.close()


    def test_durable_guard_serializes_transition_from_second_controller(self):
        with tempfile.TemporaryDirectory() as directory:
            path = directory + "/shared-recovery.sqlite"
            executor = RecoveryController(sqlite_path=path)
            responder = RecoveryController(sqlite_path=path)
            entered = threading.Event()
            release = threading.Event()
            transition_started = threading.Event()
            transition_lock_attempted = threading.Event()
            transition_done = threading.Event()
            operation_errors = []
            transition_errors = []

            def operation():
                entered.set()
                if not release.wait(timeout=4):
                    raise TimeoutError("test_release_timeout")
                return "effect_boundary_completed"

            worker = threading.Thread(
                target=lambda: self._capture(
                    operation_errors,
                    lambda: executor.run_if_normal(operation, expected_epoch=0),
                )
            )

            def transition():
                transition_started.set()
                try:
                    responder.incident()
                except Exception as exc:
                    transition_errors.append(exc)
                finally:
                    transition_done.set()

            changer = threading.Thread(target=transition)
            responder._db.set_trace_callback(
                lambda statement: transition_lock_attempted.set()
                if statement.strip().upper() == "BEGIN IMMEDIATE" else None
            )
            try:
                worker.start()
                self.assertTrue(entered.wait(timeout=2))
                changer.start()
                self.assertTrue(transition_started.wait(timeout=2))
                self.assertTrue(transition_lock_attempted.wait(timeout=2))
                self.assertFalse(transition_done.is_set())

                release.set()
                worker.join(timeout=3)
                changer.join(timeout=3)

                self.assertFalse(worker.is_alive())
                self.assertFalse(changer.is_alive())
                self.assertEqual(operation_errors, [])
                self.assertEqual(transition_errors, [])
                self.assertEqual(
                    responder.snapshot(),
                    (RecoveryState.INCIDENT, 1),
                )
                with self.assertRaisesRegex(PermissionError, "recovery_state_denies_execution"):
                    executor.run_if_normal(lambda: "must_not_run", expected_epoch=0)
            finally:
                release.set()
                if worker.ident is not None:
                    worker.join(timeout=3)
                if changer.ident is not None:
                    changer.join(timeout=3)
                responder.close()
                executor.close()

    @staticmethod
    def _capture(errors, callback):
        try:
            callback()
        except Exception as exc:
            errors.append(exc)


class RecoveryConfigurationBoundaryTests(unittest.TestCase):
    def test_concurrency_bound_rejects_bool_float_and_integer_subclass(self):
        class ExtendedInt(int):
            pass

        for value in (True, 1.0, ExtendedInt(2), 0, 257):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "invalid_recovery_concurrency_bound"):
                    RecoveryController(max_concurrent_operations=value)


class RecoveryWorkerAdapterAdmissionTests(unittest.TestCase):
    def test_worker_adapter_uses_bounded_concurrent_admission_for_in_memory_recovery(self):
        from .worker_execution import CanonicalWorkerAdapter

        recovery = RecoveryController(max_concurrent_operations=2)
        adapter = CanonicalWorkerAdapter(object(), recovery=recovery)
        barrier = threading.Barrier(2, timeout=3)
        results = []
        errors = []

        def worker(value):
            try:
                results.append(adapter._run_recovery_guarded(
                    lambda: (barrier.wait(), value)[1], expected_epoch=0,
                ))
            except Exception as exc:
                errors.append(exc)

        threads = [threading.Thread(target=worker, args=(value,)) for value in ("left", "right")]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=4)

        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertEqual(errors, [])
        self.assertCountEqual(results, ["left", "right"])
        self.assertEqual(recovery.active_operations, 0)

    def test_worker_adapter_keeps_durable_recovery_on_serialized_fence(self):
        import tempfile
        from pathlib import Path
        from .worker_execution import CanonicalWorkerAdapter

        with tempfile.TemporaryDirectory() as directory:
            recovery = RecoveryController(
                sqlite_path=str(Path(directory) / "worker-recovery.sqlite3"),
            )
            adapter = CanonicalWorkerAdapter(object(), recovery=recovery)
            self.assertTrue(recovery.durable)
            self.assertEqual(
                adapter._run_recovery_guarded(lambda: "durable", expected_epoch=0),
                "durable",
            )
            self.assertEqual(recovery.snapshot(), (RecoveryState.NORMAL, 0))
            recovery.close()


class RecoveryDurableAdmissionTests(unittest.TestCase):
    def test_sqlite_backed_controller_rejects_process_local_concurrent_admission(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            recovery = RecoveryController(
                max_concurrent_operations=2,
                sqlite_path=str(Path(directory) / "recovery.sqlite3"),
            )
            executed = []
            try:
                with self.assertRaisesRegex(
                    PermissionError,
                    "durable_concurrent_admission_unavailable",
                ):
                    recovery.run_concurrent_if_normal(
                        lambda: executed.append("must-not-run"),
                        expected_epoch=0,
                    )
                self.assertEqual(executed, [])
                self.assertEqual(recovery.active_operations, 0)
                self.assertEqual(recovery.snapshot(), (RecoveryState.NORMAL, 0))
            finally:
                recovery.close()


class RecoveryCrossControllerFenceTests(unittest.TestCase):
    def test_sqlite_write_fence_serializes_execution_with_other_controller_transition(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "shared-recovery.sqlite3")
            executor = RecoveryController(sqlite_path=path)
            responder = RecoveryController(sqlite_path=path)
            entered = threading.Event()
            release = threading.Event()
            execution_errors = []
            transition_errors = []

            def bounded_effect():
                entered.set()
                if not release.wait(timeout=4):
                    raise TimeoutError("test_release_timeout")
                return "effect-finished"

            worker = threading.Thread(
                target=lambda: self._capture(
                    execution_errors,
                    lambda: executor.run_if_normal(bounded_effect, expected_epoch=0),
                )
            )
            worker.start()
            self.assertTrue(entered.wait(timeout=2))

            transition = threading.Thread(
                target=lambda: self._capture(transition_errors, responder.incident)
            )
            transition.start()
            # The transition thread holds its own controller lock while it
            # waits for SQLite's BEGIN IMMEDIATE; querying its locked
            # transitioning property here would itself block. The held effect
            # guarantees the transition cannot finish until release.
            time.sleep(0.1)
            self.assertTrue(transition.is_alive())

            release.set()
            worker.join(timeout=3)
            transition.join(timeout=3)
            self.assertFalse(worker.is_alive())
            self.assertFalse(transition.is_alive())
            self.assertEqual(execution_errors, [])
            self.assertEqual(transition_errors, [])
            self.assertEqual(executor.snapshot(), (RecoveryState.INCIDENT, 1))
            self.assertEqual(responder.snapshot(), (RecoveryState.INCIDENT, 1))
            with self.assertRaisesRegex(PermissionError, "recovery_state_denies_execution"):
                executor.run_if_normal(lambda: "must-not-run", expected_epoch=0)
            executor.close()
            responder.close()

    @staticmethod
    def _capture(errors, callback):
        try:
            callback()
        except Exception as exc:
            errors.append(exc)


class RecoveryEpochInputValidationTests(unittest.TestCase):
    def test_epoch_guard_rejects_bool_float_negative_and_integer_subclass(self):
        class ExtendedInt(int):
            pass

        recovery = RecoveryController()
        executed = []
        for value in (True, 1.0, -1, ExtendedInt(0)):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "invalid_recovery_epoch"):
                    recovery.run_if_normal(
                        lambda: executed.append("must-not-run"),
                        expected_epoch=value,
                    )
                with self.assertRaisesRegex(ValueError, "invalid_recovery_epoch"):
                    recovery.run_concurrent_if_normal(
                        lambda: executed.append("must-not-run"),
                        expected_epoch=value,
                    )
        self.assertEqual(executed, [])
        self.assertEqual(recovery.active_operations, 0)
        self.assertEqual(recovery.snapshot(), (RecoveryState.NORMAL, 0))
        recovery.close()



@pytest.mark.parametrize(
    "path, message",
    [
        ("bad-" + chr(0xD800) + ".sqlite", "durable_recovery_path_invalid_unicode"),
        ("x" * 4097, "durable_recovery_path_invalid"),
    ],
)
def test_recovery_controller_rejects_malformed_or_oversized_sqlite_paths(path, message):
    with pytest.raises(ValueError, match=message):
        RecoveryController(sqlite_path=path)


class RecoveryTransactionOwnershipTests(unittest.TestCase):
    def test_durable_execution_rejects_and_preserves_caller_transaction(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            recovery = RecoveryController(sqlite_path=str(Path(directory) / "recovery-owner.sqlite3"))
            executed = []
            recovery._db.execute("BEGIN")
            try:
                with self.assertRaisesRegex(
                    PermissionError, "recovery_transaction_already_active",
                ):
                    recovery.run_if_normal(
                        lambda: executed.append("must-not-run"),
                        expected_epoch=0,
                    )
                self.assertTrue(recovery._db.in_transaction)
                self.assertEqual(executed, [])
            finally:
                if recovery._db.in_transaction:
                    recovery._db.execute("ROLLBACK")
                recovery.close()
            reopened = RecoveryController(sqlite_path=str(Path(directory) / "recovery-owner.sqlite3"))
            try:
                self.assertEqual(reopened.snapshot(), (RecoveryState.NORMAL, 0))
            finally:
                reopened.close()




class RecoveryShutdownFenceTests(unittest.TestCase):
    def test_close_fences_new_work_and_waits_for_inflight_operation(self):
        recovery = RecoveryController(max_concurrent_operations=2)
        entered = threading.Event()
        release = threading.Event()
        operation_errors = []
        close_errors = []

        def operation():
            entered.set()
            if not release.wait(timeout=4):
                raise TimeoutError("test_release_timeout")
            return "finished"

        worker = threading.Thread(
            target=lambda: RecoveryConcurrencyTests._capture(
                operation_errors,
                lambda: recovery.run_concurrent_if_normal(operation, expected_epoch=0),
            )
        )
        worker.start()
        self.assertTrue(entered.wait(timeout=2))

        closer = threading.Thread(
            target=lambda: RecoveryConcurrencyTests._capture(close_errors, recovery.close)
        )
        closer.start()
        deadline = time.monotonic() + 2
        while not recovery.transitioning and time.monotonic() < deadline:
            time.sleep(0.005)
        self.assertTrue(recovery.transitioning)
        self.assertEqual(recovery.active_operations, 1)
        with self.assertRaisesRegex(PermissionError, "recovery_transition_in_progress"):
            recovery.run_concurrent_if_normal(lambda: "must-not-run", expected_epoch=0)
        self.assertTrue(closer.is_alive())

        release.set()
        worker.join(timeout=3)
        closer.join(timeout=3)
        self.assertFalse(worker.is_alive())
        self.assertFalse(closer.is_alive())
        self.assertEqual(operation_errors, [])
        self.assertEqual(close_errors, [])
        self.assertEqual(recovery.active_operations, 0)
        with self.assertRaisesRegex(RuntimeError, "recovery_controller_closed"):
            recovery.snapshot()
        recovery.close()

    def test_close_waits_for_active_recovery_transition_before_closing(self):
        recovery = RecoveryController(max_concurrent_operations=1)
        entered = threading.Event()
        release = threading.Event()
        operation_errors = []
        transition_errors = []
        close_errors = []

        def operation():
            entered.set()
            if not release.wait(timeout=4):
                raise TimeoutError("test_release_timeout")
            return "finished"

        worker = threading.Thread(
            target=lambda: RecoveryConcurrencyTests._capture(
                operation_errors,
                lambda: recovery.run_concurrent_if_normal(operation, expected_epoch=0),
            )
        )
        worker.start()
        self.assertTrue(entered.wait(timeout=2))

        transition = threading.Thread(
            target=lambda: RecoveryConcurrencyTests._capture(
                transition_errors, recovery.incident,
            )
        )
        transition.start()
        deadline = time.monotonic() + 2
        while not recovery.transitioning and time.monotonic() < deadline:
            time.sleep(0.005)
        self.assertTrue(recovery.transitioning)
        self.assertEqual(recovery.active_operations, 1)

        closer = threading.Thread(
            target=lambda: RecoveryConcurrencyTests._capture(close_errors, recovery.close)
        )
        closer.start()
        time.sleep(0.05)
        self.assertTrue(transition.is_alive())
        self.assertTrue(closer.is_alive())
        with self.assertRaisesRegex(PermissionError, "recovery_transition_in_progress"):
            recovery.run_concurrent_if_normal(lambda: "must-not-run", expected_epoch=0)

        release.set()
        worker.join(timeout=3)
        transition.join(timeout=3)
        closer.join(timeout=3)

        self.assertFalse(worker.is_alive())
        self.assertFalse(transition.is_alive())
        self.assertFalse(closer.is_alive())
        self.assertEqual(operation_errors, [])
        self.assertEqual(transition_errors, [])
        self.assertEqual(close_errors, [])
        self.assertEqual(recovery.active_operations, 0)
        with self.assertRaisesRegex(RuntimeError, "recovery_controller_closed"):
            recovery.snapshot()

    def test_concurrent_close_calls_serialize_and_remain_idempotent(self):
        recovery = RecoveryController()
        close_errors = []
        start = threading.Barrier(3, timeout=3)

        def close_worker():
            start.wait()
            RecoveryConcurrencyTests._capture(close_errors, recovery.close)

        closers = [threading.Thread(target=close_worker) for _ in range(2)]
        for closer in closers:
            closer.start()
        start.wait()
        for closer in closers:
            closer.join(timeout=3)

        self.assertFalse(any(closer.is_alive() for closer in closers))
        self.assertEqual(close_errors, [])
        with self.assertRaisesRegex(RuntimeError, "recovery_controller_closed"):
            recovery.snapshot()


if __name__ == "__main__":
    unittest.main()
