# smarthr360-career-sim

**Career simulation microservice of the SmartHR360 platform (Module 2).**
AI career trajectory modelling: skills mapping, career path simulation
with ML gap analysis, certification & training recommendations,
mentorship, PDF career reports.

Part of [SmartHR360](https://github.com/NawfalRAZOUK7/smarthr360) — a
predictive HR platform built as microservices.

## Responsibilities

Owns: target positions, career trajectories, competencies, languages,
experiences, trainings & recommendations, certifications, mentors,
career plans, simulations (with bundled ML models under
`simulateur_parcours/ml_models/`).

## REST API (platform auth)

| Endpoint | Purpose |
|---|---|
| `GET /api/career/positions/` (+`/<id>/`) | target-position catalog with requirements |
| `GET /api/career/profile/` | caller's local career profile |
| `GET /api/career/skills-gap/?target_position_id=` | cross-service gap analysis (core-hr + future-skills) |
| `POST /api/career/simulate/` | **trajectory simulation**: success probability, time-to-readiness, 1/3/5-year milestones (persisted) |
| `GET /api/career/simulations/` | caller's simulation history |
| `POST /api/career/demo-data/reset/` | HR: demo positions |

Business logic lives in `services/` (`skills_gap.py`, `trajectory.py`);
API views are thin adapters. The legacy template UI (`views.py`) is
**deprecated** — kept until the platform frontend replaces it.

## Identity model (transitional)

This module was built with its own `CustomUser` and a session-based
template UI. In the platform, identity is owned by `smarthr360-auth`:

- `CustomUser` is kept as a **local identity projection** — rows whose
  primary keys mirror auth user ids, created/refreshed lazily from
  RS256 token claims (`simulateur_parcours/authentication.py`,
  `ProjectedUserJWTAuthentication`). Existing ForeignKeys keep working.
- Role mapping: `ADMIN→superadmin`, `HR→rh`, `MANAGER→manager`,
  `EMPLOYEE→collaborateur`.
- **Roadmap (v1 milestone "DRF-ification")**: expose the simulator as
  REST APIs using the projected JWT authentication; retire the local
  login/session UI (the platform frontend takes over).

## Quickstart

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py runserver 0.0.0.0:8003
```

Health: `/healthz/`

## Migration notes

Extracted from the legacy shared repo (`simulateur_parcours`, ~4,700
lines). Fresh initial migrations. `competences_cibles` moved from the
postgres-only `ArrayField` to portable `JSONField`.
