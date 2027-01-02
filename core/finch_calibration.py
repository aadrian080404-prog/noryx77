"""Evidence-bound empirical calibration for FINCH heuristic scores.

The fitter maps a bounded heuristic score to observed frequencies using
isotonic regression. A separate holdout set is required before the model is
labelled validated. This is not a guarantee of future calibration.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
from typing import Sequence


def _finite_probability(value: object) -> float:
    if type(value) not in {int, float}:
        raise ValueError("invalid_calibration_score")
    try:
        number = float(value)
    except (OverflowError, TypeError, ValueError):
        raise ValueError("invalid_calibration_score") from None
    if not math.isfinite(number) or not 0.0 <= number <= 1.0:
        raise ValueError("invalid_calibration_score")
    return number


@dataclass(frozen=True)
class CalibrationSample:
    score: float
    occurred: bool
    evidence_id: str

    def __post_init__(self) -> None:
        _finite_probability(self.score)
        if not isinstance(self.occurred, bool):
            raise ValueError("invalid_calibration_outcome")
        if type(self.evidence_id) is not str:
            raise ValueError("invalid_calibration_evidence_id")
        try:
            encoded_evidence_id = self.evidence_id.encode("utf-8", errors="strict")
        except UnicodeEncodeError:
            raise ValueError("invalid_calibration_evidence_id") from None
        if not self.evidence_id.strip() or len(encoded_evidence_id) > 256:
            raise ValueError("invalid_calibration_evidence_id")


@dataclass(frozen=True)
class CalibrationBand:
    upper_score: float
    probability: float
    sample_count: int


@dataclass(frozen=True)
class CalibratedScore:
    probability: float
    model_digest: str
    status: str


@dataclass(frozen=True)
class CalibrationEvaluation:
    status: str
    calibrated_brier: float
    raw_score_brier: float
    base_rate_brier: float
    sample_count: int
    holdout_digest: str


@dataclass(frozen=True)
class CalibratedForecast:
    subject: str
    probability: float
    horizon: float
    evidence: tuple[str, ...]
    model_digest: str
    calibration_status: str
    source_score_semantics: str


class FINCHScoreCalibrator:
    """Isotonic score mapper with a separate, evidence-digested holdout gate."""

    def __init__(self, *, min_training_samples: int = 20, min_holdout_samples: int = 10) -> None:
        for value, name in (
            (min_training_samples, "min_training_samples"),
            (min_holdout_samples, "min_holdout_samples"),
        ):
            if type(value) is not int or value < 2:
                raise ValueError(f"invalid_{name}")
        self.min_training_samples = min_training_samples
        self.min_holdout_samples = min_holdout_samples
        self._bands: tuple[CalibrationBand, ...] = ()
        self._model_digest = ""
        self._status = "unfitted"
        self._evaluation: CalibrationEvaluation | None = None
        self._training_evidence_ids: frozenset[str] = frozenset()

    @staticmethod
    def _dataset_digest(samples: Sequence[CalibrationSample]) -> str:
        payload = [
            {"score": float(item.score), "occurred": item.occurred, "evidence_id": item.evidence_id}
            for item in samples
        ]
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        return hashlib.sha256(canonical).hexdigest()

    @staticmethod
    def _validate_samples(samples: Sequence[CalibrationSample], minimum: int) -> tuple[CalibrationSample, ...]:
        if type(samples) not in (tuple, list):
            raise TypeError("calibration_samples_sequence_required")
        if len(samples) < minimum:
            raise ValueError("insufficient_calibration_samples")
        if any(type(item) is not CalibrationSample for item in samples):
            raise TypeError("calibration_sample_required")
        ids = [item.evidence_id for item in samples]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate_calibration_evidence_id")
        return tuple(samples)

    def fit(self, samples: Sequence[CalibrationSample]) -> str:
        data = self._validate_samples(samples, self.min_training_samples)
        if len({item.occurred for item in data}) < 2:
            raise ValueError("calibration_requires_both_outcomes")

        ordered = sorted(data, key=lambda item: (float(item.score), item.evidence_id))
        # Aggregate identical scores before applying the pool-adjacent-violators
        # algorithm, preserving monotonic empirical event frequencies.
        blocks: list[dict[str, float]] = []
        for item in ordered:
            score = float(item.score)
            if blocks and blocks[-1]["score"] == score:
                blocks[-1]["count"] += 1
                blocks[-1]["positive"] += int(item.occurred)
            else:
                blocks.append({"score": score, "upper": score, "count": 1, "positive": int(item.occurred)})

        index = 0
        while index < len(blocks) - 1:
            left, right = blocks[index], blocks[index + 1]
            left_rate = left["positive"] / left["count"]
            right_rate = right["positive"] / right["count"]
            if left_rate <= right_rate:
                index += 1
                continue
            merged = {
                "score": left["score"],
                "upper": right["upper"],
                "count": left["count"] + right["count"],
                "positive": left["positive"] + right["positive"],
            }
            blocks[index:index + 2] = [merged]
            index = max(0, index - 1)

        self._bands = tuple(
            CalibrationBand(
                upper_score=float(block["upper"]),
                probability=float(block["positive"] / block["count"]),
                sample_count=int(block["count"]),
            )
            for block in blocks
        )
        training_digest = self._dataset_digest(data)
        model_payload = {
            "training_digest": training_digest,
            "bands": [
                {"upper_score": band.upper_score, "probability": band.probability, "sample_count": band.sample_count}
                for band in self._bands
            ],
        }
        self._model_digest = hashlib.sha256(
            json.dumps(model_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        self._status = "fit_unvalidated"
        self._evaluation = None
        self._training_evidence_ids = frozenset(item.evidence_id for item in data)
        return self._model_digest

    def predict(self, score: float) -> CalibratedScore:
        if not self._bands:
            raise RuntimeError("calibrator_not_fitted")
        value = _finite_probability(score)
        band = next((item for item in self._bands if value <= item.upper_score), self._bands[-1])
        return CalibratedScore(band.probability, self._model_digest, self._status)

    def calibrate_forecast(self, forecast) -> CalibratedForecast:
        """Convert a FINCH heuristic score only after independent holdout validation."""
        from .finch import Forecast

        if not isinstance(forecast, Forecast):
            raise TypeError("finch_forecast_required")
        if self._status != "validated":
            raise PermissionError("validated_calibration_model_required")
        calibrated = self.predict(forecast.likelihood)
        return CalibratedForecast(
            subject=forecast.subject,
            probability=calibrated.probability,
            horizon=forecast.horizon,
            evidence=forecast.evidence,
            model_digest=calibrated.model_digest,
            calibration_status=self._status,
            source_score_semantics=forecast.score_semantics,
        )

    def evaluate(self, holdout: Sequence[CalibrationSample]) -> CalibrationEvaluation:
        if not self._bands:
            raise RuntimeError("calibrator_not_fitted")
        if self._evaluation is not None:
            # One fit gets one sealed holdout decision. Repeated evaluation
            # would let callers cherry-pick a favourable validation set.
            raise RuntimeError("calibration_holdout_already_consumed")
        data = self._validate_samples(holdout, self.min_holdout_samples)
        if self._training_evidence_ids.intersection(item.evidence_id for item in data):
            raise ValueError("holdout_training_evidence_overlap")
        if len({item.occurred for item in data}) < 2:
            raise ValueError("holdout_requires_both_outcomes")
        base_rate = sum(item.occurred for item in data) / len(data)
        calibrated = sum((self.predict(item.score).probability - int(item.occurred)) ** 2 for item in data) / len(data)
        raw = sum((float(item.score) - int(item.occurred)) ** 2 for item in data) / len(data)
        baseline = sum((base_rate - int(item.occurred)) ** 2 for item in data) / len(data)
        status = "holdout_brier_improved" if calibrated < baseline else "not_validated"
        digest = self._dataset_digest(data)
        result = CalibrationEvaluation(status, calibrated, raw, baseline, len(data), digest)
        self._evaluation = result
        self._status = "validated" if status == "holdout_brier_improved" else "not_validated"
        return result

    @property
    def bands(self) -> tuple[CalibrationBand, ...]:
        return self._bands

    @property
    def status(self) -> str:
        return self._status

    @property
    def evaluation(self) -> CalibrationEvaluation | None:
        return self._evaluation
