"""Phase 3: SCD Type 2 readiness-band history per (user, target position)."""

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("simulateur_parcours", "0002_competence_code"),
    ]

    operations = [
        migrations.CreateModel(
            name="CareerReadinessHistory",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("version", models.PositiveIntegerField(default=1)),
                ("date_debut", models.DateTimeField(db_index=True)),
                ("date_fin", models.DateTimeField(blank=True, db_index=True, null=True)),
                ("is_current", models.BooleanField(default=True)),
                ("change_reason", models.CharField(blank=True, max_length=255)),
                ("changed_by_user_id", models.PositiveBigIntegerField(blank=True, null=True)),
                ("source_system", models.CharField(blank=True, max_length=32)),
                ("recorded_at", models.DateTimeField(auto_now_add=True)),
                ("user_id", models.PositiveBigIntegerField(db_index=True)),
                ("poste_cible_id_value", models.PositiveBigIntegerField(db_index=True)),
                ("band", models.CharField(max_length=16)),
            ],
            options={
                "ordering": ["user_id", "poste_cible_id_value", "-date_debut"],
            },
        ),
        migrations.AddIndex(
            model_name="careerreadinesshistory",
            index=models.Index(
                fields=["user_id", "poste_cible_id_value", "is_current"],
                name="cs_readiness_owner_curr_idx",
            ),
        ),
        migrations.AddConstraint(
            model_name="careerreadinesshistory",
            constraint=models.UniqueConstraint(
                condition=models.Q(("date_fin__isnull", True)),
                fields=("user_id", "poste_cible_id_value"),
                name="uniq_open_readiness_per_user_target",
            ),
        ),
        migrations.AddConstraint(
            model_name="careerreadinesshistory",
            constraint=models.UniqueConstraint(
                fields=("user_id", "poste_cible_id_value", "version"),
                name="uniq_readiness_version",
            ),
        ),
    ]
