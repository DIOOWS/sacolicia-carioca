from django.db import migrations, models
import django.db.models.deletion
import commerce.models


class Migration(migrations.Migration):
    dependencies = [("commerce", "0003_product_category")]
    operations = [
        migrations.CreateModel(
            name="Category",
            fields=[
                ("code", models.CharField(default=commerce.models.generate_category_code, editable=False, max_length=32, primary_key=True, serialize=False)),
                ("name", models.CharField("Nome", max_length=80, unique=True)),
            ],
            options={"verbose_name": "Categoria", "verbose_name_plural": "Categorias", "ordering": ["name"]},
        ),
        migrations.AddField(
            model_name="product", name="category_ref",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="commerce.category", verbose_name="Categoria"),
        ),
    ]
