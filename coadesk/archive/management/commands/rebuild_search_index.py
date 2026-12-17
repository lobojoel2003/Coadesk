from django.core.management.base import BaseCommand

from coadesk.archive.models import ArchiveRecord
from coadesk.core.search import is_postgres, update_search_vector
from coadesk.guidelines.models import GuidelineSection


class Command(BaseCommand):
    help = "Recompute the stored full-text search vectors (PostgreSQL). Run after bulk edits."

    def handle(self, *args, **options):
        if not is_postgres():
            self.stdout.write("Not using PostgreSQL; search is computed on the fly. Nothing to do.")
            return
        for model in (GuidelineSection, ArchiveRecord):
            count = 0
            for obj in model.objects.all().iterator():
                update_search_vector(obj, model.SEARCH_FIELDS)
                count += 1
            self.stdout.write(f"{model._meta.verbose_name_plural}: {count} reindexed")
        self.stdout.write(self.style.SUCCESS("Search index rebuilt."))
