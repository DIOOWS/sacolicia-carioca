from django.db import migrations, models
import commerce.models


class Migration(migrations.Migration):
    dependencies = [("commerce", "0005_transfer_product_categories")]
    operations = [
        migrations.RemoveField(model_name="product", name="category"),
        migrations.RenameField(model_name="product", old_name="category_ref", new_name="category"),
        migrations.AlterField(
            model_name="product", name="sku",
            field=models.CharField("Código do produto (SKU)", default=commerce.models.generate_sku, editable=False, max_length=60, unique=True),
        ),
        migrations.AlterField(
            model_name="product", name="stock",
            field=models.PositiveIntegerField("Estoque disponível", default=0, editable=False),
        ),
    ]
