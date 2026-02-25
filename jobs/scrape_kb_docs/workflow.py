import json
import logging
from pathlib import Path
from typing import Dict

import jsonlines

from ingest_kb_docs.ingestion import IngestionPipeline, get_index
from ingest_kb_docs.kb_models import jsonl_to_text_documents
from scrape_kb_docs.crawl_urls import main as crawl_urls
from scrape_kb_docs.create_mapping import generate_mapping

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class WorkflowManager:
    def __init__(self):
        self.temp_dir = Path("temp")
        self.temp_dir.mkdir(exist_ok=True)

    async def ingest_documents(
        self, jsonl_file: Path, index_name: str, kb_id: str
    ) -> bool:
        """Ingest documents from a JSONL file into Elasticsearch."""
        try:
            with jsonlines.open(jsonl_file) as reader:
                json_content = list(reader)

            # Convert JSONL to TextDocument objects using shared helper
            text_docs = jsonl_to_text_documents(json_content, kb_id)

            # Get index and ingest
            elastic_index = await get_index(index_name)
            if elastic_index is None:
                logger.error(f"Elasticsearch index {index_name} does not exist")
                return False

            pipeline = IngestionPipeline(index=elastic_index, batch_size=50)
            result = await pipeline.ingest(text_docs)
            logger.info(f"Ingested {result['ingested']} documents for KB {kb_id}")
            return True

        except Exception as e:
            logger.error(f"Error ingesting documents: {str(e)}")
            return False

    async def process_kb_config(self, kb_config: Dict) -> None:
        """
        Process a single knowledge base configuration.
        
        Note: Scheduling/filtering by frequency is handled by the scheduler.
        This method processes whatever KB configs are passed to it.
        """
        org_id = kb_config["org_id"]
        kb_id = kb_config["knowledge_base_id"]
        urls = kb_config.get("urls", [])

        logger.info(f"Processing KB {kb_id} for org {org_id} with {len(urls)} URLs")

        index = f"knowledge_base_{org_id}"

        # Step 1: Create mapping for each URL
        for url_config in urls:
            # Check if URL has crawl_options (new format from database)
            crawl_options = url_config.get("crawl_options", {})
            url = url_config.get("url")

            if not url:
                logger.warning(f"Skipping URL config without URL: {url_config}")
                continue

            logger.info(f"Creating mapping for URL: {url}")
            mapping_file = self.temp_dir / f"mapping_{kb_id}_{hash(url)}.json"

            # Create mapping - prepare crawl options with defaults
            crawl_opts = {
                "sitemap_only": crawl_options.get("sitemap_only", True),
                "fallback": True,
                "include_subdomains": crawl_options.get("include_subdomains", False),
                "max_urls": crawl_options.get("max_urls", 5000),
                "path_filters": crawl_options.get("path_filters", []),
                "exclude_patterns": crawl_options.get("exclude_patterns", []),
                "depth_limit": crawl_options.get("depth_limit"),
                "sitemap_fallback_threshold": 10,
            }

            result = await generate_mapping(
                output_file=str(mapping_file),
                kb_id=kb_id,
                start_url=url,
                crawl_options=crawl_opts,
            )

            if result != 0:
                logger.error(f"Failed to create mapping for URL: {url}")
                continue

            # Verify mapping file exists and is properly formatted
            if not mapping_file.exists():
                logger.error(f"Mapping file {mapping_file} was not created")
                continue

            try:
                with open(mapping_file) as f:
                    mapping_data = json.load(f)
                    if not isinstance(mapping_data, list) or not mapping_data:
                        logger.error(
                            f"Mapping file {mapping_file} is empty or improperly formatted"
                        )
                        continue

                    # Extract just the URLs from the config
                    urls_to_crawl = []
                    for kb_cfg in mapping_data:
                        for url_cfg in kb_cfg.get("urls", []):
                            if url_cfg.get("is_enabled", True):
                                urls_to_crawl.append(url_cfg["url"])

                    if not urls_to_crawl:
                        logger.error(
                            f"No enabled URLs found in mapping file {mapping_file}"
                        )
                        continue

                    # Create a simple mapping file with just the URLs
                    simple_mapping = {"links": urls_to_crawl}
                    with open(mapping_file, "w") as f:
                        json.dump(simple_mapping, f, indent=4)

            except json.JSONDecodeError as e:
                logger.error(f"Mapping file {mapping_file} is not valid JSON: {str(e)}")
                continue

            # Step 2: Crawl URLs
            output_file = self.temp_dir / f"scraped_{kb_id}_{hash(url)}.jsonl"
            await crawl_urls(str(mapping_file), str(output_file))

            # Step 3: Ingest documents directly from local file
            ingest_success = await self.ingest_documents(output_file, index, kb_id)
            if not ingest_success:
                logger.error(f"Failed to ingest documents for URL: {url}")
                continue

            # Step 4: Cleanup temporary files
            try:
                if mapping_file.exists():
                    mapping_file.unlink()
                if output_file.exists():
                    output_file.unlink()
                logger.info(f"Cleaned up temp files for {url}")
            except Exception as e:
                logger.error(f"Error cleaning up temporary files: {str(e)}")
