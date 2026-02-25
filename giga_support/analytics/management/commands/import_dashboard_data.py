"""
Django management command to import portable dashboard data.
Automatically injects local org_id and team_id from database.

Usage:
    ENV=local python manage.py import_dashboard_data --input dashboard_data.json
"""
import json
from django.core.management.base import BaseCommand
from django.db import transaction
from accounts.models import OrgConfig, Team
from agents.models import Agent, AgentTemplate
from analytics.models import DashboardView, DashboardChart, ChartFilter


class Command(BaseCommand):
    help = 'Import portable dashboard data and attach to local org/team'

    def add_arguments(self, parser):
        parser.add_argument(
            '--input',
            type=str,
            required=True,
            help='Input JSON file path'
        )
        parser.add_argument(
            '--org-id',
            type=str,
            default='da0364c3-44e9-4421-947f-e314f5246e12',
            help='Target org ID (default: da0364c3-44e9-4421-947f-e314f5246e12)'
        )
        parser.add_argument(
            '--team-id',
            type=str,
            help='Target team ID (optional, uses default team if not specified)'
        )

    def handle(self, *args, **options):
        input_file = options['input']
        target_org_id = options.get('org_id')
        target_team_id = options.get('team_id')
        
        try:
            # Get local org_id and team_id
            if target_org_id:
                org_config = OrgConfig.objects.filter(org_id=target_org_id).first()
                if not org_config:
                    self.stdout.write(self.style.ERROR(f'OrgConfig with org_id {target_org_id} not found'))
                    return
            else:
                org_config = OrgConfig.objects.first()
                if not org_config:
                    self.stdout.write(self.style.ERROR('No OrgConfig found in database'))
                    return
            
            local_org_id = org_config.org_id
            
            if target_team_id:
                team = Team.objects.filter(id=target_team_id, org_id=local_org_id).first()
                if not team:
                    self.stdout.write(self.style.ERROR(f'Team {target_team_id} not found for org {local_org_id}'))
                    return
                local_team_id = team.id
            else:
                team = Team.objects.filter(org_id=local_org_id, is_default=True).first()
                if not team:
                    team = Team.objects.filter(org_id=local_org_id).first()
                if not team:
                    self.stdout.write(self.style.ERROR(f'No teams found for org {local_org_id}'))
                    return
                local_team_id = team.id
            
            # Get user_id from any existing AgentTemplate
            existing_template = AgentTemplate.objects.first()
            local_user_id = existing_template.user_id if existing_template else 'system'
            
            self.stdout.write(f'Importing to org_id: {local_org_id}, team_id: {local_team_id}, user_id: {local_user_id}')
            
            # Load JSON data
            with open(input_file, 'r') as f:
                import_data = json.load(f)
            
            # Import with transaction - explicit model handling in export order
            with transaction.atomic():
                for item in import_data:
                    model_path = item['model']
                    pk = item['pk']
                    fields = item['fields']
                    
                    # Fill empty org_id, team_id, and user_id with local values
                    if 'org_id' in fields:
                        fields['org_id'] = local_org_id
                    if 'team_id' in fields:
                        fields['team_id'] = local_team_id
                    if 'user_id' in fields:
                        fields['user_id'] = local_user_id
                    
                    try:
                        # Explicit model handling in same order as export
                        if model_path == 'agents.AgentTemplate':
                            existing = AgentTemplate.objects.filter(pk=pk).first()
                            if existing:
                                for field, value in fields.items():
                                    setattr(existing, field, value)
                                existing.save()
                            else:
                                AgentTemplate.objects.create(id=pk, **fields)
                        
                        elif model_path == 'agents.Agent':
                            existing = Agent.objects.filter(pk=pk).first()
                            if existing:
                                for field, value in fields.items():
                                    setattr(existing, field, value)
                                existing.save()
                            else:
                                Agent.objects.create(id=pk, **fields)
                        
                        elif model_path == 'analytics.DashboardView':
                            existing = DashboardView.objects.filter(pk=pk).first()
                            if existing:
                                for field, value in fields.items():
                                    setattr(existing, field, value)
                                existing.save()
                            else:
                                DashboardView.objects.create(id=pk, **fields)
                        
                        elif model_path == 'analytics.DashboardChart':
                            existing = DashboardChart.objects.filter(pk=pk).first()
                            if existing:
                                for field, value in fields.items():
                                    setattr(existing, field, value)
                                existing.save()
                            else:
                                DashboardChart.objects.create(id=pk, **fields)
                        
                        elif model_path == 'analytics.ChartFilter':
                            # For ChartFilter, match by chart_id and field, not PK
                            chart_id = fields.get('chart_id')
                            field_name = fields.get('field')
                            
                            if chart_id and field_name:
                                existing = ChartFilter.objects.filter(
                                    chart_id=chart_id,
                                    field=field_name
                                ).first()
                                
                                if existing:
                                    # Update existing filter
                                    for field, value in fields.items():
                                        if field not in ['chart_id', 'field']:  # Don't update lookup fields
                                            setattr(existing, field, value)
                                    existing.save()
                                else:
                                    # Create new filter (let PK auto-increment)
                                    ChartFilter.objects.create(**fields)
                            else:
                                self.stdout.write(self.style.WARNING(f'Skipped ChartFilter ({pk}): missing chart_id or field'))
                        
                        else:
                            self.stdout.write(self.style.WARNING(f'Unknown model: {model_path}'))
                            
                    except Exception as e:
                        self.stdout.write(
                            self.style.WARNING(
                                f'Skipped {model_path} ({pk}): {str(e)[:100]}'
                            )
                        )
            
            self.stdout.write(self.style.SUCCESS(f'Import completed!'))
            
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Error: {str(e)}'))
            raise

