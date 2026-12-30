import os

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create the first management account from Render secrets, without resetting existing accounts."

    def handle(self, *args, **options):
        User = get_user_model()
        if User.objects.filter(is_superuser=True).exists():
            return
        username = os.getenv("ADMIN_USERNAME", "").strip()
        email = os.getenv("ADMIN_EMAIL", "").strip()
        password = os.getenv("ADMIN_PASSWORD", "")
        if not username or not password:
            self.stderr.write("Initial admin secrets missing; configure ADMIN_USERNAME and ADMIN_PASSWORD.")
            return
        if User.objects.filter(username=username).exists():
            self.stderr.write("Initial admin username already exists; no privileges changed.")
            return
        try:
            validate_password(password, User(username=username, email=email))
        except ValidationError:
            self.stderr.write("Initial admin password is too weak; set a strong ADMIN_PASSWORD and redeploy.")
            return
        User.objects.create_superuser(username=username, email=email, password=password)
        self.stdout.write("Initial management account created.")
