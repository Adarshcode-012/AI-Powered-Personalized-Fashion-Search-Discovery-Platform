import math
from dataclasses import dataclass
from typing import Optional


def _norm_cdf(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def _norm_ppf(p: float) -> float:
    """Calculate the inverse normal CDF using Acklam's rational approximation."""
    if not (0 < p < 1):
        raise ValueError("p must be in (0, 1)")
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00]
    p_low, p_high = 0.02425, 1 - 0.02425
    if p < p_low:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / \
               ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    if p <= p_high:
        q = p - 0.5
        r = q * q
        return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q / \
               (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1)
    q = math.sqrt(-2 * math.log(1 - p))
    return -(((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / \
            ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)


def wilson_interval(successes: int, n: int, alpha: float = 0.05) -> tuple:
    """Compute a Wilson interval for a single proportion."""
    if n == 0:
        return (None, None)
    z = _norm_ppf(1 - alpha / 2)
    p = successes / n
    denom = 1 + z**2 / n
    center = (p + z**2 / (2 * n)) / denom
    half_width = (z * math.sqrt((p * (1 - p) + z**2 / (4 * n)) / n)) / denom
    return (max(0.0, center - half_width), min(1.0, center + half_width))


@dataclass
class TwoProportionTestResult:
    control_n: int
    control_conversions: int
    control_rate: float
    control_ci_95: tuple
    treatment_n: int
    treatment_conversions: int
    treatment_rate: float
    treatment_ci_95: tuple
    absolute_lift: float
    relative_lift_pct: Optional[float]
    diff_ci_95: tuple
    z_stat: float
    p_value: float
    alpha: float
    significant: bool


def two_proportion_z_test(
    control_conversions: int, control_n: int,
    treatment_conversions: int, treatment_n: int,
    alpha: float = 0.05,
) -> TwoProportionTestResult:
    """Compare conversion rates using a pooled two-proportion z-test."""
    if control_n <= 0 or treatment_n <= 0:
        raise ValueError("control_n and treatment_n must both be > 0")

    p1 = control_conversions / control_n
    p2 = treatment_conversions / treatment_n
    pooled_p = (control_conversions + treatment_conversions) / (control_n + treatment_n)
    se_pooled = math.sqrt(pooled_p * (1 - pooled_p) * (1 / control_n + 1 / treatment_n))

    if se_pooled == 0:
        z_stat = 0.0
        p_value = 1.0
    else:
        z_stat = (p2 - p1) / se_pooled
        p_value = 2 * (1 - _norm_cdf(abs(z_stat)))

    se_unpooled = math.sqrt(p1 * (1 - p1) / control_n + p2 * (1 - p2) / treatment_n)
    z_crit = _norm_ppf(1 - alpha / 2)
    diff = p2 - p1
    diff_ci = (diff - z_crit * se_unpooled, diff + z_crit * se_unpooled)

    relative_lift_pct = (100.0 * diff / p1) if p1 > 0 else None

    return TwoProportionTestResult(
        control_n=control_n, control_conversions=control_conversions,
        control_rate=round(p1, 6), control_ci_95=wilson_interval(control_conversions, control_n),
        treatment_n=treatment_n, treatment_conversions=treatment_conversions,
        treatment_rate=round(p2, 6),
        treatment_ci_95=wilson_interval(treatment_conversions, treatment_n),
        absolute_lift=round(diff, 6),
        relative_lift_pct=round(relative_lift_pct, 2) if relative_lift_pct is not None else None,
        diff_ci_95=(round(diff_ci[0], 6), round(diff_ci[1], 6)),
        z_stat=round(z_stat, 4), p_value=round(p_value, 6), alpha=alpha,
        significant=p_value < alpha,
    )


def required_sample_size_per_arm(
    baseline_rate: float, minimum_detectable_effect_abs: float,
    alpha: float = 0.05, power: float = 0.8,
) -> int:
    """Estimate the per-arm sample size using the normal approximation."""
    if not (0 < baseline_rate < 1):
        raise ValueError("baseline_rate must be in (0, 1)")
    if minimum_detectable_effect_abs <= 0:
        raise ValueError("minimum_detectable_effect_abs must be > 0")

    p1 = baseline_rate
    p2 = baseline_rate + minimum_detectable_effect_abs
    p2 = min(max(p2, 1e-9), 1 - 1e-9)
    p_bar = (p1 + p2) / 2
    z_alpha = _norm_ppf(1 - alpha / 2)
    z_beta = _norm_ppf(power)

    numerator = (
        z_alpha * math.sqrt(2 * p_bar * (1 - p_bar))
        + z_beta * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))
    ) ** 2
    n = numerator / (minimum_detectable_effect_abs ** 2)
    return math.ceil(n)
