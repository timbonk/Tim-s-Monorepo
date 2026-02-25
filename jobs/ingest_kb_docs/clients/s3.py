import json
from logging import getLogger
from typing import Dict, List
from urllib.parse import ParseResult, urlparse

import boto3

logger = getLogger(__name__)

class S3Client:
    def __init__(self):
        self.client = boto3.client(
            's3',
            region_name='us-east-1',
        )

    def read_content_from_url(self, s3_url: str) -> List[Dict]:
        """
        Reads and returns the content from an S3 URL.
        
        Args:
            s3_url (str): The S3 URL in format 's3://bucket-name/path/to/file'
            
        Returns:
            str: The content of the S3 object
        """
        # Parse the S3 URL | Format: <scheme>://<netloc>/<path>;<params>?<query>#<fragment>
        parsed: ParseResult = urlparse(s3_url)
        if parsed.scheme != 's3':
            raise ValueError("Invalid S3 URL. Must start with 's3://'")
        
        # Extract bucket and key
        bucket = parsed.netloc
        key = parsed.path.lstrip('/')

        # Get the object from S3
        response = self.client.get_object(Bucket=bucket, Key=key)
        content = response['Body'].read().decode('utf-8')

        # Parse JSONL file into a list of dictionaries
        dict_list = [json.loads(line) for line in content.splitlines()]
        logger.info(f"Read {len(dict_list)} documents from S3")
        return dict_list

s3_client = S3Client()

