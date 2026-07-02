from django.db import models
from .CustomUser import CustomUser

class Departement(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="departements")  # responsable
    nom = models.CharField(max_length=255)
    manager = models.CharField(max_length=255)

    def __str__(self):
        return self.nom
