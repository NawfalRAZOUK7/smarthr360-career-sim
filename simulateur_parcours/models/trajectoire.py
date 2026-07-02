from django.db import models
from .planCarr import PlanDeCarriere
from .CustomUser import CustomUser

class Trajectoire(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, null=True, blank=True)
    plan = models.ForeignKey(PlanDeCarriere, on_delete=models.CASCADE, related_name="trajectoires")
    posteCible = models.CharField(max_length=255)
    dateCreation = models.DateField(auto_now_add=True)
    dureeEstimee = models.IntegerField(default=0)
    probEvolution = models.FloatField(default=0.0)
    statut = models.CharField(max_length=50, default='en_cours')

    def __str__(self):
        return f"{self.user.get_full_name()} → {self.posteCible}"
