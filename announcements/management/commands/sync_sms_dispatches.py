import time

from django.conf import settings
from django.core.management.base import BaseCommand

from announcements.dispatch import sync_dispatch
from announcements.models import AnnouncementNotificationDispatch


class Command(BaseCommand):
    help = "Refresh TextBee delivery state for submitted live batches."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=50)
        parser.add_argument("--watch", action="store_true")
        parser.add_argument("--poll-seconds", type=float, default=15.0)

    def handle(self, *args, **options):
        if not settings.SMS_ENABLED:
            self.stdout.write("SMS_ENABLED is false; no provider requests were made.")
            return
        processed = 0
        while options["watch"] or processed < max(1, options["limit"]):
            dispatch_id = (
                AnnouncementNotificationDispatch.objects.filter(
                    mode=AnnouncementNotificationDispatch.MODE_LIVE,
                    provider_batch_id__gt="",
                    status__in=[
                        AnnouncementNotificationDispatch.Status.SUBMITTED,
                        AnnouncementNotificationDispatch.Status.PARTIAL_SUCCESS,
                        AnnouncementNotificationDispatch.Status.UNKNOWN,
                    ],
                ).order_by("updated_at").values_list("pk", flat=True).first()
            )
            if dispatch_id is None:
                if not options["watch"]:
                    break
                time.sleep(max(options["poll_seconds"], 0.5))
                continue
            dispatch = sync_dispatch(dispatch_id)
            processed += 1
            self.stdout.write(f"Dispatch {dispatch_id}: {dispatch.status}")
            if options["watch"]:
                time.sleep(max(options["poll_seconds"], 0.5))
        self.stdout.write(self.style.SUCCESS(f"Synchronized {processed} SMS dispatch(es)."))
