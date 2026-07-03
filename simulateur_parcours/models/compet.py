from django.db import models
from .trajectoire import Trajectoire
from .CustomUser import CustomUser

class Competence(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, null=True, blank=True)
    nom = models.CharField(max_length=255)
    # Canonical platform skill code (= core-hr Skill.code). Cross-service
    # matching uses this; the name is only a display/fallback value.
    code = models.SlugField(max_length=50, null=True, blank=True, db_index=True)
    categorie = models.CharField(max_length=100)
    niveauActuel = models.IntegerField(default=0)
    niveauRequis = models.IntegerField(default=0)
    trajectoire = models.ManyToManyField(Trajectoire, related_name="competences", blank=True)
    dateAjout = models.DateTimeField(auto_now_add=True)
    dateModification = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.nom
