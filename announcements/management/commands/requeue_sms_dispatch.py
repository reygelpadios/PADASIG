from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from announcements.dispatch import requeue_failed_dispatch
from announcements.models import AnnouncementNotificationDispatch


class Command(BaseCommand):
    help = (
        "Requeue one definitively rejected TextBee dispatch without sending it. "
        "Submitted and unknown outcomes are refused to prevent duplicates."
    )

    def add_arguments(self, parser):
        parser.add_argument("dispatch_id", type=int)
        parser.add_argument("--confirm", action="store_true")

    def handle(self, *args, **options):
        if not options["confirm"]:
            raise CommandError(
                "Add --confirm to requeue this live dispatch. This command does not "
                "call TextBee, but a running SMS worker may process it immediately."
            )
        try:
            dispatch = requeue_failed_dispatch(options["dispatch_id"])
        except AnnouncementNotificationDispatch.DoesNotExist as error:
            raise CommandError("SMS dispatch not found.") from error
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from error
        self.stdout.write(
            self.style.SUCCESS(
                f"Dispatch {dispatch.pk} is queued. No TextBee request was made by this command."
            )
        )
