"""Career-sim REST APIs (platform-auth, cross-service).

Endpoints:
  GET  /api/career/positions/            target positions catalog
  GET  /api/career/positions/<id>/       position + requirements
  GET  /api/career/profile/              my local career profile
  GET  /api/career/skills-gap/           cross-service gap analysis
  POST /api/career/simulate/             trajectory simulation (1/3/5y)
  GET  /api/career/simulations/          my simulation history
  POST /api/career/demo-data/reset/      HR: demo positions

Business logic lives in services/ (skills_gap, trajectory); these
views are thin HTTP adapters over it.
"""

from __future__ import annotations

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from smarthr360_integration.history import snapshot_history

from ..authentication import ProjectedUserJWTAuthentication
from ..metrics import record_comparison, record_simulation
from ..models import (
    CareerReadinessHistory,
    CompetencePoste,
    PosteCible,
    SimulationCarriere,
)
from ..services.comparison import compare_targets, readiness_band
from ..services.skills_gap import ServiceError, compute_skills_gap
from ..services.trajectory import simulate_trajectory


class BaseCareerAPIView(APIView):
    authentication_classes = [ProjectedUserJWTAuthentication]
    permission_classes = [IsAuthenticated]


def _position_payload(position, with_requirements=False) -> dict:
    data = {
        "id": position.id,
        "title": position.titre,
        "level": position.niveau,
        "department": position.departement,
        "description": position.description,
    }
    if with_requirements:
        data["requirements"] = [
            {
                "skill": r.competence.nom,
                "skill_code": r.competence.code,
                "required_level": r.niveau_requis,
                "priority": r.priorite,
            }
            for r in CompetencePoste.objects.filter(poste=position).select_related(
                "competence"
            )
        ]
    return data


class PositionListView(BaseCareerAPIView):
    def get(self, request):
        positions = PosteCible.objects.all().order_by("titre")
        return Response(
            {"positions": [_position_payload(p) for p in positions]}
        )


class PositionDetailView(BaseCareerAPIView):
    def get(self, request, pk):
        try:
            position = PosteCible.objects.get(pk=pk)
        except PosteCible.DoesNotExist:
            return Response(
                {"detail": "Position not found."}, status=status.HTTP_404_NOT_FOUND
            )
        return Response(_position_payload(position, with_requirements=True))


class CareerProfileView(BaseCareerAPIView):
    """The caller's LOCAL career profile (declared competencies,
    languages, experiences, trainings). Identity data itself lives in
    auth/core-hr; this is career-sim's own enrichment layer."""

    def get(self, request):
        user = request.user
        return Response(
            {
                "user_id": user.id,
                "competencies": [
                    {
                        "name": c.nom,
                        "code": c.code,
                        "current_level": c.niveauActuel,
                        "category": c.categorie,
                    }
                    for c in user.competence_set.all()
                ],
                "languages": [
                    str(lang) for lang in user.langue_set.all()
                ] if hasattr(user, "langue_set") else [],
                "simulations_count": user.simulations_carriere.count(),
            }
        )


class SkillsGapAPIView(BaseCareerAPIView):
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
        try:
            result = compute_skills_gap(request.user, target, request.auth)
        except ServiceError as exc:
            return Response(
                {"detail": f"core-hr unavailable: {exc}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        return Response(result)


class SimulateAPIView(BaseCareerAPIView):
    """POST /api/career/simulate/ {target_position_id}

    The Module 2 headline: cross-service gap analysis + explainable
    trajectory projection (success probability, time-to-readiness,
    1/3/5-year milestones), persisted as SimulationCarriere.
    """

    def post(self, request):
        target_id = request.data.get("target_position_id")
        if not target_id:
            return Response(
                {"detail": "target_position_id is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            target = PosteCible.objects.get(pk=target_id)
        except PosteCible.DoesNotExist:
            return Response(
                {"detail": "Target position not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            gap_result = compute_skills_gap(request.user, target, request.auth)
        except ServiceError as exc:
            return Response(
                {"detail": f"core-hr unavailable: {exc}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        trajectory = simulate_trajectory(request.user, target, gap_result)
        payload = {**gap_result, "trajectory": trajectory}

        record = SimulationCarriere.objects.create(
            user=request.user,
            poste_cible=target,
            resultats_json={
                "score_matching": gap_result["readiness_percent"],
                "success_probability": trajectory["success_probability"],
                "duree_estimee_totale": f"{trajectory['estimated_years_to_ready']} years",
                "projections": trajectory["projections"],
                "skills_gap": gap_result["skills_gap"],
            },
        )
        payload["simulation_id"] = record.id

        # SCD2: track how the user's readiness *band* toward this target evolves
        # across successive simulations (shared history service, idempotent).
        band = readiness_band(gap_result["readiness_percent"])
        snapshot_history(
            CareerReadinessHistory,
            owner_filter={
                "user_id": request.user.id,
                "poste_cible_id_value": target.id,
            },
            snapshot={"band": band},
            changed_by_user_id=request.user.id,
            source_system="CAREER_SIM",
        )
        record_simulation(band)
        payload["readiness_band"] = band
        return Response(payload, status=status.HTTP_201_CREATED)


class CompareAPIView(BaseCareerAPIView):
    """POST /api/career/compare/ {target_position_ids: [id, ...]}

    New decision-support feature: rank several target positions by how reachable
    they are for the current user, reusing the existing cross-service gap and
    trajectory analysis (no logic duplicated).
    """

    def post(self, request):
        ids = request.data.get("target_position_ids")
        if not isinstance(ids, list) or not ids:
            return Response(
                {"detail": "target_position_ids must be a non-empty list."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(ids) > 10:
            return Response(
                {"detail": "compare at most 10 positions at once."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        targets = list(PosteCible.objects.filter(pk__in=ids))
        if not targets:
            return Response(
                {"detail": "No matching target positions."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            ranked = compare_targets(request.user, targets, request.auth)
        except ServiceError as exc:
            return Response(
                {"detail": f"core-hr unavailable: {exc}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        record_comparison()
        best = ranked[0] if ranked else None
        return Response(
            {
                "compared": len(ranked),
                "recommended": best["target_position"] if best else None,
                "ranking": ranked,
            }
        )


class SimulationHistoryView(BaseCareerAPIView):
    def get(self, request):
        sims = request.user.simulations_carriere.select_related("poste_cible")[:20]
        return Response(
            {
                "simulations": [
                    {
                        "id": s.id,
                        "target_position": s.poste_cible.titre,
                        "date": s.date_simulation.isoformat(),
                        "score_matching": s.get_score_matching(),
                        "success_probability": s.resultats_json.get(
                            "success_probability"
                        ),
                        "estimated_duration": s.get_duree_estimee(),
                    }
                    for s in sims
                ]
            }
        )
