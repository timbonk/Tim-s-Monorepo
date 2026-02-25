import argparse
import os
import sys
from typing import Any

from elasticsearch import Elasticsearch

from metrics.mapping.call_mapping import CALL_MAPPING
from metrics.mapping.call_mapping import ENFORCED_MAPPING as CALL_ENFORCED
from metrics.mapping.chat_mapping import UPDATED_MAPPING as CHAT_UPDATED
from metrics.mapping.email_mapping import UPDATED_MAPPING as EMAIL_UPDATED
from scripts.es_common import (
    build_index_to_org_name,
    extract_org_id_from_call_alias,
    extract_org_id_from_chat_index,
    extract_org_id_from_email_index,
    fetch_orgs,
    get_component_template_name,
    get_es_client,
    is_call_write_alias,
    is_chat_index,
    is_email_index,
)


def _put_missing_properties(
    client: Elasticsearch, index: str, desired_props: dict[str, Any]
) -> bool:
    """Unconditionally attempt to apply properties via put_mapping."""
    try:
        client.indices.put_mapping(index=index, properties=desired_props)
        return True
    except Exception as e:
        print(f"[ERROR] Failed to update mapping for index='{index}': {e}")
        return False


def _update_index_mapping(client: Elasticsearch, index: str, desired_props: dict[str, Any]) -> bool:
    """Update mapping for a specific index using provided properties (additive only)."""
    return _put_missing_properties(client, index, desired_props)


def _update_component_template_mapping(
    client: Elasticsearch, template_name: str, desired_mapping: dict[str, Any]
) -> bool:
    """
    Update the mapping in a component template.

    This ensures future rollover indices get the updated mappings.
    """
    try:
        # Get current component template
        response = client.cluster.get_component_template(name=template_name)

        if not response:
            return False

        component_templates = response.get("component_templates", [])
        if not component_templates or template_name != component_templates[0].get("name"):
            print(f"[WARN] Component template '{template_name}' not found")
            return False

        # Extract current template definition
        current_template = response["component_templates"][0]["component_template"]["template"]

        # Update the template with new mappings
        updated_template = {**current_template, "mappings": desired_mapping}

        # Put the updated component template
        client.cluster.put_component_template(
            name=template_name,
            body={
                "template": updated_template,
                "_meta": response["component_templates"][0]["component_template"].get("_meta", {}),
            },
        )

        print(f"[✓] Updated component template '{template_name}'")
        return True

    except Exception as e:
        print(f"[ERROR] Failed to update component template '{template_name}': {e}")
        return False


def run(env: str, indices_csv: str | None, dry_run: bool) -> int:
    # Ensure ENV is exported so vault resolves environment-specific secrets if needed
    if env:
        os.environ["ENV"] = env

    client = get_es_client()
    try:
        target_indices: list[str]
        index_to_org_name: dict[str, str] = {}
        fetched_orgs: list[tuple[str, str]] = []
        try:
            fetched_orgs = fetch_orgs()
            index_to_org_name = build_index_to_org_name(fetched_orgs)
        except Exception as e:
            print(f"[WARN] Failed to fetch orgs for name mapping: {e}")
            fetched_orgs = []
            index_to_org_name = {}

        if indices_csv:
            target_indices = [s.strip() for s in indices_csv.split(",") if s.strip()]
        else:
            # Step 1: Get all call write aliases from Elasticsearch
            aliases_response = client.cat.aliases(format="json", h=["alias"])
            all_call_aliases = [
                a.get("alias")
                for a in aliases_response or []
                if isinstance(a, dict)
                and isinstance(a.get("alias"), str)
                and is_call_write_alias(a.get("alias"))
            ]

            # Step 2: Get all chat indices from Elasticsearch
            indices_response = client.cat.indices(format="json", h=["index"])
            all_chat_indices = [
                i.get("index")
                for i in indices_response or []
                if isinstance(i, dict)
                and isinstance(i.get("index"), str)
                and is_chat_index(i.get("index"))
            ]

            # Step 2b: Get all email indices from Elasticsearch
            all_email_indices = [
                i.get("index")
                for i in indices_response or []
                if isinstance(i, dict)
                and isinstance(i.get("index"), str)
                and is_email_index(i.get("index"))
            ]

            # Step 3: Filter to only org IDs that exist in PropelAuth
            propelauth_org_ids = {oid for oid, _ in fetched_orgs}

            # Extract org_id from alias/index name and filter
            target_indices = []
            for alias in all_call_aliases:
                # Extract org_id from "calls_{org_id}_write"
                org_id = extract_org_id_from_call_alias(alias)
                if org_id in propelauth_org_ids:
                    target_indices.append(alias)

            for index in all_chat_indices:
                # Extract org_id from "chat_tickets_{org_id}"
                org_id = extract_org_id_from_chat_index(index)
                if org_id in propelauth_org_ids:
                    target_indices.append(index)

            for index in all_email_indices:
                # Extract org_id from "email_tickets_{org_id}"
                org_id = extract_org_id_from_email_index(index)
                if org_id in propelauth_org_ids:
                    target_indices.append(index)

        if not target_indices:
            print("No indices to process.")
            return 0

        # Update component template for calls first (so new rollover indices get updated mappings)
        # Note: Chat indices don't use component templates yet (not migrated to alias system)
        has_call_indices = any(is_call_write_alias(i) for i in target_indices)

        if has_call_indices:
            # Get environment-specific component template name
            component_template_name = get_component_template_name("calls_base_mappings", env)

            if dry_run:
                print(f"[{component_template_name}] Would update component template")
            else:
                print(f"\n=== Updating Component Template ({component_template_name}) ===")
                _update_component_template_mapping(
                    client, component_template_name, CALL_MAPPING.get("mappings", {})
                )

        print("\n=== Updating Individual Indices ===")
        any_changed = False
        for index in sorted(set(target_indices)):
            try:
                org_name = index_to_org_name.get(index, "")

                if not client.indices.exists(index=index):
                    print(f"[{index}] ({org_name}) does not exist")
                # Determine index type and mapping additions
                desired: dict[str, Any] | None = None
                if is_call_write_alias(index):
                    desired = CALL_ENFORCED
                elif is_chat_index(index):
                    desired = CHAT_UPDATED
                elif is_email_index(index):
                    desired = EMAIL_UPDATED
                else:
                    continue

                # If no desired mapping, skip
                if not desired:
                    continue

                if dry_run:
                    print(f"[{index}] ({org_name}) would update mapping (enforced properties)")
                    continue
                changed = _update_index_mapping(client, index, desired)
                any_changed |= changed
                print(f"[{index}] ({org_name}) updated={changed}")
            except Exception as e:
                print(f"[ERROR] Unexpected error processing index='{index}': {e}")
                continue

        return 0
    finally:
        client.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Update Elasticsearch mappings for chat/call/email indices and their component templates"
        )
    )
    parser.add_argument(
        "--env",
        required=False,
        default=os.environ.get("ENV", "dev"),
        help="Target environment (sets ENV for secrets)",
    )
    parser.add_argument(
        "--indices",
        required=False,
        default="",
        help=(
            "Comma-separated list of indices to update. If empty, all chat/call/email indices are targeted."
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Do not apply changes; print what would change",
    )
    args = parser.parse_args()

    code = run(env=args.env, indices_csv=args.indices or None, dry_run=args.dry_run)
    sys.exit(code)


if __name__ == "__main__":
    main()
