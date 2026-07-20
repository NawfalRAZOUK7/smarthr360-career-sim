"""Skills-gap computation (shared by the skills-gap and simulation APIs).

Cross-service: current skills come from smarthr360-core-hr (token
pass-through), market demand from future-skills (best-effort), gap
analysis against local CompetencePoste requirements. Matching uses the
canonical platform skill codes (ADR-007) with name fallback.
"""

from __future__ import annotations

from ..clients import CoreHRClient, FutureSkillsClient, ServiceError  # noqa: F401
from ..models import CompetencePoste, RecommandationFormation

# core-hr levels are 1..4 (Beginner..Expert); local scale is 0..5
CORE_HR_LEVEL_TO_LOCAL = {1: 1, 2: 2, 3: 4, 4: 5}


def skill_key(code: str | None, name: str | None) -> str:
    """Canonical matching key: platform skill code when available, else
    lowercased name (fallback for data predating the shared taxonomy)."""
    if code:
        return f"code:{str(code).strip().upper()}"
    return f"name:{str(name or '').strip().lower()}"


def _current_levels(user, core_hr_skills) -> dict[str, int]:
    levels: dict[str, int] = {}

    def bump(code, name, level):
        for key in {skill_key(code, name), skill_key(None, name)}:
            levels[key] = max(levels.get(key, 0), level)

    for item in core_hr_skills:
        skill = item.get("skill") or {}
        level = CORE_HR_LEVEL_TO_LOCAL.get(item.get("level"), 0)
        if skill.get("name") or skill.get("code"):
            bump(skill.get("code"), skill.get("name"), level)
    for comp in user.competence_set.all():
        bump(comp.code, comp.nom, comp.niveauActuel or 0)
    return levels


def _demand_label(signal) -> str | None:
    if not signal:
        return None
    for key in ("demand_level", "prediction", "trend", "label"):
        if signal.get(key):
            return str(signal[key])
    return "predicted"


def _recommendations(user, target, gaps) -> list[dict]:
    existing = RecommandationFormation.objects.filter(
        user=user, poste_cible=target
    ).order_by("-score_pertinence")[:10]
    if existing:
        return [
            {
                "title": r.titre,
                "platform": r.plateforme,
                "url": r.url,
                "level": r.niveau,
                "priority": r.priorite,
                "targets": r.competences_cibles,
            }
            for r in existing
        ]
    return [
        {
            "title": f"Training path: {g['skill']} "
                     f"(level {g['current_level']} → {g['required_level']})",
            "platform": "internal-catalog",
            "url": "",
            "level": target.niveau,
            "priority": g["priority"],
            "targets": [g["skill"]],
        }
        for g in gaps
        if g["priority"] == "obligatoire"
    ]


def compute_skills_gap(user, target, token: str) -> dict:
    """Full skills-gap analysis for `user` against `target` position.

    Raises ServiceError when core-hr is unreachable (the caller decides
    the HTTP semantics). future-skills is best-effort enrichment.
    """
    # Normal mobility uses the caller-scoped endpoint. Succession evaluates
    # projected candidate users (which intentionally have no platform_role),
    # so HR can request that employee explicitly.
    employee_id = getattr(user, "employee_profile_id", None)
    core_hr_skills = CoreHRClient(token).get_my_employee_skills(employee_id)
    current_levels = _current_levels(user, core_hr_skills)
    demand = FutureSkillsClient(token).get_demand_signals()

    requirements = CompetencePoste.objects.filter(poste=target).select_related(
        "competence"
    )
    gaps, met = [], []
    for req in requirements:
        name = req.competence.nom
        code = req.competence.code
        current = current_levels.get(skill_key(code, name))
        if current is None:
            current = current_levels.get(skill_key(None, name), 0)
        entry = {
            "skill": name,
            "skill_code": code,
            "required_level": req.niveau_requis,
            "current_level": current,
            "priority": req.priorite,
            "market_demand": _demand_label(
                demand.get(f"code:{(code or '').strip().upper()}")
                or demand.get(f"name:{name.strip().lower()}")
                # legacy name-keyed dicts (older mocks/deploys)
                or demand.get(name.strip().lower())
            ),
        }
        if current >= req.niveau_requis:
            met.append(entry)
        else:
            entry["gap"] = req.niveau_requis - current
            gaps.append(entry)

    gaps.sort(key=lambda g: (g["priority"] != "obligatoire", -g["gap"]))
    readiness = round(100 * len(met) / max(len(met) + len(gaps), 1))

    return {
        "target_position": {
            "id": target.id,
            "title": target.titre,
            "level": target.niveau,
            "department": target.departement,
        },
        "readiness_percent": readiness,
        "skills_met": met,
        "skills_gap": gaps,
        "recommendations": _recommendations(user, target, gaps),
        "sources": {
            "identity": "smarthr360-auth (RS256 claims)",
            "current_skills": "smarthr360-core-hr",
            "market_demand": "smarthr360_m3_future_skills"
            if demand
            else "unavailable",
        },
    }
