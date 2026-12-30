from django.db import migrations


def migrate_categories(apps, schema_editor):
    Category = apps.get_model("commerce", "Category")
    Product = apps.get_model("commerce", "Product")
    db = schema_editor.connection.alias
    labels = {"fruit": "Frutas", "creamy": "Cremosos"}
    for code in Product.objects.using(db).exclude(category="").values_list("category", flat=True).distinct():
        labels.setdefault(code, code)
    for code, name in labels.items():
        category, _ = Category.objects.using(db).get_or_create(name=name, defaults={"code": code})
        Product.objects.using(db).filter(category=code).update(category_ref=category.pk)


class Migration(migrations.Migration):
    dependencies = [("commerce", "0004_dynamic_categories_and_automatic_sku")]
    # The old fixed choices cannot represent any new custom categories.
    operations = [migrations.RunPython(migrate_categories)]
