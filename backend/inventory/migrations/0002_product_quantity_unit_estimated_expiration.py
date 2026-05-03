from django.db import migrations, models


def normalize_quantity(apps, schema_editor):
    Product = apps.get_model("inventory", "Product")
    for product in Product.objects.all():
        raw = (product.quantity or "").strip()
        number = ""
        for char in raw:
            if char.isdigit() or char == ".":
                number += char
            elif number:
                break
        product.quantity = number or "0"
        product.save(update_fields=["quantity"])


class Migration(migrations.Migration):
    dependencies = [
        ("inventory", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(normalize_quantity, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="product",
            name="quantity",
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=8, null=True),
        ),
        migrations.AddField(
            model_name="product",
            name="unit",
            field=models.CharField(
                blank=True,
                choices=[
                    ("", "Not specified"),
                    ("pcs", "pcs"),
                    ("g", "g"),
                    ("kg", "kg"),
                    ("ml", "ml"),
                    ("l", "l"),
                    ("pack", "pack"),
                ],
                max_length=20,
            ),
        ),
        migrations.AlterField(
            model_name="product",
            name="expiration_date",
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="product",
            name="expiration_date_is_estimated",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="product",
            name="expiration_note",
            field=models.CharField(blank=True, max_length=255),
        ),
    ]
