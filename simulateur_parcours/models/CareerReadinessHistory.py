"""SCD Type 2 timeline of a user's readiness *band* toward a target position.

Each simulation is a point in time; this history records how the readiness band
(FAR / DEVELOPING / CLOSE / READY) evolves across successive simulations for a
given (user, target) pair — turning the simulation log into a proper temporal
dimension for decision support. Built on the shared SCD2 base (no history logic
re-implemented).
"""

from django.db import models

from smarthr360_integration.history import SCD2HistoryBase


class CareerReadinessHistory(SCD2HistoryBase):
    user_id = models.PositiveBigIntegerField(db_index=True)
    poste_cible_id_value = models.PositiveBigIntegerField(db_index=True)
    band = models.CharField(max_length=16)

    SCD2_OWNER_FIELDS = ("user_id", "poste_cible_id_value")

    class Meta:
        ordering = ["user_id", "poste_cible_id_value", "-date_debut"]
        constraints = [
            models.UniqueConstraint(
                fields=["user_id", "poste_cible_id_value"],
                condition=models.Q(date_fin__isnull=True),
                name="uniq_open_readiness_per_user_target",
            ),
            models.UniqueConstraint(
                fields=["user_id", "poste_cible_id_value", "version"],
                name="uniq_readiness_version",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user_id", "poste_cible_id_value", "is_current"],
                name="cs_readiness_owner_curr_idx",
            ),
        ]

    @property
    def tracked_snapshot(self) -> dict:
        return {"band": self.band}

    def __str__(self):
        return f"user {self.user_id} -> target {self.poste_cible_id_value}: {self.band}"
