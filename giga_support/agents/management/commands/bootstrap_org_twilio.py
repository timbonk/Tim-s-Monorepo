import json

from accounts.models import OrgConfig
from django.core.management.base import BaseCommand, CommandError
from logger import Backend
from services.twilio_service import bootstrap_org_twilio


class Command(BaseCommand):
    help = "Bootstrap Twilio resources for an organization by org_id."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--org-id",
            dest="org_id",
            required=True,
            help="Organization ID to bootstrap Twilio resources for",
        )

    def handle(self, *args, **options) -> None:
        org_id: str = options["org_id"]

        Backend.info(f"[TwilioCmd] Starting bootstrap for org_id={org_id}")
        try:
            org_config = OrgConfig.objects.get(org_id=org_id)

            result = bootstrap_org_twilio(
                org_config=org_config,
            )

            Backend.info(
                f"[TwilioCmd] Bootstrap success for org_id={org_id}, subaccount_sid={result.get('subaccount_sid')}"
            )
            self.stdout.write(self.style.SUCCESS("Bootstrap completed successfully."))
            self.stdout.write(json.dumps(result, indent=2))

        except Exception as exc:  # pylint: disable=broad-except
            Backend.error(f"[TwilioCmd] Bootstrap failed for org_id={org_id}: {exc}")
            raise CommandError(str(exc))
