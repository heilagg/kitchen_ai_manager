from django.db import migrations, models


def normalize_units(apps, schema_editor):
    Product = apps.get_model("inventory", "Product")
    Product.objects.filter(unit="").update(unit="none")
    Product.objects.filter(unit="pack").update(unit="pcs")


class Migration(migrations.Migration):
    dependencies = [
        ("inventory", "0002_product_quantity_unit_estimated_expiration"),
    ]

    operations = [
        migrations.RunPython(normalize_units, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="product",
            name="unit",
            field=models.CharField(
                choices=[
                    ("g", "g"),
                    ("kg", "kg"),
                    ("ml", "ml"),
                    ("l", "l"),
                    ("pcs", "pcs"),
                    ("none", "none"),
                ],
                default="none",
                max_length=20,
            ),
        ),
    ]

