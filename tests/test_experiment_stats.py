import math
import pytest

from app.services.experiment_stats import (
    two_proportion_z_test, wilson_interval, required_sample_size_per_arm,
    _norm_cdf, _norm_ppf,
)


def test_norm_cdf_known_values():
    assert _norm_cdf(0) == pytest.approx(0.5, abs=1e-9)
    assert _norm_cdf(1.959964) == pytest.approx(0.975, abs=1e-5)
    assert _norm_cdf(-1.959964) == pytest.approx(0.025, abs=1e-5)


def test_norm_ppf_known_values():
    assert _norm_ppf(0.975) == pytest.approx(1.959964, abs=1e-5)
    assert _norm_ppf(0.5) == pytest.approx(0.0, abs=1e-9)
    assert _norm_ppf(0.8) == pytest.approx(0.8416212, abs=1e-5)


def test_norm_ppf_rejects_out_of_range():
    with pytest.raises(ValueError):
        _norm_ppf(0)
    with pytest.raises(ValueError):
        _norm_ppf(1)


def test_two_proportion_z_test_matches_statsmodels_reference():
    result = two_proportion_z_test(100, 1000, 130, 1000)
    assert abs(result.z_stat) == pytest.approx(2.102740605622114, abs=1e-4)
    assert result.p_value == pytest.approx(0.03548845046647471, abs=1e-4)
    assert result.control_rate == pytest.approx(0.10)
    assert result.treatment_rate == pytest.approx(0.13)
    assert result.absolute_lift == pytest.approx(0.03)
    assert result.relative_lift_pct == pytest.approx(30.0)
    assert result.significant is True


def test_two_proportion_z_test_not_significant_for_identical_rates():
    result = two_proportion_z_test(100, 1000, 100, 1000)
    assert result.z_stat == pytest.approx(0.0, abs=1e-9)
    assert result.p_value == pytest.approx(1.0, abs=1e-9)
    assert result.significant is False
    assert result.absolute_lift == pytest.approx(0.0)


def test_two_proportion_z_test_symmetry():
    a = two_proportion_z_test(80, 1000, 120, 1000)
    b = two_proportion_z_test(120, 1000, 80, 1000)
    assert a.z_stat == pytest.approx(-b.z_stat, abs=1e-9)
    assert a.absolute_lift == pytest.approx(-b.absolute_lift, abs=1e-9)
    assert a.p_value == pytest.approx(b.p_value, abs=1e-9)
    assert a.significant == b.significant


def test_two_proportion_z_test_rejects_zero_n():
    with pytest.raises(ValueError):
        two_proportion_z_test(0, 0, 10, 100)


def test_wilson_interval_matches_reference():
    lo, hi = wilson_interval(100, 1000)
    assert lo == pytest.approx(0.08290944359309571, abs=1e-6)
    assert hi == pytest.approx(0.1201519631953484, abs=1e-6)


def test_wilson_interval_zero_n_returns_none():
    assert wilson_interval(0, 0) == (None, None)


def test_wilson_interval_bounds_stay_within_0_and_1():
    lo, hi = wilson_interval(1, 2)
    assert 0.0 <= lo <= hi <= 1.0


def test_required_sample_size_matches_known_rule_of_thumb():
    n = required_sample_size_per_arm(0.10, 0.02, alpha=0.05, power=0.8)
    assert 3800 <= n <= 3900


def test_required_sample_size_increases_as_mde_shrinks():
    n_large_effect = required_sample_size_per_arm(0.10, 0.05)
    n_small_effect = required_sample_size_per_arm(0.10, 0.01)
    assert n_small_effect > n_large_effect


def test_required_sample_size_rejects_invalid_inputs():
    with pytest.raises(ValueError):
        required_sample_size_per_arm(0, 0.01)
    with pytest.raises(ValueError):
        required_sample_size_per_arm(1, 0.01)
    with pytest.raises(ValueError):
        required_sample_size_per_arm(0.1, 0)
