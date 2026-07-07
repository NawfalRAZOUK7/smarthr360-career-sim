from django.contrib import admin

from .models import CareerReadinessHistory


@admin.register(CareerReadinessHistory)
class CareerReadinessHistoryAdmin(admin.ModelAdmin):
    list_display = (
        "user_id",
        "poste_cible_id_value",
        "band",
        "version",
        "date_debut",
        "date_fin",
        "is_current",
    )
    list_filter = ("band", "is_current")
    search_fields = ("user_id", "poste_cible_id_value")
