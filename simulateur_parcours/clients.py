"""HTTP clients for sibling SmartHR360 services.

The caller's JWT is passed through unchanged — services authorize the
request themselves from the token claims. Base URLs come from env so
compose/k3s can wire service DNS names.
"""

from __future__ import annotations

import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT = 5


def _service_url(setting_name: str, default: str) -> str:
    import os

    return getattr(settings, setting_name, None) or os.environ.get(setting_name, default)


class ServiceError(Exception):
    """A sibling service could not fulfil the request."""


class CoreHRClient:
    """Client for smarthr360-core-hr."""

    def __init__(self, bearer_token: str):
        self.base = _service_url("CORE_HR_API_URL", "http://core-hr:8000").rstrip("/")
        self.headers = {"Authorization": f"Bearer {bearer_token}"}

    def get_my_employee_skills(self, employee_id: int | None = None) -> list[dict]:
        """Return the caller's skill evaluations from core-hr.

        core-hr scopes /employee-skills/ to the requester automatically
        (employees see their own, managers their team, HR everything).
        """
        url = f"{self.base}/api/hr/employee-skills/"
        if employee_id is not None:
            url += f"?employee_id={employee_id}"
        try:
            resp = requests.get(url, headers=self.headers, timeout=DEFAULT_TIMEOUT)
        except requests.RequestException as exc:
            raise ServiceError(f"core-hr unreachable: {exc}") from exc
        if resp.status_code != 200:
            raise ServiceError(f"core-hr returned {resp.status_code}")
        payload = resp.json()
        # Envelope tolerance: {"data": {...}} / paginated {"results": [...]}
        data = payload.get("data", payload)
        if isinstance(data, dict):
            data = data.get("results", data.get("items", []))
        return data or []

    def get_employees(self) -> list[dict]:
        url = f"{self.base}/api/hr/employees/?page_size=200&is_active=true"
        try:
            resp = requests.get(url, headers=self.headers, timeout=DEFAULT_TIMEOUT)
        except requests.RequestException as exc:
            raise ServiceError(f"core-hr unreachable: {exc}") from exc
        if resp.status_code != 200:
            raise ServiceError(f"core-hr returned {resp.status_code}")
        data = resp.json().get("data", [])
        if isinstance(data, dict):
            data = data.get("results", [])
        return data or []


class FutureSkillsClient:
    """Client for smarthr360_m3_future_skills (optional enrichment)."""

    def __init__(self, bearer_token: str):
        self.base = _service_url(
            "FUTURE_SKILLS_API_URL", "http://future-skills:8000"
        ).rstrip("/")
        self.headers = {"Authorization": f"Bearer {bearer_token}"}

    def get_demand_signals(self) -> dict[str, dict]:
        """Return market-demand signals keyed by BOTH canonical skill
        code ("code:PY") and lowercased name ("name:python").

        Prefers the stable /demand/ contract (ADR-007); falls back to
        the legacy frontend predictions endpoint. Best-effort: an
        unreachable prediction service never breaks the skills gap.
        """
        signals = self._fetch(f"{self.base}/api/future-skills/demand/")
        if signals is None:  # stable endpoint absent (older deploys)
            signals = self._fetch(
                f"{self.base}/api/future-skills/frontend/predictions/"
            )
        if not signals:
            return {}

        keyed: dict[str, dict] = {}
        for item in signals:
            code = str(item.get("skill_code") or "").strip().upper()
            name = str(
                item.get("skill_name") or item.get("skill") or item.get("name") or ""
            ).strip().lower()
            if code:
                keyed[f"code:{code}"] = item
            if name:
                keyed[f"name:{name}"] = item
        return keyed

    def _fetch(self, url: str) -> list | None:
        try:
            resp = requests.get(url, headers=self.headers, timeout=DEFAULT_TIMEOUT)
            if resp.status_code == 404:
                return None
            if resp.status_code != 200:
                logger.warning("future-skills returned %s", resp.status_code)
                return []
            payload = resp.json()
        except (requests.RequestException, ValueError) as exc:
            logger.warning("future-skills unavailable: %s", exc)
            return []
        data = payload.get("data", payload)
        if isinstance(data, dict):
            data = data.get("results", data.get("items", []))
        return data or []
