import pytest

from core.finch_calibration import CalibrationSample, FINCHScoreCalibrator


def training_samples():
    return tuple(
        [CalibrationSample(0.1, False, f"train-low-{i}") for i in range(10)]
        + [CalibrationSample(0.9, True, f"train-high-{i}") for i in range(10)]
    )


def holdout_samples():
    return tuple(
        [CalibrationSample(0.1, False, f"holdout-low-{i}") for i in range(5)]
        + [CalibrationSample(0.9, True, f"holdout-high-{i}") for i in range(5)]
    )


def test_finch_calibrator_requires_separate_holdout_before_validation():
    calibrator = FINCHScoreCalibrator(min_training_samples=20, min_holdout_samples=10)
    digest = calibrator.fit(training_samples())
    assert len(digest) == 64
    assert calibrator.status == "fit_unvalidated"
    assert calibrator.predict(0.1).probability == 0.0
    assert calibrator.predict(0.9).probability == 1.0
    assert calibrator.predict(0.1).status == "fit_unvalidated"

    result = calibrator.evaluate(holdout_samples())
    assert result.status == "holdout_brier_improved"
    assert result.calibrated_brier == 0.0
    assert calibrator.status == "validated"
    assert calibrator.predict(0.5).status == "validated"


def test_finch_isotonic_bands_are_monotonic():
    samples = tuple(
        CalibrationSample(score, outcome, f"e-{index}")
        for index, (score, outcome) in enumerate([
            (0.1, True), (0.2, False), (0.3, True), (0.4, False),
            (0.5, True), (0.6, True), (0.7, False), (0.8, True),
            (0.9, True), (1.0, False),
        ] * 2)
    )
    calibrator = FINCHScoreCalibrator(min_training_samples=20, min_holdout_samples=2)
    calibrator.fit(samples)
    probabilities = [band.probability for band in calibrator.bands]
    assert probabilities == sorted(probabilities)


def test_finch_calibration_rejects_single_class_training_data():
    samples = tuple(CalibrationSample(0.2, False, f"e-{i}") for i in range(20))
    calibrator = FINCHScoreCalibrator()
    with pytest.raises(ValueError, match="both_outcomes"):
        calibrator.fit(samples)


def test_finch_calibration_requires_unique_evidence_ids():
    samples = list(training_samples())
    samples[-1] = CalibrationSample(0.9, True, samples[0].evidence_id)
    with pytest.raises(ValueError, match="duplicate_calibration_evidence_id"):
        FINCHScoreCalibrator().fit(samples)


def test_finch_calibration_rejects_training_evidence_reused_as_holdout():
    calibrator = FINCHScoreCalibrator(min_training_samples=20, min_holdout_samples=10)
    training = training_samples()
    calibrator.fit(training)
    leaked_holdout = list(holdout_samples())
    leaked_holdout[0] = CalibrationSample(
        leaked_holdout[0].score,
        leaked_holdout[0].occurred,
        training[0].evidence_id,
    )
    with pytest.raises(ValueError, match="holdout_training_evidence_overlap"):
        calibrator.evaluate(tuple(leaked_holdout))


def test_finch_calibration_holdout_is_single_use_to_prevent_cherry_picking():
    calibrator = FINCHScoreCalibrator(min_training_samples=20, min_holdout_samples=10)
    calibrator.fit(training_samples())
    failed = tuple(
        [CalibrationSample(0.1, True, f"first-low-{i}") for i in range(5)]
        + [CalibrationSample(0.9, False, f"first-high-{i}") for i in range(5)]
    )
    result = calibrator.evaluate(failed)
    assert result.status == "not_validated"
    with pytest.raises(RuntimeError, match="calibration_holdout_already_consumed"):
        calibrator.evaluate(holdout_samples())
    assert calibrator.status == "not_validated"
    assert calibrator.evaluation == result


def test_finch_calibration_cannot_validate_without_holdout_improvement():
    calibrator = FINCHScoreCalibrator(min_training_samples=20, min_holdout_samples=10)
    calibrator.fit(training_samples())
    # The calibration fit is deliberately challenged by a reversed holdout.
    holdout = tuple(
        [CalibrationSample(0.1, True, f"reverse-low-{i}") for i in range(5)]
        + [CalibrationSample(0.9, False, f"reverse-high-{i}") for i in range(5)]
    )
    result = calibrator.evaluate(holdout)
    assert result.status == "not_validated"
    assert calibrator.status == "not_validated"


def test_finch_calibration_rejects_non_finite_scores():
    with pytest.raises(ValueError, match="invalid_calibration_score"):
        CalibrationSample(float("nan"), True, "bad-score")


def test_finch_forecast_is_not_promoted_to_probability_before_holdout_validation():
    from core.finch import Forecast

    calibrator = FINCHScoreCalibrator(min_training_samples=20, min_holdout_samples=10)
    calibrator.fit(training_samples())
    forecast = Forecast("infrastructure", 0.9, 24.0, ("observation-a",))
    with pytest.raises(PermissionError, match="validated_calibration_model_required"):
        calibrator.calibrate_forecast(forecast)

    calibrator.evaluate(holdout_samples())
    calibrated = calibrator.calibrate_forecast(forecast)
    assert calibrated.probability == 1.0
    assert calibrated.subject == "infrastructure"
    assert calibrated.horizon == 24.0
    assert calibrated.source_score_semantics == "heuristic_severity_mean_not_probability"
    assert calibrated.calibration_status == "validated"
    assert len(calibrated.model_digest) == 64


def test_finch_calibration_rejects_integer_overflow_at_construction_and_prediction():
    with pytest.raises(ValueError, match="invalid_calibration_score"):
        CalibrationSample(10 ** 1000, True, "huge-score")

    calibrator = FINCHScoreCalibrator(min_training_samples=20, min_holdout_samples=10)
    calibrator.fit(training_samples())
    with pytest.raises(ValueError, match="invalid_calibration_score"):
        calibrator.predict(10 ** 1000)


def test_finch_calibration_rejects_numeric_subclasses():
    class IntegerSubclass(int):
        pass

    with pytest.raises(ValueError, match="invalid_calibration_score"):
        CalibrationSample(IntegerSubclass(1), True, "subclass-score")


def test_finch_calibration_rejects_unencodable_evidence_id():
    with pytest.raises(ValueError, match="invalid_calibration_evidence_id"):
        CalibrationSample(0.5, True, "bad" + chr(0xD800))


def test_finch_calibration_rejects_string_subclass_evidence_id():
    class EvidenceId(str):
        pass

    with pytest.raises(ValueError, match="invalid_calibration_evidence_id"):
        CalibrationSample(0.5, True, EvidenceId("derived-id"))



def test_finch_calibration_rejects_derived_sample_and_sequence_types():
    class ExtendedSample(CalibrationSample):
        pass

    class HostileList(list):
        def __iter__(self):
            raise AssertionError("hostile_sequence_iterator_called")

    valid = training_samples()
    derived = tuple(
        [ExtendedSample(0.1, False, f"derived-low-{i}") for i in range(10)]
        + [CalibrationSample(0.9, True, f"derived-high-{i}") for i in range(10)]
    )
    calibrator = FINCHScoreCalibrator()
    with pytest.raises(TypeError, match="calibration_sample_required"):
        calibrator.fit(derived)
    with pytest.raises(TypeError, match="calibration_samples_sequence_required"):
        calibrator.fit(HostileList(valid))


def test_finch_calibration_rejects_integer_subclasses_for_sample_bounds():
    class ExtendedInt(int):
        pass

    with pytest.raises(ValueError, match="invalid_min_training_samples"):
        FINCHScoreCalibrator(min_training_samples=ExtendedInt(20))
    with pytest.raises(ValueError, match="invalid_min_holdout_samples"):
        FINCHScoreCalibrator(min_holdout_samples=ExtendedInt(10))



def test_finch_calibration_rejects_single_class_holdout_without_consuming_it():
    calibrator = FINCHScoreCalibrator(min_training_samples=20, min_holdout_samples=10)
    calibrator.fit(training_samples())
    one_class = tuple(
        CalibrationSample(0.1, False, f"holdout-only-negative-{i}")
        for i in range(10)
    )
    with pytest.raises(ValueError, match="holdout_requires_both_outcomes"):
        calibrator.evaluate(one_class)
    assert calibrator.status == "fit_unvalidated"
    # A valid independent holdout remains usable after a malformed evaluation attempt.
    assert calibrator.evaluate(holdout_samples()).status == "holdout_brier_improved"
