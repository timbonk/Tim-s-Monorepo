from shared.utils.s3_client import S3Client
from logger import Backend

# Initialize the S3 client
s3_client = S3Client(bucket_name="gigaml-kb-data")

def generate_presigned_url(file_name: str, content_type: str = None, max_file_size: int = 100 * 1024 * 1024) -> dict:
    """
    Generate a pre-signed URL for uploading a file to S3.
    Args:
        file_name: The name of the file to be uploaded
        content_type: The content type of the file (optional)
        max_file_size: Maximum file size in bytes (default 100MB)
    Returns:
        dict: Pre-signed URL data containing url and fields for the POST request
    """
    try:
        return s3_client.generate_presigned_post_sync(
            key=file_name,
            content_type=content_type,
            max_file_size=max_file_size,
            expires_in=600
        )
    except Exception as e:
        print(f"Error generating pre-signed URL: {str(e)}")
        raise Exception("Error generating pre-signed URL")