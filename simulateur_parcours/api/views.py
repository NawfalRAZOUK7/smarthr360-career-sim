"""Career-sim REST APIs (platform-auth, cross-service).

Flagship endpoint: **skills gap** — one request that spans the platform:
identity from smarthr360-auth (RS256 claims), current skills from
smarthr360-core-hr, market demand from smarthr360_m3_future_skills,
gap analysis + training recommendations computed here.
"""

from __future__ import annotations

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ..authentication import ProjectedUserJWTAuthentication
from ..clients import CoreHRClient, FutureSkillsClient, ServiceError
from ..models import CompetencePoste, PosteCible, RecommandationFormation

# core-hr levels are 1..4 (Beginner..Expert); local scale is 0..5
CORE_HR_LEVEL_TO_LOCAL = {1: 1, 2: 2, 3: 4, 4: 5}


def skill_key(code: str | None, name: str | None) -> str:
    """Canonical matching key: the platform skill code (core-hr
    Skill.code) when available, else the lowercased name (fallback for
    data predating the shared taxonomy)."""
    if code:
        return f"code:{str(code).strip().upper()}"
    return f"name:{str(name or '').strip().lower()}"


class SkillsGapAPIView(APIView):
    authentication_classes = [ProjectedUserJWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        target_id = request.query_params.get("target_position_id")
        if not target_id:
            return Response(
                {"detail": "target_position_id query parameter is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            target = PosteCible.objects.get(pk=target_id)
        except PosteCible.DoesNotExist:
            return Response(
                {"detail": "Target position not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        token = request.auth  # raw bearer token, passed through to siblings

        # 1) Current skills from core-hr (authoritative skill evaluations)
        try:
            core_hr_skills = CoreHRClient(token).get_my_employee_skills()
        except ServiceError as exc:
            return Response(
                {"detail": f"core-hr unavailable: {exc}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        current_levels = self._current_levels(request.user, core_hr_skills)

        # 2) Market demand signals from future-skills (best-effort)
        demand = FutureSkillsClient(token).get_demand_signals()

        # 3) Gap analysis against the target position requirements
        requirements = CompetencePoste.objects.filter(poste=target).select_related(
            "competence"
        )
        gaps, met = [], []
        for req in requirements:
            name = req.competence.nom
            code = req.competence.code
            key = skill_key(code, name)
            # tolerate mixed data: try code key, then name key
            current = current_levels.get(key)
            if current is None:
                current = current_levels.get(skill_key(None, name), 0)
            entry = {
                "skill": name,
                "skill_code": code,
                "required_level": req.niveau_requis,
                "current_level": current,
                "priority": req.priorite,
                "market_demand": self._demand_label(
                    demand.get(name.strip().lower())
                ),
            }
            if current >= req.niveau_requis:
                met.append(entry)
            else:
                entry["gap"] = req.niveau_requis - current
                gaps.append(entry)

        gaps.sort(key=lambda g: (g["priority"] != "obligatoire", -g["gap"]))

        # 4) Training recommendations for the remaining gaps
        recommendations = self._recommendations(request.user, target, gaps)

        readiness = round(
            100 * len(met) / max(len(met) + len(gaps), 1)
        )

        return Response(
            {
                "target_position": {
                    "id": target.id,
                    "title": target.titre,
                    "level": target.niveau,
                    "department": target.departement,
                },
                "readiness_percent": readiness,
                "skills_met": met,
                "skills_gap": gaps,
                "recommendations": recommendations,
                "sources": {
                    "identity": "smarthr360-auth (RS256 claims)",
                    "current_skills": "smarthr360-core-hr",
                    "market_demand": "smarthr360_m3_future_skills"
                    if demand
                    else "unavailable",
                },
            }
        )

    # ------------------------------------------------------------------

    def _current_levels(self, user, core_hr_skills) -> dict[str, int]:
        """Merge core-hr evaluations with locally-declared competencies,
        keyed by canonical skill code (name fallback), keeping the
        highest known level per skill (0-5 scale)."""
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

    @staticmethod
    def _demand_label(signal) -> str | None:
        if not signal:
            return None
        for key in ("demand_level", "prediction", "trend", "label"):
            if signal.get(key):
                return str(signal[key])
        return "predicted"

    @staticmethod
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
        # Fallback: one generic recommendation per missing mandatory skill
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
