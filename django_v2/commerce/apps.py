from django.apps import AppConfig
from django.core.exceptions import ImproperlyConfigured
from django.db.backends.signals import connection_created


def isolate_postgresql_schema(sender, connection, **kwargs):
    """Keep the Django tables out of the pre-existing public schema."""
    if connection.alias != "default" or connection.vendor != "postgresql":
        return
    with connection.cursor() as cursor:
        cursor.execute("SET SESSION search_path TO sacolicia")
        cursor.execute("SELECT current_schema()")
        if cursor.fetchone()[0] != "sacolicia":
            raise ImproperlyConfigured("Create and grant access to the private sacolicia schema first")


class CommerceConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "commerce"
    verbose_name = "Sacolícia"

    def ready(self):
        connection_created.connect(
            isolate_postgresql_schema,
            dispatch_uid="commerce.sacolicia_schema",
        )
