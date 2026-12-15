import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Create the initial deployment administrator from environment variables."

    def handle(self, *args, **options):
        username = os.environ.get("DJANGO_SUPERUSER_USERNAME", "").strip()
        email = os.environ.get("DJANGO_SUPERUSER_EMAIL", "").strip()
        password = os.environ.get("DJANGO_SUPERUSER_PASSWORD", "")
        if not username or not password:
            raise CommandError(
                "Set DJANGO_SUPERUSER_USERNAME and DJANGO_SUPERUSER_PASSWORD."
            )

        User = get_user_model()
        existing = User.objects.filter(**{User.USERNAME_FIELD: username}).first()
        if existing:
            if not existing.is_superuser:
                raise CommandError(
                    "The configured deployment username already exists and is not a superuser."
                )
            self.stdout.write("Deployment administrator already exists; leaving it unchanged.")
            return

        User.objects.create_superuser(
            **{User.USERNAME_FIELD: username},
            email=email,
            password=password,
        )
        self.stdout.write(self.style.SUCCESS("Deployment administrator created."))
