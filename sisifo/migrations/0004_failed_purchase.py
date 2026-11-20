# Generated manually for FailedPurchase model

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("sisifo", "0003_sync_diagram"),
    ]

    operations = [
        migrations.CreateModel(
            name="FailedPurchase",
            fields=[
                (
                    "id",
                    models.AutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "error_source",
                    models.TextField(
                        choices=[
                            ("usuario", "Error de Usuario"),
                            ("sistema", "Error de Sistema"),
                        ],
                        db_column="error_source",
                        default="sistema",
                    ),
                ),
                ("reason", models.TextField(db_column="reason")),
                ("amount", models.IntegerField(db_column="amount", default=0)),
                (
                    "created_at",
                    models.DateTimeField(
                        auto_now_add=True, db_column="created_at"
                    ),
                ),
                (
                    "delivery",
                    models.ForeignKey(
                        blank=True,
                        db_column="delivery_id",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="failed_purchases",
                        to="sisifo.delivery",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        blank=True,
                        db_column="user_id",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="failed_purchases",
                        to="sisifo.user",
                    ),
                ),
            ],
            options={
                "verbose_name": "Failed Purchase",
                "verbose_name_plural": "Failed Purchases",
                "db_table": "failed_purchases",
                "ordering": ["-created_at"],
            },
        ),
    ]
