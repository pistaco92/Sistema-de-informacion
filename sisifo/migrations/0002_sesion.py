# Generated manually for Sesion model

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("sisifo", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="Sesion",
            fields=[
                (
                    "sesion_id",
                    models.AutoField(
                        db_column="sesion_id", primary_key=True, serialize=False
                    ),
                ),
                (
                    "started_at",
                    models.DateTimeField(auto_now_add=True, db_column="started_at"),
                ),
                (
                    "ended_at",
                    models.DateTimeField(
                        blank=True, db_column="ended_at", null=True
                    ),
                ),
                (
                    "is_active",
                    models.BooleanField(db_column="is_active", default=True),
                ),
                (
                    "response_times",
                    models.TextField(db_column="response_times", default="[]"),
                ),
                (
                    "request_count",
                    models.IntegerField(db_column="request_count", default=0),
                ),
                (
                    "total_response_time_ms",
                    models.FloatField(
                        db_column="total_response_time_ms", default=0.0
                    ),
                ),
                (
                    "avg_response_time_ms",
                    models.FloatField(
                        db_column="avg_response_time_ms", default=0.0
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        db_column="user_id",
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="sesiones",
                        to="sisifo.user",
                    ),
                ),
            ],
            options={
                "verbose_name": "Sesión",
                "verbose_name_plural": "Sesiones",
                "db_table": "sesiones",
                "ordering": ["-started_at"],
            },
        ),
    ]
