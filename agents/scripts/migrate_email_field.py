"""
Migration script to rename 'emails' field to 'messages' in email ticket indices.

This migration is needed because the EmailTicket type and ES mapping use 'messages',
but legacy Zendesk sync code was writing to 'emails'. This script copies the data
from 'emails' to 'messages' for all existing email tickets.

Usage:
    python -m scripts.migrate_email_field --env prod --dry-run
    python -m scripts.migrate_email_field --env prod
"""

import argparse
import os
import sys

from elasticsearch import Elasticsearch

from scripts.es_common import (
    build_index_to_org_name,
    extract_org_id_from_email_index,
    fetch_orgs,
    get_es_client,
    is_email_index,
)


def migrate_emails_to_messages(
    client: Elasticsearch,
    index: str,
    dry_run: bool = True,
) -> tuple[int, int]:
    """
    Migrate 'emails' field to 'messages' field for documents in the given index.

    Returns:
        Tuple of (total_matching_docs, updated_docs)
    """
    # First, count documents that have 'emails' field but not 'messages'
    count_query = {
        "query": {
            "bool": {
                "must": [
                    {"exists": {"field": "emails"}}
                ],
                "must_not": [
                    {"exists": {"field": "messages"}}
                ]
            }
        }
    }

    count_response = client.count(index=index, body=count_query)
    total_docs = count_response.get("count", 0)

    if total_docs == 0:
        return 0, 0

    if dry_run:
        return total_docs, 0

    # Use update_by_query to copy emails -> messages and remove emails
    update_query = {
        "script": {
            "source": """
                if (ctx._source.emails != null) {
                    ctx._source.messages = ctx._source.emails;
                    ctx._source.remove('emails');
                }
            """,
            "lang": "painless"
        },
        "query": {
            "bool": {
                "must": [
                    {"exists": {"field": "emails"}}
                ],
                "must_not": [
                    {"exists": {"field": "messages"}}
                ]
            }
        }
    }

    response = client.update_by_query(
        index=index,
        body=update_query,
        refresh=True,
        conflicts="proceed",
    )

    updated = response.get("updated", 0)
    failures = response.get("failures", [])

    if failures:
        print(f"  [WARN] {len(failures)} failures during migration")
        for failure in failures[:5]:  # Show first 5 failures
            print(f"    - {failure}")

    return total_docs, updated


def run(env: str, indices_csv: str | None, dry_run: bool) -> int:
    if env:
        os.environ["ENV"] = env

    client = get_es_client()

    try:
        # Fetch org info for display
        index_to_org_name: dict[str, str] = {}
        fetched_orgs: list[tuple[str, str]] = []
        try:
            fetched_orgs = fetch_orgs()
            index_to_org_name = build_index_to_org_name(fetched_orgs)
        except Exception as e:
            print(f"[WARN] Failed to fetch orgs for name mapping: {e}")

        # Determine target indices
        if indices_csv:
            target_indices = [s.strip() for s in indices_csv.split(",") if s.strip()]
        else:
            # Get all email indices
            indices_response = client.cat.indices(format="json", h=["index"])
            propelauth_org_ids = {oid for oid, _ in fetched_orgs}

            target_indices = []
            for i in indices_response or []:
                if not isinstance(i, dict):
                    continue
                index = i.get("index")
                if not isinstance(index, str) or not is_email_index(index):
                    continue
                org_id = extract_org_id_from_email_index(index)
                if org_id in propelauth_org_ids:
                    target_indices.append(index)

        if not target_indices:
            print("No email indices to process.")
            return 0

        print("\n=== Migrating 'emails' -> 'messages' field ===")
        print(f"Mode: {'DRY RUN' if dry_run else 'LIVE'}")
        print(f"Indices: {len(target_indices)}\n")

        total_migrated = 0
        total_found = 0

        for index in sorted(set(target_indices)):
            try:
                org_name = index_to_org_name.get(index, "")

                if not client.indices.exists(index=index):
                    print(f"[{index}] ({org_name}) does not exist, skipping")
                    continue

                found, migrated = migrate_emails_to_messages(client, index, dry_run)
                total_found += found
                total_migrated += migrated

                if found > 0:
                    if dry_run:
                        print(f"[{index}] ({org_name}) would migrate {found} documents")
                    else:
                        print(f"[{index}] ({org_name}) migrated {migrated}/{found} documents")
                else:
                    print(f"[{index}] ({org_name}) no documents need migration")

            except Exception as e:
                print(f"[ERROR] Failed to process index '{index}': {e}")
                continue

        print("\n=== Summary ===")
        if dry_run:
            print(f"Would migrate {total_found} documents across {len(target_indices)} indices")
        else:
            print(f"Migrated {total_migrated} documents across {len(target_indices)} indices")

        return 0

    finally:
        client.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Migrate 'emails' field to 'messages' in email ticket indices"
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
        help="Comma-separated list of indices to migrate. If empty, all email indices are targeted.",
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
