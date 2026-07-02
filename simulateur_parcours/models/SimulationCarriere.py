# simulateur_parcours/models.py
from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone

from simulateur_parcours.models import PosteCible

CustomUser = get_user_model()

class SimulationCarriere(models.Model):
    user = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='simulations_carriere'
    )
    poste_cible = models.ForeignKey(
        PosteCible,
        on_delete=models.CASCADE,
        related_name='simulations'
    )
    date_simulation = models.DateTimeField(default=timezone.now)
    resultats_json = models.JSONField(
        help_text="Résultats complets de la simulation (score, gaps, trajectoire, etc.)"
    )

    class Meta:
        verbose_name = "Simulation de trajectoire carrière"
        verbose_name_plural = "Simulations de trajectoire carrière"
        ordering = ['-date_simulation']
        indexes = [
            models.Index(fields=['user', '-date_simulation']),
            models.Index(fields=['poste_cible']),
        ]

    def __str__(self):
        return f"{self.user.get_full_name()} → {self.poste_cible.titre} ({self.date_simulation:%d/%m/%Y})"

    def get_score_matching(self):
        return self.resultats_json.get('score_matching', 0)

    def get_duree_estimee(self):
        return self.resultats_json.get('duree_estimee_totale', 'Non définie')