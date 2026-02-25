from django.core.management.base import BaseCommand, CommandParser
from typing import List
import json
from logger import Backend
from clients.jobs import jobs_client


class Command(BaseCommand):
    help = "Queue subintent generation job for a given org/medium/level and optional parent path."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("org_id", type=str, help="Organization ID")
        parser.add_argument("ticket_medium", type=str, choices=["voice", "chat", "email"])
        parser.add_argument("level", type=int, choices=[1, 2, 3, 4, 5])
        # Parent path and parent intents are no longer needed; level controls grouping
        parser.add_argument("--days-back", type=int, default=30)
        parser.add_argument("--sample-limit", type=int, default=500)
        parser.add_argument("--min-cluster-fraction", type=float, default=0.02)
        parser.add_argument("--max-children-per-node", type=int, default=6)
        # No output path; this command queues an async job and prints job_id

    def handle(self, *args, **options):
        org_id: str = options["org_id"]
        medium: str = options["ticket_medium"]
        level: int = options["level"]
        days_back: int = options["days_back"]
        sample_limit: int = options["sample_limit"]
        min_cluster_fraction: float = options["min_cluster_fraction"]
        max_children_per_node: int = options["max_children_per_node"]


        payload = {
            "org_id": org_id,
            "ticket_medium": medium,
            "level": level,
            "days_back": days_back,
            "sample_limit": sample_limit,
            "min_cluster_fraction": min_cluster_fraction,
            "max_children_per_node": max_children_per_node,
        }

        Backend.info(f"Queueing subintent generation job: {payload}")
        resp = jobs_client.generate_subintents(payload)
        job_id = resp.get("job_id")
        self.stdout.write(self.style.SUCCESS(f"Queued subintent generation job_id={job_id}"))


