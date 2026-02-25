from django.core.management.base import BaseCommand
from analytics.services.dashboard_service import create_intents_drilldown_view
from services.types import TicketMedium


class Command(BaseCommand):
    help = 'Creates the intents drill-down dashboard view for testing'

    def add_arguments(self, parser):
        parser.add_argument(
            '--org-id',
            type=str,
            required=True,
            help='Organization ID to create the view for'
        )
        parser.add_argument(
            '--ticket-medium',
            type=str,
            default=TicketMedium.VOICE.value,
            choices=[TicketMedium.VOICE.value, TicketMedium.CHAT.value, TicketMedium.EMAIL.value],
            help='Ticket medium for the view'
        )

    def handle(self, *args, **options):
        org_id = options['org_id']
        ticket_medium = options['ticket_medium']
        
        self.stdout.write(f'Creating intents drill-down view for org {org_id} with medium {ticket_medium}...')
        
        try:
            view = create_intents_drilldown_view(org_id=org_id, ticket_medium=ticket_medium)
            self.stdout.write(
                self.style.SUCCESS(
                    f'Successfully created intents drill-down view with ID: {view.id}'
                )
            )
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(
                    f'Failed to create intents drill-down view: {str(e)}'
                )
            )
