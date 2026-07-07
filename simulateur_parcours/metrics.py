"""Prometheus metrics for career-sim, on the shared idempotent factory."""

from __future__ import annotations

from smarthr360_integration.observability import get_counter

CAREER_SIMULATIONS = get_counter(
    "career_simulations_total",
    "Career trajectory simulations run, by readiness band.",
    ["band"],
)

CAREER_COMPARISONS = get_counter(
    "career_comparisons_total",
    "Multi-target career comparisons run.",
)


def record_simulation(band: str) -> None:
    try:
        CAREER_SIMULATIONS.labels(band=band).inc()
    except Exception:  # pragma: no cover
        pass


def record_comparison() -> None:
    try:
        CAREER_COMPARISONS.inc()
    except Exception:  # pragma: no cover
        pass
