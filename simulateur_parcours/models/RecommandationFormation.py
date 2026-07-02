from django.db import models

from simulateur_parcours.models import CustomUser, PosteCible


class RecommandationFormation(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    poste_cible = models.ForeignKey(PosteCible, on_delete=models.SET_NULL, null=True)
    titre = models.CharField(max_length=255)
    plateforme = models.CharField(max_length=100)
    provider = models.CharField(max_length=100, blank=True)
    url = models.URLField(max_length=500, blank=True)
    description = models.TextField()
    duree = models.CharField(max_length=50)
    niveau = models.CharField(max_length=50)
    prix = models.CharField(max_length=100)
    certification = models.BooleanField(default=False)
    # JSONField (portable) instead of postgres ArrayField: list of skill names
    competences_cibles = models.JSONField(default=list, blank=True)
    score_pertinence = models.IntegerField(default=0)
    priorite = models.CharField(max_length=20)
    justification = models.TextField()
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-score_pertinence', '-date_creation']
