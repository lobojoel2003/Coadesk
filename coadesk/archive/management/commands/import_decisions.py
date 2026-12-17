from django.core.management.base import BaseCommand, CommandError

from coadesk.archive.importer import FIELDS, ImportError_, import_decisions


class Command(BaseCommand):
    help = "Import past commission decisions from a CSV file into the searchable archive."

    def add_arguments(self, parser):
        parser.add_argument("csv_path")
        parser.add_argument(
            "--map",
            action="append",
            default=[],
            metavar="FIELD=COLUMN",
            help=f"Map a Coadesk field to a CSV column. Fields: {', '.join(FIELDS)}.",
        )
        parser.add_argument("--dry-run", action="store_true", help="Check the file without saving anything.")
        parser.add_argument("--encoding", default="utf-8-sig")

    def handle(self, csv_path, **options):
        mapping = {}
        for item in options["map"]:
            if "=" not in item:
                raise CommandError(f"--map expects FIELD=COLUMN, got {item!r}")
            key, value = item.split("=", 1)
            if key not in FIELDS:
                raise CommandError(f"Unknown field {key!r}. Fields: {', '.join(FIELDS)}")
            mapping[key] = value
        try:
            with open(csv_path, newline="", encoding=options["encoding"]) as handle:
                result = import_decisions(handle, mapping, dry_run=options["dry_run"])
        except (OSError, ImportError_) as exc:
            raise CommandError(str(exc)) from exc
        verb = "Would import" if options["dry_run"] else "Imported"
        self.stdout.write(
            self.style.SUCCESS(f"{verb} {result.created} decision(s); skipped {result.skipped}.")
        )
        for error in result.errors[:50]:
            self.stdout.write(self.style.WARNING(f"  {error}"))
