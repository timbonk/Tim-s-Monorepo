import logging
from collections import defaultdict
from typing import Any, Dict, Tuple, Union

import hdbscan
import numpy as np

logger = logging.getLogger('clustering')

def euclidean_distance(vec1, vec2):
    """Calculate euclidean distance between two vectors"""
    return np.linalg.norm(np.array(vec1) - np.array(vec2))

def cosine_similarity(vec1, vec2):
    """Calculate cosine similarity between two vectors"""
    norm1 = np.linalg.norm(vec1)
    norm2 = np.linalg.norm(vec2)
    if norm1 == 0 or norm2 == 0:
        return 0
    return np.dot(vec1, vec2) / (norm1 * norm2)

def cluster_with_hdbscan(
    embeddings: np.ndarray, 
    min_cluster_size: int = 5,
    min_samples: int = None,
    metric: str = 'cosine', #cosine
    cluster_selection_method: str = 'eom',
    return_clusterer: bool = False
) -> Union[Tuple[np.ndarray, Dict], Tuple[np.ndarray, Dict, Any]]:
    """
    Cluster embeddings using HDBSCAN algorithm
    
    Args:
        embeddings: NumPy array of embeddings to cluster
        min_cluster_size: Minimum size of clusters
        min_samples: Number of samples in a neighborhood for a point to be considered a core point
        metric: Distance metric to use
        cluster_selection_method: Method to select clusters ('eom' or 'leaf')
        return_clusterer: Whether to return the HDBSCAN clusterer object
        
    Returns:
        Tuple containing:
        - Array of cluster labels (-1 for noise points)
        - Dictionary of cluster statistics
        - (Optional) HDBSCAN clusterer object
    """
    logger.info(f"Clustering {len(embeddings)} embeddings with HDBSCAN")
    using_precomputed = False

    # If using cosine, compute distance matrix first
    if metric == "cosine":
        using_precomputed = True
        # Normalize the vectors for cosine distance
        normalized_embeddings = embeddings / np.linalg.norm(embeddings, axis=1)[:, np.newaxis]
        
        # Compute cosine distance matrix (1 - cosine similarity)
        distance_matrix = 1 - np.dot(normalized_embeddings, normalized_embeddings.T)
        
        # Initialize HDBSCAN with precomputed distance
        clusterer = hdbscan.HDBSCAN(
            min_cluster_size=min_cluster_size,
            min_samples=min_samples,
            metric='precomputed',
            cluster_selection_method=cluster_selection_method
        )
        
        # Fit with the distance matrix
        cluster_labels = clusterer.fit_predict(distance_matrix)

    else:
        # Initialize HDBSCAN
        clusterer = hdbscan.HDBSCAN(
            min_cluster_size=min_cluster_size,
            min_samples=min_samples,
            metric=metric,
            cluster_selection_method=cluster_selection_method
        )
        
        # Fit the model and get cluster labels
        cluster_labels = clusterer.fit_predict(embeddings)
    
    # Count number of clusters (excluding noise points labeled as -1)
    unique_clusters = set(label for label in cluster_labels if label != -1)
    num_clusters = len(unique_clusters)
    noise_points = np.sum(cluster_labels == -1)
    
    logger.info(f"HDBSCAN found {num_clusters} clusters and {noise_points} noise points")
    
    # Calculate cluster statistics
    cluster_stats = {}
    
    if num_clusters > 0:
        # Group embeddings by cluster
        cluster_dict = defaultdict(list)
        for i, label in enumerate(cluster_labels):
            if label != -1:  # Skip noise points
                cluster_dict[label].append(i)
        
        # Calculate cluster centers and distances
        for cluster_id, point_indices in cluster_dict.items():
            # Extract embeddings for this cluster
            cluster_embeddings = embeddings[point_indices]
            
            # Calculate cluster center (centroid)
            center = np.mean(cluster_embeddings, axis=0)
            
            # Calculate distances from points to center
            distances = [euclidean_distance(emb, center) for emb in cluster_embeddings]

            # When using precomputed distances, we can't use exemplars from HDBSCAN
            if using_precomputed:
                # Find the point closest to center as the exemplar
                exemplar_local_idx = np.argmin(distances)
                exemplar_global_idx = point_indices[exemplar_local_idx]

            else:
                # Get the exemplar (most representative point)
                exemplar_idx = clusterer.exemplars_[cluster_id]
                
                # Handle different exemplar_idx structures safely
                if exemplar_idx.size > 0:
                    if exemplar_idx.ndim > 1:
                        # If exemplar_idx is multi-dimensional, take the first index
                        exemplar_local_idx = exemplar_idx[0][0] if exemplar_idx.shape[1] > 0 else 0
                    else:
                        # If it's a 1D array, take the first element
                        exemplar_local_idx = exemplar_idx[0]
                    # Convert exemplar_local_idx to int before using as index
                    exemplar_global_idx = point_indices[int(exemplar_local_idx)]
                else:
                    # Fallback to the first point in the cluster
                    exemplar_global_idx = point_indices[0]
            
            # Store statistics
            cluster_stats[cluster_id] = {
                'size': len(point_indices),
                'center': center,
                'point_indices': point_indices,
                'exemplar_idx': exemplar_global_idx,
                'avg_distance_to_center': np.mean(distances),
                'max_distance_to_center': np.max(distances),
                'min_distance_to_center': np.min(distances)
            }

            logger.info(f"Cluster {cluster_id} has {len(point_indices)} points")
    
    # Return results
    if return_clusterer:
        return cluster_labels, cluster_stats, clusterer
    else:
        return cluster_labels, cluster_stats 
    
def merge_similar_clusters(
    cluster_labels: np.ndarray, 
    cluster_stats: Dict, 
    embeddings: np.ndarray, 
    similarity_threshold: float = 0.85,
    metric: str = 'cosine'
) -> Tuple[np.ndarray, Dict]:
    """
    Merge clusters whose centers are very similar
    
    Args:
        cluster_labels: Array of cluster labels from HDBSCAN
        cluster_stats: Dictionary of cluster statistics from HDBSCAN
        embeddings: Original embeddings used for clustering
        similarity_threshold: Threshold for merging clusters (0.0-1.0)
        metric: Distance metric to use ('cosine' or 'euclidean')
        
    Returns:
        Tuple containing:
        - New array of cluster labels
        - New dictionary of cluster statistics
    """
    logger.info(f"Post-processing to merge similar clusters with threshold {similarity_threshold}")
    
    if len(cluster_stats) <= 1:
        logger.info("No clusters to merge")
        return cluster_labels, cluster_stats
    
    # Create a mapping from current labels to new labels
    centers = {k: cluster_stats[k]['center'] for k in cluster_stats}
    merge_map = {k: k for k in cluster_stats}  # Initially, each cluster maps to itself
    
    # Track which clusters have been processed
    processed = set()
    
    # Compare all pairs of cluster centers
    for c1 in sorted(centers.keys()):
        if c1 in processed:
            continue
            
        # Find all clusters similar to c1
        similar_clusters = []
        for c2 in centers.keys():
            if c1 == c2 or c2 in processed:
                continue
                
            # Calculate similarity
            if metric == 'cosine':
                similarity = cosine_similarity(centers[c1], centers[c2])
                is_similar = similarity > similarity_threshold
            else:  # euclidean
                similarity = euclidean_distance(centers[c1], centers[c2])
                # For euclidean, lower values mean more similar
                is_similar = similarity < (1.0 - similarity_threshold)
            
            logger.info(f"Similarity between clusters {c1} and {c2}: {similarity}")
            
            if is_similar:
                similar_clusters.append((c2, similarity, cluster_stats[c2]['size']))
                logger.info(f"Clusters {c1} and {c2} are similar (similarity={similarity})")
        
        # If we found similar clusters, merge them into c1
        if similar_clusters:
            for c2, sim, _ in similar_clusters:
                merge_map[c2] = merge_map[c1]
                processed.add(c2)
                logger.info(f"Merging cluster {c2} into {c1}")
            
            processed.add(c1)
    
    # Apply the merges to create new cluster labels and recalculate stats
    new_labels = np.array([merge_map.get(label, label) if label != -1 else -1 
                           for label in cluster_labels])
    
    # Create new cluster statistics
    new_stats = {}
    unique_new_labels = set(new_labels[new_labels != -1])
    
    for label in unique_new_labels:
        indices = np.where(new_labels == label)[0]
        cluster_embeddings = embeddings[indices]
        center = np.mean(cluster_embeddings, axis=0)
        
        # Calculate distances from points to center
        distances = [euclidean_distance(emb, center) for emb in cluster_embeddings]
        
        # Find the point closest to center as exemplar
        exemplar_idx = indices[np.argmin(distances)]
        
        # Find original clusters that were merged
        original_clusters = [k for k, v in merge_map.items() if v == label]
        
        new_stats[label] = {
            'size': len(indices),
            'center': center,
            'point_indices': indices.tolist(),
            'exemplar_idx': exemplar_idx,
            'avg_distance_to_center': np.mean(distances),
            'max_distance_to_center': np.max(distances),
            'min_distance_to_center': np.min(distances),
            'original_clusters': original_clusters
        }
        
        if len(original_clusters) > 1:
            logger.info(f"New cluster {label} has {len(indices)} points (merged from clusters {original_clusters})")
    
    # Log summary
    logger.info(f"Reduced from {len(cluster_stats)} to {len(new_stats)} clusters")
    
    return new_labels, new_stats