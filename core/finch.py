"""Bounded event-fusion and forecasting primitives inspired by fictional Machine-style architectures.

This module is intentionally defensive: it observes only events explicitly supplied by
trusted adapters, computes relevance/anomaly scores, and produces bounded hypotheses.
It does not identify people, bypass permissions, or perform surveillance by itself.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
import threading
from typing import Mapping, Sequence


MAX_ID = 256
MAX_TEXT = 4096
MAX_EVENTS = 4096
MAX_NEIGHBORS = 32


def _finite_number(value: object) -> bool:
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except (OverflowError, TypeError, ValueError):
        return False


def _text(value: str, limit: int = MAX_TEXT) -> str:
    if type(value) is not str or not value.strip():
        raise ValueError("invalid_text")
    try:
        encoded_length = len(value.encode("utf-8"))
    except UnicodeEncodeError:
        raise ValueError("invalid_text_unicode") from None
    if encoded_length > limit:
        raise ValueError("text_size_exceeded")
    return value


@dataclass(frozen=True)
class Observation:
    observation_id: str
    timestamp: float
    source: str
    subject: str
    signal: str
    severity: float = 0.0

    def __post_init__(self) -> None:
        _text(self.observation_id, MAX_ID)
        _text(self.source, MAX_ID)
        _text(self.subject, MAX_ID)
        _text(self.signal)
        if not _finite_number(self.timestamp):
            raise ValueError("invalid_timestamp")
        if not _finite_number(self.severity) or not 0.0 <= self.severity <= 1.0:
            raise ValueError("invalid_severity")


@dataclass(frozen=True)
class Relevance:
    observation_id: str
    score: float
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class Anomaly:
    observation_id: str
    score: float
    reason: str


@dataclass(frozen=True)
class Forecast:
    subject: str
    likelihood: float
    horizon: float
    evidence: tuple[str, ...]
    calibration_status: str = "uncalibrated"
    score_semantics: str = "heuristic_severity_mean_not_probability"


@dataclass(frozen=True)
class GraphSnapshot:
    nodes: tuple[str, ...]
    edges: tuple[tuple[str, str], ...]
    digest: str



def _observations(values: Sequence[Observation]) -> tuple[Observation, ...]:
    if type(values) not in (tuple, list):
        raise TypeError("observation_sequence_required")
    if len(values) > MAX_EVENTS:
        raise ValueError("observation_batch_exceeded")
    if any(type(item) is not Observation for item in values):
        raise TypeError("canonical_observation_required")
    return tuple(values)


class EventGraph:
    """Small temporal relationship graph with deterministic canonicalization."""

    def __init__(self, *, max_events: int = MAX_EVENTS, max_neighbors: int = MAX_NEIGHBORS):
        if type(max_events) is not int or max_events <= 0 or max_events > MAX_EVENTS:
            raise ValueError("invalid_max_events")
        if type(max_neighbors) is not int or max_neighbors <= 0 or max_neighbors > MAX_NEIGHBORS:
            raise ValueError("invalid_max_neighbors")
        self._max_events = max_events
        self._max_neighbors = max_neighbors
        self._observations: list[Observation] = []
        self._edges: set[tuple[str, str]] = set()
        self._lock = threading.RLock()

    def add(self, observation: Observation, *, related_to: Sequence[str] = ()) -> None:
        if type(observation) is not Observation:
            raise TypeError("observation_required")
        if type(related_to) not in (tuple, list):
            raise TypeError("related_node_sequence_required")
        related = tuple(dict.fromkeys(_text(node, MAX_ID) for node in related_to))
        if len(related) > self._max_neighbors:
            raise ValueError("too_many_related_nodes")
        # Duplicate/capacity checks and publication share one critical section:
        # concurrent producers cannot bypass uniqueness or partially interleave.
        with self._lock:
            if len(self._observations) >= self._max_events:
                raise OverflowError("event_graph_capacity")
            if any(item.observation_id == observation.observation_id for item in self._observations):
                raise ValueError("duplicate_observation_id")
            self._observations.append(observation)
            for node in related:
                self._edges.add((observation.observation_id, node))

    def observations(self) -> tuple[Observation, ...]:
        with self._lock:
            return tuple(self._observations)

    def snapshot(self) -> GraphSnapshot:
        with self._lock:
            nodes = tuple(sorted({o.observation_id for o in self._observations} | {b for _, b in self._edges}))
            edges = tuple(sorted(self._edges))
            payload = json.dumps({"nodes": nodes, "edges": edges}, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
            return GraphSnapshot(nodes, edges, hashlib.sha256(payload).hexdigest())


class MachineInspiredAnalyzer:
    """Defensive event-fusion engine: relevance -> anomaly -> bounded forecast."""

    def __init__(self, *, anomaly_baseline: float = 0.5):
        if not _finite_number(anomaly_baseline) or not 0.0 <= anomaly_baseline <= 1.0:
            raise ValueError("invalid_anomaly_baseline")
        self._baseline = float(anomaly_baseline)

    @staticmethod
    def rank_relevance(observations: Sequence[Observation], *, keywords: Sequence[str] = ()) -> tuple[Relevance, ...]:
        items = _observations(observations)
        if type(keywords) not in (tuple, list):
            raise TypeError("keyword_sequence_required")
        terms = tuple(_text(k, MAX_ID).casefold() for k in keywords)
        ranked = []
        for item in items:
            haystack = f"{item.source} {item.subject} {item.signal}".casefold()
            matches = tuple(term for term in terms if term in haystack)
            score = min(1.0, 0.7 * item.severity + 0.3 * (len(matches) / max(1, len(terms)))) if terms else item.severity
            reasons = (("keyword_match",) if matches else ()) + (("severity",) if item.severity > 0 else ())
            ranked.append(Relevance(item.observation_id, score, reasons))
        return tuple(sorted(ranked, key=lambda x: (-x.score, x.observation_id)))

    def detect_anomalies(self, observations: Sequence[Observation]) -> tuple[Anomaly, ...]:
        observations = _observations(observations)
        if not observations:
            return ()
        severities = [o.severity for o in observations]
        mean = sum(severities) / len(severities)
        variance = sum((x - mean) ** 2 for x in severities) / len(severities)
        std = math.sqrt(variance)
        result = []
        for item in observations:
            deviation = abs(item.severity - mean) / (std or 1.0)
            score = min(1.0, 0.5 * item.severity + 0.5 * min(1.0, deviation / 3.0))
            if score >= self._baseline:
                result.append(Anomaly(item.observation_id, score, "severity_deviation"))
        return tuple(sorted(result, key=lambda x: (-x.score, x.observation_id)))

    def forecast(self, observations: Sequence[Observation], *, horizon: float = 3600.0, limit: int = 8) -> tuple[Forecast, ...]:
        if not _finite_number(horizon) or horizon <= 0:
            raise ValueError("invalid_horizon")
        if type(limit) is not int or not 1 <= limit <= 8:
            raise ValueError("invalid_forecast_limit")
        observations = _observations(observations)
        by_subject: dict[str, list[Observation]] = {}
        for item in observations:
            by_subject.setdefault(item.subject, []).append(item)
        forecasts = []
        for subject, items in by_subject.items():
            likelihood = min(1.0, sum(i.severity for i in items) / max(1, len(items)))
            evidence = tuple(i.observation_id for i in sorted(items, key=lambda x: (-x.severity, x.observation_id))[:4])
            forecasts.append(Forecast(subject, likelihood, float(horizon), evidence))
        return tuple(sorted(forecasts, key=lambda x: (-x.likelihood, x.subject))[:limit])

    def analyze(self, observations: Sequence[Observation], *, keywords: Sequence[str] = (), horizon: float = 3600.0) -> Mapping[str, tuple]:
        bounded = _observations(observations)
        return {
            "relevance": self.rank_relevance(bounded, keywords=keywords),
            "anomalies": self.detect_anomalies(bounded),
            "forecasts": self.forecast(bounded, horizon=horizon),
        }
