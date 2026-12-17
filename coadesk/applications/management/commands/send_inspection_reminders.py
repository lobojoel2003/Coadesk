from django.core.management.base import BaseCommand

from coadesk.applications.services import inspections_needing_reminder, send_inspection_reminders


class Command(BaseCommand):
    help = (
        "Email staff and applicants about follow-up inspections due soon. "
        "Run daily from cron or a systemd timer."
    )

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="List the reminders without sending.")

    def handle(self, *args, **options):
        if options["dry_run"]:
            for inspection in inspections_needing_reminder():
                application = inspection.decision.application
                self.stdout.write(
                    f"{inspection.due_on}  {application.property.address}  {inspection.decision.certificate_number}"
                )
            return
        sent = send_inspection_reminders()
        self.stdout.write(self.style.SUCCESS(f"Sent {sent} inspection reminder(s)."))
