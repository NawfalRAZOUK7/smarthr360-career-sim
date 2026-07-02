from django.db import models
from .trajectoire import Trajectoire
from .CustomUser import CustomUser

class Formation(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="formations")
    trajectoire = models.ForeignKey(Trajectoire, on_delete=models.CASCADE, related_name="formations")
    titre = models.CharField(max_length=255)
    dureeHeures = models.IntegerField()
    cout = models.FloatField(default=0.0)
    modalite = models.CharField(max_length=100)

    def __str__(self):
        return self.titre
