from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from ..authentication import has_platform_manager_access
from ..clients import CoreHRClient, ServiceError
from ..models import CustomUser, PosteCible
from ..services.comparison import compare_targets
from .views import BaseCareerAPIView


class SuccessionView(BaseCareerAPIView):
    """Critical-role coverage from active targets and ready internal candidates."""

    def get(self, request):
        if not has_platform_manager_access(request.user):
            raise PermissionDenied("HR or Manager role required.")
        threshold = float(request.query_params.get("ready_threshold", 70))
        targets = list(PosteCible.objects.filter(actif=True)[:20])
        try:
            employees = CoreHRClient(request.auth).get_employees()
            roles = []
            for target in targets:
                candidates = []
                for employee in employees:
                    user_id = employee.get("user_id") or (employee.get("user") or {}).get("id")
                    if not user_id:
                        continue
                    candidate, _ = CustomUser.objects.get_or_create(id=user_id, defaults={"username": f"employee-{user_id}"})
                    candidate.employee_profile_id = employee.get("id")
                    row = compare_targets(candidate, [target], request.auth)[0]
                    if row["readiness_percent"] >= threshold:
                        candidates.append({
                            "employee_id": employee.get("id"),
                            "user_id": user_id,
                            "name": " ".join(filter(None, [employee.get("first_name"), employee.get("last_name")])) or employee.get("email", f"Employee {user_id}"),
                            "readiness_percent": row["readiness_percent"],
                        })
                candidates.sort(key=lambda item: item["readiness_percent"], reverse=True)
                roles.append({"target_position_id": target.id, "target_position": target.titre, "department": target.departement, "ready_count": len(candidates), "candidates": candidates})
        except ServiceError as exc:
            return Response({"detail": f"core-hr unavailable: {exc}"}, status=status.HTTP_502_BAD_GATEWAY)
        return Response({"ready_threshold": threshold, "roles": roles})
