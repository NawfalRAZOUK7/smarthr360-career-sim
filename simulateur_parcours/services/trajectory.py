"""Career trajectory simulation (Module 2 core feature).

Turns a skills-gap analysis into an explainable career projection:
success probability, estimated time-to-readiness, and 1/3/5-year
milestones (per the functional spec's "visualisation des opportunités
d'évolution à 1, 3 et 5 ans").

Deliberately transparent heuristics — every number can be explained in
a review — with optional enrichment from the bundled ML gap predictor
when its model file loads.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

# Assumed training velocity: one competency level per skill per year
# when actively training (the spec's internal-mobility assumption).
LEVELS_PER_YEAR = 1.0

HORIZONS = (1, 3, 5)


def _ml_insights(target, gaps) -> list[dict]:
    """Best-effort enrichment from the bundled gap-analysis model."""
    try:
        from .ml_gap_predictor import get_predictor

        predictor = get_predictor()
        if not getattr(predictor, "is_loaded", False):
            return []
        insights = []
        for g in gaps[:5]:
            pred = predictor.predict_niveau_requis(
                poste_nom=target.titre,
                domaine=target.departement or "General",
                categorie=g["skill"],
                niveau_actuel=max(1, g["current_level"]),
            )
            if pred:
                insights.append({"skill": g["skill"], **pred})
        return insights
    except Exception as exc:  # pragma: no cover - enrichment only
        logger.warning("ml gap predictor unavailable: %s", exc)
        return []


def simulate_trajectory(user, target, gap_result: dict) -> dict:
    """Project the user's path toward `target` from a gap analysis."""
    readiness = gap_result["readiness_percent"]
    gaps = gap_result["skills_gap"]

    mandatory_gap_levels = sum(
        g["gap"] for g in gaps if g["priority"] == "obligatoire"
    )
    max_gap = max((g["gap"] for g in gaps), default=0)

    # --- success probability (explainable formula) -------------------
    # base 25% + up to 60% from current readiness, minus 5% per missing
    # mandatory level, clamped to [5%, 95%].
    probability = 0.25 + 0.60 * (readiness / 100) - 0.05 * mandatory_gap_levels
    probability = round(max(0.05, min(0.95, probability)), 2)

    # --- time to readiness -------------------------------------------
    # limited by the deepest single gap (skills train in parallel),
    # stretched 20% per additional gapped skill beyond the first.
    stretch = 1 + 0.2 * max(0, len(gaps) - 1)
    years_to_ready = round(max_gap / LEVELS_PER_YEAR * stretch, 1) if gaps else 0.0

    # --- 1/3/5-year projections --------------------------------------
    projections = []
    for horizon in HORIZONS:
        if years_to_ready == 0:
            projected = 100
        else:
            projected = min(
                100, readiness + (100 - readiness) * min(1, horizon / years_to_ready)
            )
        projected = round(projected)
        if projected >= 100:
            milestone = f"Fully qualified for {target.titre}."
        elif projected >= 80:
            milestone = "Promotion-ready: apply for internal mobility."
        elif projected >= 50:
            milestone = "Core requirements in progress; seek stretch assignments."
        else:
            milestone = "Foundation phase: follow the recommended trainings."
        projections.append(
            {
                "horizon_years": horizon,
                "projected_readiness_percent": projected,
                "promotion_eligible": projected >= 80,
                "milestone": milestone,
            }
        )

    result = {
        "success_probability": probability,
        "estimated_years_to_ready": years_to_ready,
        "mandatory_gap_levels": mandatory_gap_levels,
        "projections": projections,
        "assumptions": {
            "training_velocity_levels_per_year": LEVELS_PER_YEAR,
            "parallel_training_stretch_per_extra_skill": 0.2,
            "promotion_threshold_percent": 80,
        },
    }

    ml = _ml_insights(target, gaps)
    if ml:
        result["ml_insights"] = ml
    return result
