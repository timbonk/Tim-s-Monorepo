"""
File tree generator for git sync - exports team agents to repo structure.

This module fetches team export data from giga_support via the GigaSupportClient
and converts it to filesystem format using the exporter module.
"""

from pathlib import Path
from typing import Dict

from clients.giga_support import giga_support_client
from git_sync.repo_writer import export_team_to_filesystem
from logger import GlobalLogger


async def generate_file_tree(team_id: str, org_id: str, output_dir: str) -> Dict:
    """
    Generate file tree by fetching data from giga_support and writing to filesystem.

    Uses the GigaSupportClient to fetch structured data, then converts it to
    YAML/JSON files in the repository format.

    This function is async because it uses the async GigaSupportClient to fetch
    data from giga_support API.
    """
    GlobalLogger.info(f"Generating file tree for team {team_id} in {output_dir}")

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # Fetch export data via GigaSupportClient
    GlobalLogger.info("Fetching team export data from giga_support")

    try:
        # Await the async client method
        export_data = await giga_support_client.get_team_export_data(
            team_id=team_id,
        )

        GlobalLogger.info(
            f"Received export data: {len(export_data.get('agents', []))} agents, "
            f"{len(export_data.get('shared_policies', []))} shared policies, "
            f"{len(export_data.get('shared_code', []))} shared code blocks"
        )

        # Convert to filesystem format
        summary = export_team_to_filesystem(export_data, output_path)

        GlobalLogger.info(
            f"File tree generation complete: "
            f"{summary['agent_count']} agents exported, "
            f"{len(summary.get('errors', []))} errors"
        )

        # Log agent names
        agents = export_data.get("agents", [])
        if agents:
            agent_names = [a["name"] for a in agents]
            GlobalLogger.info(f"Exported agents: {', '.join(agent_names)}")

        # Log errors
        for err in summary.get("errors", []):
            GlobalLogger.error(
                f"Export error ({err.get('type')}): {err.get('id')}: {err.get('error')}"
            )

        # Return summary in expected format
        return {
            "team_id": export_data["team_id"],
            "org_id": export_data["org_id"],
            "exported_at": export_data["exported_at"],
            "agent_count": summary["agent_count"],
            "exported_agents": [
                {
                    "agent_id": a["agent_id"],
                    "template_id": a["agent_template_id"],
                    "name": a["name"],
                    "version": a["version"],
                    "is_live": a.get("is_live", False),
                }
                for a in agents
            ],
            "errors": export_data.get("errors", []) + summary.get("errors", []),
        }

    except Exception as e:
        GlobalLogger.error(f"Failed to generate file tree: {str(e)}")
        raise
