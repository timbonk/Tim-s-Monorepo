import argparse
import os
import sys
from copy import deepcopy
from typing import Any

from elasticsearch import Elasticsearch

from metrics.settings.call_settings import CALL_SETTINGS
from metrics.settings.chat_settings import CHAT_SETTINGS
from metrics.settings.email_settings import EMAIL_SETTINGS
from scripts.es_common import (
    build_index_to_org_name,
    deep_merge,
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


def _update_component_template_settings(
    client: Elasticsearch,
    template_name: str,
    settings_overlay: dict[str, Any],
) -> bool:
    """Merge the provided settings overlay into the component template's settings.

    Unlike mappings (which we overwrite in the mappings script), here we only
    overwrite keys explicitly defined in the overlay (e.g., index.final_pipeline),
    preserving any existing unrelated settings.
    """
    try:
        resp = client.cluster.get_component_template(name=template_name)
        if not resp:
            print(f"[WARN] No response for component template '{template_name}'")
            return False

        templates = resp.get("component_templates", [])
        if not templates or template_name != templates[0].get("name"):
            print(f"[WARN] Component template '{template_name}' not found")
            return False

        comp = templates[0]["component_template"]
        current_template = comp.get("template", {})
        current_settings = current_template.get("settings", {})

        merged_settings = deep_merge(current_settings, settings_overlay)

        updated_template = {
            **current_template,
            "settings": merged_settings,
        }

        client.cluster.put_component_template(
            name=template_name,
            body={
                "template": updated_template,
                "_meta": comp.get("_meta", {}),
            },
        )
        print(f"[✓] Updated component template settings '{template_name}'")
        return True
    except Exception as e:
        print(f"[ERROR] Failed to update component template '{template_name}': {e}")
        return False


def _resolve_settings_overlay(settings_cfg: dict[str, Any]) -> dict[str, Any]:
    """Return the explicit settings overlay from a settings config.

    We do not inject any runtime values; configs already contain the
    desired values (e.g., index.final_pipeline = "auto-updated-at").
    """
    return deepcopy(settings_cfg.get("settings", {})) or {}


def run(env: str, indices_csv: str | None, dry_run: bool) -> int:
    # Ensure ENV is exported so vault resolves environment-specific secrets if needed
    if env:
        os.environ["ENV"] = env

    client = get_es_client()
    try:
        # Resolve overlays once per data type
        call_overlay = _resolve_settings_overlay(CALL_SETTINGS)
        chat_overlay = _resolve_settings_overlay(CHAT_SETTINGS)
        email_overlay = _resolve_settings_overlay(EMAIL_SETTINGS)

        # Resolve target indices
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
            aliases_response = client.cat.aliases(format="json", h=["alias"])
            all_call_aliases = [
                a.get("alias")
                for a in aliases_response or []
                if isinstance(a, dict)
                and isinstance(a.get("alias"), str)
                and is_call_write_alias(a.get("alias"))
            ]

            indices_response = client.cat.indices(format="json", h=["index"])
            all_chat_indices = [
                i.get("index")
                for i in indices_response or []
                if isinstance(i, dict)
                and isinstance(i.get("index"), str)
                and is_chat_index(i.get("index"))
            ]
            all_email_indices = [
                i.get("index")
                for i in indices_response or []
                if isinstance(i, dict)
                and isinstance(i.get("index"), str)
                and is_email_index(i.get("index"))
            ]

            propelauth_org_ids = {oid for oid, _ in fetched_orgs}

            target_indices: list[str] = []

            for alias in all_call_aliases:
                org_id = extract_org_id_from_call_alias(alias)
                if org_id in propelauth_org_ids:
                    target_indices.append(alias)

            for index in all_chat_indices:
                org_id = extract_org_id_from_chat_index(index)
                if org_id in propelauth_org_ids:
                    target_indices.append(index)

            for index in all_email_indices:
                org_id = extract_org_id_from_email_index(index)
                if org_id in propelauth_org_ids:
                    target_indices.append(index)

        if not target_indices:
            print("No indices to process.")
            return 0

        # Update component template for calls (so new rollover indices inherit the setting)
        has_call_indices = any(is_call_write_alias(i) for i in target_indices)
        if has_call_indices:
            component_template_name = get_component_template_name("calls_base_settings", env)
            if dry_run:
                print(f"[{component_template_name}] Would merge settings overlay: {call_overlay}")
            else:
                print(f"\n=== Updating Component Template Settings ({component_template_name}) ===")
                _update_component_template_settings(client, component_template_name, call_overlay)

        # Update existing indices (calls via write alias, and chat indices)
        print("\n=== Updating Individual Index Settings ===")
        any_changed = False
        for index in sorted(set(target_indices)):
            try:
                org_name = index_to_org_name.get(index, "")
                if not client.indices.exists(index=index):
                    # Some ES clients return False for aliases on exists(index=...).
                    # Keep going so we still attempt to apply settings against aliases.
                    print(f"[{index}] ({org_name}) does not exist (attempting update anyway)")

                # Choose overlay by index type (skip unknown, matching mappings script behavior)
                overlay = None
                if is_call_write_alias(index):
                    overlay = call_overlay
                elif is_chat_index(index):
                    overlay = chat_overlay
                elif is_email_index(index):
                    overlay = email_overlay
                if overlay is None:
                    continue

                if dry_run:
                    settings_str = str(overlay.get("index", {}))
                    print(f"[{index}] ({org_name}) would apply settings: {settings_str}")
                    continue

                # For index updates, we only need to pass the inner settings object
                changed = False
                try:
                    client.indices.put_settings(index=index, body=overlay)
                    changed = True
                except Exception as e:
                    print(f"[ERROR] Failed to update settings for index='{index}': {e}")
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
            "Update Elasticsearch settings (index.final_pipeline) for chat/call/email indices "
            "and merge into the calls component template settings"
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
            "Comma-separated list of indices/aliases to update. "
            "If empty, targets all chat/call indices for known orgs."
        ),
    )
    # No runtime pipeline parameter; configs define the value.
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Do not apply changes; print what would change",
    )
    args = parser.parse_args()

    code = run(
        env=args.env,
        indices_csv=args.indices or None,
        dry_run=args.dry_run,
    )
    sys.exit(code)


if __name__ == "__main__":
    main()
