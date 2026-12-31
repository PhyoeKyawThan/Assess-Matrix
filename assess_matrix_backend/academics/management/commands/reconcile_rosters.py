from django.core.management.base import BaseCommand, CommandError

from academics.models import Term
from academics.rosters import reconcile_rosters
from core.errors import Conflict


class Command(BaseCommand):
    help = "Preview missing section memberships. Use --apply to add them without removing history."

    def add_arguments(self, parser):
        parser.add_argument("--term-id", type=int, required=True)
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args, **options):
        try:
            counts = reconcile_rosters(options["term_id"], apply=options["apply"])
        except (Term.DoesNotExist, Conflict) as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(("Applied " if options["apply"] else "Dry run ") + str(counts))
