import json

from django.core.management.base import BaseCommand

from core.repositories.mongo import db, serialize


class Command(BaseCommand):
    help = "Export application data to a JSON backup file."

    def add_arguments(self, parser):
        parser.add_argument("output")

    def handle(self, *args, **options):
        data = {
            "users": [serialize(item) for item in db.users.find()],
            "subjects": [serialize(item) for item in db.subjects.find()],
            "tests": [serialize(item) for item in db.tests.find()],
            "results": [serialize(item) for item in db.results.find()],
            "audit": [serialize(item) for item in db.audit.find()],
        }
        with open(options["output"], "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)
        self.stdout.write(self.style.SUCCESS(f"Backup saved to {options['output']}"))
