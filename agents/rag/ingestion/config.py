from pydantic import BaseModel


class IngestionConfig(BaseModel):
    """Configuration for the ingestion pipeline"""
    index_name: str

    #these are not implemented as of now, but will be soon
    max_chunk_size: int = 8192
    contextual_chunking: bool = False
