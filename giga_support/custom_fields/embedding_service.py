"""Embedding service for computing text embeddings using Gemini."""
import os
from typing import List
from urllib.parse import urlencode
import numpy as np
import requests
from logger import Backend
from shared.utils.vault import get_secret

# Set up API keys
if "GEMINI_API_KEY" not in os.environ:
    os.environ["GEMINI_API_KEY"] = get_secret("GEMINI_API_KEY")


def get_gemini_embedding(text: str, model: str = "gemini/gemini-embedding-001") -> List[float]:
    """Get embedding for a single text using Google's Generative AI API.
    
    Args:
        text: Text to get embedding for
        model: Model identifier (e.g., "gemini/gemini-embedding-001")
        
    Returns:
        Embedding vector as list of floats
    """
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY environment variable not set")
    
    # Extract model name from the full model identifier
    model_name = model.split("/", 1)[1] if "/" in model else model
    
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:embedContent?"
        + urlencode({"key": api_key})
    )
    
    headers = {
        "Content-Type": "application/json",
    }
    
    data = {
        "model": f"models/{model_name}",
        "content": {
            "parts": [
                {
                    "text": text
                }
            ]
        }
    }
    
    try:
        response = requests.post(url, headers=headers, json=data, timeout=30)
        
        if response.status_code != 200:
            raise Exception(f"Gemini API error: {response.status_code} - {response.text}")
        
        result = response.json()
        embedding = result.get("embedding", {}).get("values", [])
        
        if not embedding:
            raise Exception("No embedding returned from Gemini API")
        
        return embedding
        
    except requests.exceptions.RequestException as e:
        Backend.error(f"Request error calling Gemini API: {e}")
        raise
    except Exception as e:
        Backend.error(f"Error getting embedding: {e}")
        raise

def cosine_similarity(vec1, vec2) -> float:
    """Calculate cosine similarity between two vectors.    
    Args:
        vec1: First vector
        vec2: Second vector
        
    Returns:
        Cosine similarity score (0-1)
    """
    norm1 = np.linalg.norm(vec1)
    norm2 = np.linalg.norm(vec2)
    
    if norm1 == 0 or norm2 == 0:
        return 0
    
    return np.dot(vec1, vec2) / (norm1 * norm2)