from __future__ import annotations

from collections.abc import Iterable
from copy import deepcopy
from typing import Any

from elasticsearch import Elasticsearch
from propelauth_py import init_base_auth
from shared.utils.vault import get_secret

from metrics.constants import (
    CALL_INDEX_PREFIX,
    CHAT_INDEX_PREFIX,
    EMAIL_INDEX_PREFIX,
    WRITE_ALIAS_SUFFIX,
)


def get_es_client() -> Elasticsearch:
    endpoint = get_secret("ELASTIC_ENDPOINT")
    api_key = get_secret("ELASTIC_API_KEY")
    return Elasticsearch(
        endpoint,
        api_key=api_key,
        retry_on_timeout=True,
        max_retries=2,
        request_timeout=10,
    )


def deep_merge(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    """Deep-merge dict b into a copy of a and return the copy.

    - Only keys in b are overwritten/added
    - Unspecified keys in a are preserved
    """
    result = deepcopy(a) if a else {}
    for k, v in (b or {}).items():
        if isinstance(v, dict) and isinstance(result.get(k), dict):
            result[k] = deep_merge(result[k], v)
        else:
            result[k] = v
    return result


def get_component_template_name(base_name: str, env: str) -> str:
    return f"{base_name}_{env}"


def is_call_write_alias(alias: str) -> bool:
    return alias.startswith(CALL_INDEX_PREFIX) and alias.endswith(WRITE_ALIAS_SUFFIX)


def is_chat_index(index: str) -> bool:
    return index.startswith(CHAT_INDEX_PREFIX)


def is_email_index(index: str) -> bool:
    return index.startswith(EMAIL_INDEX_PREFIX)


def extract_org_id_from_call_alias(alias: str) -> str | None:
    if is_call_write_alias(alias):
        # alias pattern: calls_{org_id}_write
        return alias[len(CALL_INDEX_PREFIX) : -len(WRITE_ALIAS_SUFFIX)]
    return None


def extract_org_id_from_chat_index(index: str) -> str | None:
    if is_chat_index(index):
        return index[len(CHAT_INDEX_PREFIX) :]
    return None


def extract_org_id_from_email_index(index: str) -> str | None:
    if is_email_index(index):
        return index[len(EMAIL_INDEX_PREFIX) :]
    return None


def fetch_orgs() -> list[tuple[str, str]]:
    """Fetch (org_id, org_name) from PropelAuth for the current ENV.

    Uses dict-style access to avoid SDK object coupling.
    """
    auth = init_base_auth(
        get_secret("AUTH_URL"),
        get_secret("AUTH_API_KEY"),
    )

    page_size = 100
    page_number = 0
    orgs: list[tuple[str, str]] = []

    while True:
        try:
            resp = auth.fetch_org_by_query(page_size=page_size, page_number=page_number)
            items = resp.orgs
            orgs.extend((item.org_id, item.name or "") for item in items)

            if not resp.has_more_results:
                break
            page_number += 1
        except Exception as e:
            print(f"[ERROR] Failed to fetch orgs from PropelAuth (page {page_number}): {e}")
            raise

    return orgs


def build_index_to_org_name(orgs: Iterable[tuple[str, str]]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for oid, name in orgs:
        mapping[f"{CALL_INDEX_PREFIX}{oid}{WRITE_ALIAS_SUFFIX}"] = name or ""
        mapping[f"{CHAT_INDEX_PREFIX}{oid}"] = name or ""
        mapping[f"{EMAIL_INDEX_PREFIX}{oid}"] = name or ""
    return mapping
