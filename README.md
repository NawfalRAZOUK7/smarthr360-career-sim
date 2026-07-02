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
