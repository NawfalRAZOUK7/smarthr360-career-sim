"""Internal mobility — the roles the current user is most ready for.

Closes the career-sim loop: instead of the employee having to pick a target and
simulate it, this ranks *every* open position by how reachable it is right now,
so HR/the employee immediately see "you're 85% ready for Lead Engineer, 2 skills
away". Reuses the existing cross-service compare logic — no new model.
"""

from rest_framework import status
from rest_framework.response import Response

from ..models import PosteCible
from ..services.comparison import compare_targets
from ..services.skills_gap import ServiceError
from .views import BaseCareerAPIView

# Bound the number of cross-service gap calls per request.
MAX_TARGETS = 20


class MobilityView(BaseCareerAPIView):
    """GET /api/career/mobility/?limit=5&ready_threshold=70 — ranked reachable roles."""

    def get(self, request):
        try:
            limit = max(1, int(request.query_params.get("limit", 5)))
        except (TypeError, ValueError):
            limit = 5
        try:
            ready_threshold = float(request.query_params.get("ready_threshold", 70))
        except (TypeError, ValueError):
            ready_threshold = 70.0

        targets = list(PosteCible.objects.filter(actif=True)[:MAX_TARGETS])
        if not targets:
            return Response(
                {"ready_threshold": ready_threshold, "ready_count": 0, "compared": 0, "positions": []}
            )

        try:
            ranked = compare_targets(request.user, targets, request.auth)
        except ServiceError as exc:
            return Response(
                {"detail": f"core-hr unavailable: {exc}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        ready_count = sum(1 for r in ranked if r["readiness_percent"] >= ready_threshold)
        return Response(
            {
                "ready_threshold": ready_threshold,
                "ready_count": ready_count,
                "compared": len(ranked),
                "positions": ranked[:limit],
            }
        )
