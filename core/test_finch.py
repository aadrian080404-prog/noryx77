import unittest

from .finch import EventGraph, MachineInspiredAnalyzer, Observation


class MachineInspiredTests(unittest.TestCase):
    def obs(self, oid="o1", subject="system", severity=0.2, signal="normal"):
        return Observation(oid, 1.0, "test", subject, signal, severity)

    def test_relevance_is_deterministic_and_bounded(self):
        analyzer = MachineInspiredAnalyzer()
        items = (self.obs("b", severity=0.8, signal="database alert"), self.obs("a", severity=0.2))
        first = analyzer.rank_relevance(items, keywords=("database",))
        second = analyzer.rank_relevance(items, keywords=("database",))
        self.assertEqual(first, second)
        self.assertGreaterEqual(first[0].score, 0.0)
        self.assertLessEqual(first[0].score, 1.0)
        self.assertEqual(first[0].observation_id, "b")

    def test_anomaly_detection_is_fail_closed_on_empty_input(self):
        self.assertEqual(MachineInspiredAnalyzer().detect_anomalies(()), ())

    def test_forecast_groups_by_subject_and_is_bounded(self):
        analyzer = MachineInspiredAnalyzer()
        result = analyzer.forecast((self.obs("a", "x", 0.9), self.obs("b", "x", 0.7), self.obs("c", "y", 0.1)))
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0].subject, "x")
        self.assertEqual(result[0].evidence, ("a", "b"))
        self.assertLessEqual(result[0].likelihood, 1.0)
        self.assertEqual(result[0].calibration_status, "uncalibrated")
        self.assertEqual(result[0].score_semantics, "heuristic_severity_mean_not_probability")

    def test_extremely_large_integer_inputs_fail_closed_without_overflow(self):
        huge = 10 ** 1000
        with self.assertRaisesRegex(ValueError, "invalid_timestamp"):
            Observation("huge-time", huge, "test", "system", "signal", 0.1)
        with self.assertRaisesRegex(ValueError, "invalid_severity"):
            Observation("huge-severity", 1.0, "test", "system", "signal", huge)
        with self.assertRaisesRegex(ValueError, "invalid_anomaly_baseline"):
            MachineInspiredAnalyzer(anomaly_baseline=huge)
        with self.assertRaisesRegex(ValueError, "invalid_horizon"):
            MachineInspiredAnalyzer().forecast((self.obs(),), horizon=huge)

    def test_graph_digest_is_deterministic(self):
        graph = EventGraph(max_events=4)
        graph.add(self.obs("o1"), related_to=("device", "network"))
        graph.add(self.obs("o2"), related_to=("device",))
        snapshot = graph.snapshot()
        self.assertEqual(snapshot.digest, graph.snapshot().digest)
        self.assertIn(("o1", "device"), snapshot.edges)

    def test_graph_capacity_and_neighbor_bounds(self):
        graph = EventGraph(max_events=1, max_neighbors=1)
        graph.add(self.obs("o1"))
        with self.assertRaises(OverflowError):
            graph.add(self.obs("o2"))
        graph = EventGraph(max_events=2, max_neighbors=1)
        with self.assertRaises(ValueError):
            graph.add(self.obs("o1"), related_to=("a", "b"))

    def test_invalid_inputs_are_rejected(self):
        with self.assertRaises(ValueError):
            self.obs(severity=1.1)
        with self.assertRaises(ValueError):
            MachineInspiredAnalyzer().forecast((self.obs(),), horizon=0)
        with self.assertRaises(ValueError):
            MachineInspiredAnalyzer().analyze((self.obs(),) * 4097)


    def test_event_inputs_reject_hostile_text_and_numeric_subclasses(self):
        class HostileString(str):
            def strip(self, *args, **kwargs):
                raise AssertionError("hostile_strip_called")

        class ExtendedInt(int):
            pass

        class ExtendedFloat(float):
            pass

        with self.assertRaises(ValueError):
            Observation(HostileString("o1"), 1.0, "test", "system", "normal", 0.2)
        with self.assertRaises(ValueError):
            Observation("o1", ExtendedInt(1), "test", "system", "normal", 0.2)
        with self.assertRaises(ValueError):
            Observation("o1", 1.0, "test", "system", "normal", ExtendedFloat(0.2))
        with self.assertRaises(ValueError):
            EventGraph(max_events=ExtendedInt(10))
        with self.assertRaises(ValueError):
            MachineInspiredAnalyzer(anomaly_baseline=ExtendedFloat(0.5))

    def test_graph_and_forecast_reject_derived_authority_inputs(self):
        class ExtendedObservation(Observation):
            pass

        class ExtendedInt(int):
            pass

        graph = EventGraph()
        derived = ExtendedObservation("o1", 1.0, "test", "system", "normal", 0.2)
        with self.assertRaises(TypeError):
            graph.add(derived)
        with self.assertRaises(ValueError):
            MachineInspiredAnalyzer().forecast((self.obs(),), limit=ExtendedInt(2))

    def test_analysis_rejects_noncanonical_observation_batches(self):
        class ExtendedObservation(Observation):
            pass

        analyzer = MachineInspiredAnalyzer()
        with self.assertRaises(TypeError):
            analyzer.forecast([ExtendedObservation("x", 1.0, "test", "s", "signal", 0.2)])
        with self.assertRaises(TypeError):
            analyzer.detect_anomalies((self.obs(), object()))
        with self.assertRaises(TypeError):
            analyzer.rank_relevance(iter((self.obs(),)))
        with self.assertRaises(TypeError):
            analyzer.rank_relevance((self.obs(),), keywords=iter(("signal",)))

    def test_graph_add_validates_all_edges_before_mutation(self):
        graph = EventGraph(max_events=2, max_neighbors=2)
        with self.assertRaises(ValueError):
            graph.add(self.obs("invalid"), related_to=("valid-node", ""))
        self.assertEqual(graph.observations(), ())
        self.assertEqual(graph.snapshot().edges, ())


    def test_graph_rejects_duplicate_observation_identity_without_mutation(self):
        graph = EventGraph(max_events=3)
        graph.add(self.obs("same-id"), related_to=("existing-node",))
        before = graph.snapshot()
        with self.assertRaises(ValueError) as raised:
            graph.add(self.obs("same-id"), related_to=("new-node",))
        self.assertEqual(str(raised.exception), "duplicate_observation_id")
        self.assertEqual(graph.observations(), (self.obs("same-id"),))
        self.assertEqual(graph.snapshot(), before)


    def test_observation_rejects_malformed_unicode_with_stable_error(self):
        with self.assertRaisesRegex(ValueError, "invalid_text_unicode"):
            Observation(
                observation_id="bad-" + chr(0xD800),
                timestamp=1.0,
                source="sensor",
                subject="system",
                signal="event",
                severity=0.1,
            )


if __name__ == "__main__":
    unittest.main()


    def test_event_graph_serializes_concurrent_duplicate_publication(self):
        import threading

        graph = EventGraph(max_events=4)
        observation = self.obs("shared-observation")
        barrier = threading.Barrier(3)
        outcomes = []

        def publish():
            barrier.wait()
            try:
                graph.add(observation, related_to=("shared-node",))
                outcomes.append("accepted")
            except ValueError as exc:
                outcomes.append(str(exc))

        workers = [threading.Thread(target=publish) for _ in range(2)]
        for worker in workers:
            worker.start()
        barrier.wait()
        for worker in workers:
            worker.join(timeout=3)
        self.assertTrue(all(not worker.is_alive() for worker in workers))
        self.assertCountEqual(outcomes, ["accepted", "duplicate_observation_id"])
        self.assertEqual(graph.observations(), (observation,))
        snapshot = graph.snapshot()
        self.assertEqual(snapshot.nodes, ("shared-node", "shared-observation"))
        self.assertEqual(snapshot.edges, (("shared-observation", "shared-node"),))
