# simulateur_parcours/models/PosteCible.py
from django.db import models

class PosteCible(models.Model):
    """Modèle pour les postes cibles de l'organisation"""

    titre = models.CharField(max_length=200, verbose_name="Titre du poste")
    description = models.TextField(blank=True, verbose_name="Description")
    departement = models.CharField(max_length=100, blank=True, verbose_name="Département")
    niveau = models.CharField(
        max_length=50,
        choices=[
            ('junior', 'Junior'),
            ('confirme', 'Confirmé'),
            ('senior', 'Senior'),
            ('expert', 'Expert')
        ],
        default='confirme',
        verbose_name="Niveau"
    )
    salaire_min = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Salaire minimum"
    )
    salaire_max = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Salaire maximum"
    )
    actif = models.BooleanField(default=True, verbose_name="Poste actif")
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Poste Cible"
        verbose_name_plural = "Postes Cibles"
        ordering = ['titre']

    def __str__(self):
        return f"{self.titre} ({self.niveau})"

    def get_competences_requises(self):
        """Retourne toutes les compétences requises pour ce poste"""
        return self.competenceposte_set.all()

