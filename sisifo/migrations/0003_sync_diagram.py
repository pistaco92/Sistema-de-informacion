# Generated manually to sync models with relational diagram

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("sisifo", "0002_sesion"),
    ]

    operations = [
        migrations.AddField(
            model_name="product",
            name="cost",
            field=models.IntegerField(db_column="cost", default=0),
        ),
        migrations.AddField(
            model_name="delivery",
            name="driver",
            field=models.ForeignKey(
                db_column="driver_id",
                default=1,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="driver_deliveries",
                to="sisifo.user",
            ),
            preserve_default=False,
        ),
        migrations.AlterField(
            model_name="purchase",
            name="delivery",
            field=models.ForeignKey(
                db_column="delivery_id",
                on_delete=django.db.models.deletion.CASCADE,
                related_name="purchases",
                to="sisifo.delivery",
            ),
        ),
        migrations.CreateModel(
            name="DeliveryError",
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
                    "damaged",
                    models.BooleanField(db_column="damaged", default=False),
                ),
                (
                    "incorrect",
                    models.BooleanField(db_column="incorrect", default=False),
                ),
                (
                    "delivery",
                    models.ForeignKey(
                        db_column="delivery_id",
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="delivery_errors",
                        to="sisifo.delivery",
                    ),
                ),
                (
                    "product",
                    models.ForeignKey(
                        db_column="product_id",
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="delivery_errors",
                        to="sisifo.product",
                    ),
                ),
            ],
            options={
                "verbose_name": "Delivery Error",
                "verbose_name_plural": "Delivery Errors",
                "db_table": "delivery_errors",
                "ordering": ["delivery_id", "product_id"],
                "constraints": [
                    models.UniqueConstraint(
                        fields=("delivery", "product"),
                        name="pk_delivery_errors_delivery_product",
                    )
                ],
            },
        ),
    ]
