
# simulateur_parcours/models/CompetencePoste.py
from django.db import models
from .PosteCible import PosteCible
from .compet import Competence

class CompetencePoste(models.Model):
    """
    Relation entre un poste cible et les compétences requises
    Permet de définir le niveau requis pour chaque compétence
    """

    poste = models.ForeignKey(
        PosteCible,
        on_delete=models.CASCADE,
        verbose_name="Poste"
    )
    competence = models.ForeignKey(
        Competence,
        on_delete=models.CASCADE,
        verbose_name="Compétence"
    )
    niveau_requis = models.IntegerField(
        default=3,
        choices=[(i, str(i)) for i in range(6)],
        verbose_name="Niveau requis (0-5)"
    )
    priorite = models.CharField(
        max_length=20,
        choices=[
            ('obligatoire', 'Obligatoire'),
            ('recommande', 'Recommandé'),
            ('optionnel', 'Optionnel')
        ],
        default='obligatoire',
        verbose_name="Priorité"
    )

    class Meta:
        verbose_name = "Compétence du Poste"
        verbose_name_plural = "Compétences des Postes"
        unique_together = ('poste', 'competence')
        ordering = ['-priorite', '-niveau_requis']

    def __str__(self):
        return f"{self.poste.titre} - {self.competence.nom} (Niveau {self.niveau_requis})"