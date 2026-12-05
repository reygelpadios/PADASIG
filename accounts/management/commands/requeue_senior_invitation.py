from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from accounts.invitations import requeue_invitation_with_new_token
from accounts.models import SeniorInvitation


class Command(BaseCommand):
    help = (
        "Invalidate the previous activation token and requeue one unactivated "
        "senior invitation without sending email."
    )

    def add_arguments(self, parser):
        parser.add_argument("invitation_id")
        parser.add_argument(
            "--confirm-not-accepted",
            action="store_true",
            help=(
                "Allow requeueing an uncertain provider outcome only after its "
                "transactional log confirms the request was not accepted."
            ),
        )

    def handle(self, *args, **options):
        try:
            invitation = requeue_invitation_with_new_token(
                options["invitation_id"],
                allow_uncertain=options["confirm_not_accepted"],
            )
        except SeniorInvitation.DoesNotExist as error:
            raise CommandError("Invitation not found.") from error
        except (TypeError, ValueError, ValidationError) as error:
            raise CommandError(str(error)) from error

        self.stdout.write(
            self.style.SUCCESS(
                f"Invitation {invitation.pk} was requeued with a new activation token. "
                "No email was sent."
            )
        )
