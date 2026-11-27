from typing import Optional
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models.experiment import Experiment
from app.services.experiment_stats import two_proportion_z_test

PRIMARY_METRIC_OUTCOME_EVENT = {
    "search_to_purchase_conversion": "purchase",
    "typeahead_ctr": "click",
    "suggestion_ctr": "click",
}


def _exposure_counts(session: Session, experiment_id: str, outcome_event_type: str) -> dict:
    """Count exposed sessions and post-exposure conversions by variant."""
    rows = session.execute(text("""
        WITH exposures AS (
          SELECT DISTINCT variant, session_id, min(timestamp) OVER (
                    PARTITION BY variant, session_id) AS exposed_at
          FROM experiment_exposures
          WHERE experiment_id = :experiment_id AND session_id IS NOT NULL
        ),
        converted AS (
          SELECT DISTINCT e.variant, e.session_id
          FROM exposures e
          JOIN events ev ON ev.session_id = e.session_id
          WHERE ev.event_type = :outcome_event_type AND ev.timestamp >= e.exposed_at
        )
        SELECT
          e.variant,
          count(DISTINCT e.session_id) AS n,
          count(DISTINCT c.session_id) AS conversions
        FROM exposures e
        LEFT JOIN converted c ON c.variant = e.variant AND c.session_id = e.session_id
        GROUP BY e.variant
    """), {"experiment_id": experiment_id, "outcome_event_type": outcome_event_type}).mappings().all()
    return {r["variant"]: {"n": r["n"], "conversions": r["conversions"]} for r in rows}


def _guardrails(session: Session, experiment_id: str) -> dict:
    """Measure zero-result rate and click position for exposed sessions."""
    rows = session.execute(text("""
        WITH exposures AS (
          SELECT DISTINCT variant, session_id
          FROM experiment_exposures
          WHERE experiment_id = :experiment_id AND session_id IS NOT NULL
        ),
        search_ev AS (
          SELECT ex.variant, s.session_id,
                 (s.metadata->>'result_count')::int AS result_count
          FROM exposures ex
          JOIN events s ON s.session_id = ex.session_id AND s.event_type = 'search'
        )
        SELECT
          variant,
          count(*) AS searches,
          count(*) FILTER (WHERE result_count = 0) AS zero_result_searches,
          round(100.0 * count(*) FILTER (WHERE result_count = 0)
                / NULLIF(count(*), 0), 2) AS zero_result_rate_pct
        FROM search_ev
        GROUP BY variant
    """), {"experiment_id": experiment_id}).mappings().all()
    return {r["variant"]: dict(r) for r in rows}


def _decide(primary_significant: bool, primary_lift_positive: bool,
            guardrails: dict, control_variant: str, treatment_variant: str) -> tuple:
    control_zr = guardrails.get(control_variant, {}).get("zero_result_rate_pct")
    treatment_zr = guardrails.get(treatment_variant, {}).get("zero_result_rate_pct")
    guardrail_violation = None
    if control_zr is not None and treatment_zr is not None and treatment_zr - control_zr > 2.0:
        guardrail_violation = (
            f"Treatment zero-result rate ({treatment_zr}%) is more than 2 points worse "
            f"than control ({control_zr}%)."
        )

    if not primary_significant:
        return "inconclusive", (
            "Primary metric difference is not statistically significant at the "
            "configured alpha — insufficient evidence to ship or reject."
        )
    if not primary_lift_positive:
        return "do_not_ship", "Primary metric is significantly WORSE for treatment."
    if guardrail_violation:
        return "do_not_ship", f"Primary metric improved significantly, but: {guardrail_violation}"
    return "ship", "Primary metric improved significantly with no guardrail violation detected."


def compute_results(session: Session, experiment_id: str) -> dict:
    experiment = session.query(Experiment).filter_by(experiment_id=experiment_id).first()
    if experiment is None:
        return {"error": f"Experiment '{experiment_id}' not found."}

    outcome_event_type = PRIMARY_METRIC_OUTCOME_EVENT.get(experiment.primary_metric)
    if outcome_event_type is None:
        return {"error": f"No outcome-event mapping for primary_metric "
                          f"'{experiment.primary_metric}' — see "
                          f"experiment_results.PRIMARY_METRIC_OUTCOME_EVENT."}

    counts = _exposure_counts(session, experiment_id, outcome_event_type)
    control = counts.get(experiment.control_variant, {"n": 0, "conversions": 0})
    treatment = counts.get(experiment.treatment_variant, {"n": 0, "conversions": 0})

    guardrails = _guardrails(session, experiment_id)

    result = {
        "experiment_id": experiment_id,
        "name": experiment.name,
        "hypothesis": experiment.hypothesis,
        "status": experiment.status,
        "primary_metric": experiment.primary_metric,
        "control_variant": experiment.control_variant,
        "treatment_variant": experiment.treatment_variant,
        "control_n": control["n"],
        "control_conversions": control["conversions"],
        "treatment_n": treatment["n"],
        "treatment_conversions": treatment["conversions"],
        "guardrails": guardrails,
        "is_synthetic_demo_data": True,
        "data_note": (
            "Exposure and outcome data reflect this environment's demo/synthetic "
            "traffic (see docs/experimentation.md 'Synthetic experiment data'), "
            "not real user behavior. The statistical computation itself is real."
        ),
    }

    if control["n"] == 0 or treatment["n"] == 0:
        result["statistics"] = None
        result["decision"] = "inconclusive"
        result["decision_reasoning"] = (
            "At least one variant has zero exposed sessions — no experiment traffic "
            "has been recorded yet. Run search/typeahead requests with "
            "experiment_id set, or the demo simulation script, before requesting results."
        )
        return result

    stats_result = two_proportion_z_test(
        control["conversions"], control["n"], treatment["conversions"], treatment["n"],
    )
    decision, reasoning = _decide(
        stats_result.significant, stats_result.absolute_lift > 0,
        guardrails, experiment.control_variant, experiment.treatment_variant,
    )
    result["statistics"] = {
        "control_rate": stats_result.control_rate,
        "control_ci_95": stats_result.control_ci_95,
        "treatment_rate": stats_result.treatment_rate,
        "treatment_ci_95": stats_result.treatment_ci_95,
        "absolute_lift": stats_result.absolute_lift,
        "relative_lift_pct": stats_result.relative_lift_pct,
        "diff_ci_95": stats_result.diff_ci_95,
        "z_stat": stats_result.z_stat,
        "p_value": stats_result.p_value,
        "alpha": stats_result.alpha,
        "significant": stats_result.significant,
    }
    result["decision"] = decision
    result["decision_reasoning"] = reasoning
    return result
