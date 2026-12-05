import time

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from announcements.dispatch import process_dispatch
from announcements.models import AnnouncementNotificationDispatch


class Command(BaseCommand):
    help = "Submit due, explicitly confirmed TextBee SMS outbox records."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=20)
        parser.add_argument("--watch", action="store_true")
        parser.add_argument("--poll-seconds", type=float, default=5.0)

    def handle(self, *args, **options):
        if not settings.SMS_ENABLED:
            self.stdout.write("SMS_ENABLED is false; no provider requests were made.")
            return
        processed = 0
        while options["watch"] or processed < max(1, options["limit"]):
            dispatch_id = (
                AnnouncementNotificationDispatch.objects.filter(
                    mode=AnnouncementNotificationDispatch.MODE_LIVE,
                    status=AnnouncementNotificationDispatch.Status.QUEUED,
                    announcement__removed_at__isnull=True,
                    announcement__publish_date__lte=timezone.localdate(),
                ).order_by("created_at").values_list("pk", flat=True).first()
            )
            if dispatch_id is None:
                if not options["watch"]:
                    break
                time.sleep(max(options["poll_seconds"], 0.5))
                continue
            dispatch = process_dispatch(dispatch_id)
            processed += 1
            self.stdout.write(f"Dispatch {dispatch_id}: {dispatch.status}")
        self.stdout.write(self.style.SUCCESS(f"Processed {processed} SMS dispatch(es)."))

