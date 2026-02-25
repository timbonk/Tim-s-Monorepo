import argparse
import asyncio
import fnmatch
import json
import logging
import sys
from typing import Any, Dict, List

from firecrawl import AsyncFirecrawlApp
from shared.utils.vault import get_secret

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def fetch_sitemap_urls(
    url: str, api_key: str, crawl_options: Dict[str, Any]
) -> List[str]:
    """
    Use the Firecrawl SDK to fetch URLs for a given website.
    """
    app = AsyncFirecrawlApp(api_key=api_key)

    # Ensure URL has a protocol
    if not url.startswith(("http://", "https://")):
        url = f"https://{url}"

    sitemap_only = crawl_options.get("sitemap_only", True)
    source_type = "sitemap" if sitemap_only else "website crawl"

    try:
        logger.info(
            f"Fetching URLs from {source_type} for {url} using Firecrawl SDK..."
        )

        # Call map_url with parameters directly, not nested in params object
        map_response = await app.map_url(
            url=url,
            sitemap_only=sitemap_only,
            include_subdomains=crawl_options.get("include_subdomains", False),
            limit=crawl_options.get("max_urls", 5000),
        )

        urls = map_response.links
        if not urls:
            logger.warning(f"Firecrawl returned no URLs for {url}")
            return []

        logger.info(f"Found {len(urls)} URLs from {source_type} for {url}")

        # Apply path filters if specified
        if path_filters := crawl_options.get("path_filters"):
            urls = [u for u in urls if any(pf in u for pf in path_filters)]
            logger.info(f"Applied path filters, remaining URLs: {len(urls)}")

        # Apply exclude patterns if specified
        if exclude_patterns := crawl_options.get("exclude_patterns"):
            urls = [
                u
                for u in urls
                if not any(fnmatch.fnmatch(u, pat) for pat in exclude_patterns)
            ]
            logger.info(f"Applied exclude patterns, remaining URLs: {len(urls)}")

        # Additional validation - filter out URLs from different domains
        base_domain = url.split("//")[-1].split("/")[0]
        original_count = len(urls)
        urls = [u for u in urls if base_domain in u]
        if len(urls) < original_count:
            logger.info(
                f"Filtered out {original_count - len(urls)} URLs from different domains"
            )

        # Apply max_urls limit again after filtering
        if (max_urls := crawl_options.get("max_urls")) and len(urls) > max_urls:
            logger.info(f"Limiting to {max_urls} URLs (from {len(urls)})")
            urls = urls[:max_urls]

        return urls

    except Exception as e:
        logger.error(f"An unexpected error occurred while fetching URLs for {url}: {e}")
        return []


async def generate_mapping(
    output_file: str, kb_id: str, start_url: str, crawl_options: Dict[str, Any]
) -> int:
    """
    Generates a mapping file by discovering URLs from a starting point.
    This is the main programmatic entrypoint.
    """
    try:
        api_key = get_secret("FIRECRAWL_API_KEY")
        if not api_key:
            logger.error("Error: FIRECRAWL_API_KEY not found in secrets")
            return 1

        discovered_urls = []
        sitemap_only = crawl_options.get("sitemap_only", True)

        # First, try sitemap if enabled
        if sitemap_only:
            logger.info(f"Attempting to fetch URLs from sitemap for {start_url}...")
            sitemap_crawl_opts = {**crawl_options, "sitemap_only": True}
            discovered_urls = await fetch_sitemap_urls(
                start_url, api_key, sitemap_crawl_opts
            )

        sitemap_fallback_threshold = crawl_options.get("sitemap_fallback_threshold", 10)
        sitemap_has_enough_urls = len(discovered_urls) >= sitemap_fallback_threshold

        # If sitemap failed or didn't have enough URLs, and fallback is allowed, do a full crawl
        if not sitemap_has_enough_urls and crawl_options.get("fallback", True):
            if sitemap_only:  # Only log if we didn't already try a full crawl
                logger.warning(
                    f"Sitemap for {start_url} returned {len(discovered_urls)} URLs "
                    f"(less than threshold of {sitemap_fallback_threshold}). "
                    "Falling back to a full website crawl."
                )

            crawl_crawl_opts = {**crawl_options, "sitemap_only": False}
            discovered_urls = await fetch_sitemap_urls(
                start_url, api_key, crawl_crawl_opts
            )

        if not discovered_urls:
            logger.error(
                f"No URLs could be discovered for {start_url} after all attempts."
            )
            return 1

        # Format the final list of URLs with their crawl options for the output file
        final_url_configs = []
        seen_urls = set()
        for url in discovered_urls:
            normalized_url = url.rstrip('/')
            if normalized_url not in seen_urls:
                final_url_configs.append({"is_enabled": True, "url": url})
                seen_urls.add(normalized_url)

        if len(final_url_configs) < len(discovered_urls):
            logger.info(
                f"Removed {len(discovered_urls) - len(final_url_configs)} duplicate URLs"
            )

        # Create the final mapping data structure
        mapping_data = [
            {
                "knowledge_base_id": kb_id,
                "crawl_options": crawl_options,
                "urls": final_url_configs,
            }
        ]

        with open(output_file, "w") as f:
            json.dump(mapping_data, f, indent=4)

        logger.info(f"Created {output_file} with {len(final_url_configs)} URLs")
        return 0

    except Exception as e:
        logger.error(f"An unexpected error occurred in generate_mapping: {e}")
        return 1


def main():
    """CLI entrypoint for testing and manual runs."""
    parser = argparse.ArgumentParser(
        description="Create a mapping.json file with URLs from FireCrawl"
    )
    parser.add_argument(
        "-u",
        "--start-url",
        required=True,
        help="URL to fetch links from using FireCrawl",
    )
    parser.add_argument("--kb-id", required=True, help="Knowledge base ID to use")
    parser.add_argument(
        "-o",
        "--output",
        default="mapping.json",
        help="Output filename (default: mapping.json)",
    )

    # FireCrawl map options
    firecrawl_group = parser.add_argument_group("FireCrawl options")
    firecrawl_group.add_argument(
        "--sitemap-only",
        action="store_true",
        default=True,
        help="Only use sitemap.xml for discovery (default behavior)",
    )
    firecrawl_group.add_argument(
        "--no-sitemap-only",
        action="store_false",
        dest="sitemap_only",
        help="Disable sitemap-only discovery",
    )
    firecrawl_group.add_argument(
        "--fallback",
        action="store_true",
        default=True,
        help="If sitemap fails, fallback to crawling for links (default: True)",
    )
    firecrawl_group.add_argument(
        "--no-fallback",
        action="store_false",
        dest="fallback",
        help="Disable fallback to crawling if sitemap fails",
    )
    firecrawl_group.add_argument(
        "--include-subdomains",
        action="store_true",
        help="Include URLs from subdomains when crawling",
    )
    firecrawl_group.add_argument(
        "--max-urls",
        type=int,
        default=5000,
        help="Maximum number of URLs to fetch (default: 5000)",
    )
    firecrawl_group.add_argument(
        "--path-filters",
        nargs="+",
        default=[],
        help="List of path filters to include (e.g., /docs /api)",
    )
    firecrawl_group.add_argument(
        "--exclude-patterns",
        nargs="+",
        default=[],
        help="List of patterns to exclude (e.g., *login* *signup*)",
    )
    firecrawl_group.add_argument(
        "--depth-limit", type=int, default=None, help="Maximum depth for crawling"
    )
    firecrawl_group.add_argument(
        "--sitemap-fallback-threshold",
        type=int,
        default=10,
        help="URL count threshold to trigger fallback from sitemap to full crawl",
    )

    args = parser.parse_args()

    # Pack crawl options into a dictionary
    crawl_options = {
        "sitemap_only": args.sitemap_only,
        "fallback": args.fallback,
        "include_subdomains": args.include_subdomains,
        "max_urls": args.max_urls,
        "path_filters": args.path_filters,
        "exclude_patterns": args.exclude_patterns,
        "depth_limit": args.depth_limit,
        "sitemap_fallback_threshold": args.sitemap_fallback_threshold,
    }

    # Run the main async function
    result = asyncio.run(
        generate_mapping(
            output_file=args.output,
            kb_id=args.kb_id,
            start_url=args.start_url,
            crawl_options=crawl_options,
        )
    )
    return result


if __name__ == "__main__":
    sys.exit(main())
