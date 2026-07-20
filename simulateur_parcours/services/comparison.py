"""Multi-target career comparison + readiness banding.

New decision-support capability: given several target positions, run the
existing gap + trajectory services for each and rank them so an employee can
see which move is most reachable. Reuses the existing cross-service gap
analysis (which already consumes core-hr) — nothing duplicated.

``readiness_band`` is a pure helper shared by the simulate and compare paths.
"""

from __future__ import annotations

from .skills_gap import compute_skills_gap
from .trajectory import simulate_trajectory


def readiness_band(readiness_percent: float) -> str:
    if readiness_percent >= 90:
        return "READY"
    if readiness_percent >= 70:
        return "CLOSE"
    if readiness_percent >= 40:
        return "DEVELOPING"
    return "FAR"


def compare_targets(user, targets, token: str) -> list[dict]:
    """Return one ranked entry per target (most reachable first)."""
    rows = []
    for target in targets:
        gap = compute_skills_gap(user, target, token)
        trajectory = simulate_trajectory(user, target, gap)
        readiness = gap["readiness_percent"]
        rows.append(
            {
                "target_position_id": target.id,
                "target_position": target.titre,
                "department": target.departement,
                "readiness_percent": readiness,
                "readiness_band": readiness_band(readiness),
                "success_probability": trajectory["success_probability"],
                "estimated_years_to_ready": trajectory["estimated_years_to_ready"],
                "missing_skills": len(gap.get("skills_gap", [])),
                "missing_skill_names": [item["skill"] for item in gap.get("skills_gap", [])],
            }
        )

    # Rank: highest readiness, then highest success probability, then soonest.
    rows.sort(
        key=lambda r: (
            r["readiness_percent"],
            r["success_probability"],
            -(r["estimated_years_to_ready"] or 99),
        ),
        reverse=True,
    )
    for i, row in enumerate(rows, start=1):
        row["rank"] = i
    return rows
