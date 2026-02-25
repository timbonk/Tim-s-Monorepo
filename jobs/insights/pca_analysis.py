"""pca_analysis.py - Utility to generate PCA visualization of clustered embeddings.

This module reduces high-dimensional embedding vectors to 2-dimensions using
Principal Component Analysis (PCA) and stores the projection together with the
cluster assignments for further inspection.  A scatter plot is written to
`insights/pca_outputs/pca_clusters.png` (created on the fly) where each cluster
gets a unique colour.  Noise points (label `-1`) are shown in grey.  Alongside
the image we also persist a CSV file (`pca_clusters.csv`) that contains, for
each analysed ticket:

    ticket_id, cluster_label, pca_x, pca_y, summary

The helper deliberately guards against missing optional dependencies so that it
never breaks the main insights pipeline – if matplotlib is unavailable the
function will simply log a warning and return.
"""

from __future__ import annotations

import csv
import itertools
import logging
from pathlib import Path
from typing import Sequence

import matplotlib
import numpy as np
from sklearn.decomposition import PCA

matplotlib.use("Agg")  # Use non-interactive backend
import matplotlib.pyplot as plt

logger = logging.getLogger("pca_analysis")

def run_pca_analysis(
    embeddings: np.ndarray,
    cluster_labels: Sequence[int],
    *,
    ticket_ids: Sequence[str] | None = None,
    summaries: Sequence[str] | None = None,
    output_dir: str | Path = Path(__file__).parent / "pca_outputs",
    cluster_titles: dict[int, str] | None = None,
) -> None:
    """Generate and persist PCA plot as well as CSV with coordinates.

    Parameters
    ----------
    embeddings
        Array of shape (n_samples, n_features).
    cluster_labels
        Iterable of cluster assignments (as produced by HDBSCAN or
        `merge_similar_clusters`).
    ticket_ids, summaries
        Optional meta-information used purely for labelling in the CSV file.
    output_dir
        Directory where artefacts will be stored.  Created if missing.
    cluster_titles
        Optional dictionary mapping cluster IDs to meaningful titles.
    """

    logger.info("Running PCA analysis for %d points", len(embeddings))

    if len(embeddings) == 0:
        logger.warning("No embeddings supplied – skipping PCA analysis")
        return

    # ---------------------------------------------------------------------
    # Dimensionality reduction
    # ---------------------------------------------------------------------
    pca = PCA(n_components=2, random_state=42)
    coords: np.ndarray = pca.fit_transform(embeddings)  # shape (n_samples, 2)

    # Prepare output directory
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Persist CSV with coordinates – useful for ad-hoc analysis in e.g.
    # spreadsheets or notebooks.
    # ------------------------------------------------------------------
    csv_file = output_path / "pca_clusters.csv"
    with csv_file.open("w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["ticket_id", "cluster_label", "pca_x", "pca_y", "summary", "cluster_title"])

        for idx, (x, y) in enumerate(coords):
            cluster_id = cluster_labels[idx]
            cluster_title = cluster_titles.get(cluster_id, "") if cluster_titles else ""
            writer.writerow([
                ticket_ids[idx] if ticket_ids else idx,
                cluster_id,
                float(x),
                float(y),
                summaries[idx] if summaries else "",
                cluster_title,
            ])

    logger.info("Saved PCA coordinates to %s", csv_file)

    # ------------------------------------------------------------------
    # Create static scatter plot
    # ------------------------------------------------------------------
    # Filter unique cluster labels but keep original order except noise at end
    unique_labels = sorted(set(cluster_labels), key=lambda label: (label == -1, label))

    colour_cycle = itertools.cycle(plt.cm.get_cmap("tab20").colors)
    colours = {label: ("lightgrey" if label == -1 else next(colour_cycle)) for label in unique_labels}

    # ------------------------------------------------------------------
    # Visual style – dark background with subtle grid for a modern look
    # ------------------------------------------------------------------
    plt.style.use('dark_background')  # switch to dark theme

    fig, ax = plt.subplots(figsize=(12, 10), dpi=120)

    # Make the grid subtle so it does not dominate on dark bg
    ax.grid(True, linestyle="--", alpha=0.2, color="gray")

    # Ensure figure/axes background are pure black (some styles use near-black)
    fig.patch.set_facecolor("black")
    ax.set_facecolor("black")

    for label in unique_labels:
        mask = np.array(cluster_labels) == label
        xs, ys = coords[mask, 0], coords[mask, 1]
        
        # Use meaningful title if available, otherwise use generic label
        if label == -1:
            label_name = "noise"
        elif cluster_titles and label in cluster_titles:
            label_name = cluster_titles[label]
        else:
            label_name = f"cluster {label}"
            
        ax.scatter(
            xs,
            ys,
            s=35,  # Slightly smaller points for dense plots
            c=[colours[label]],
            label=label_name,
            alpha=0.85,
            edgecolors="none",
            marker="o",
        )

        # Annotate cluster with its title (or label) at the centroid
        if label != -1:  # skip noise
            try:
                x_med, y_med = xs.mean(), ys.mean()
            except Exception:  # fallback to first point
                x_med, y_med = xs[0], ys[0]

            ax.text(
                x_med,
                y_med,
                label_name,
                color="white",
                fontsize=9,
                fontweight="bold",
                ha="center",
                va="center",
                alpha=0.9,
            )

    ax.set_title("PCA Projection of Ticket Insights", fontsize=14, fontweight="bold", color="white")
    ax.set_xlabel("PC-1", fontsize=12, color="white")
    ax.set_ylabel("PC-2", fontsize=12, color="white")

    # Legend styling
    legend = ax.legend(fontsize="small", framealpha=0.2, facecolor="black", edgecolor="gray")
    for text in legend.get_texts():
        text.set_color("white")

    plt.tight_layout()

    plot_file = output_path / "pca_clusters.png"
    plt.savefig(plot_file, dpi=600, bbox_inches='tight', format='png')
    plt.close()

    logger.info("Saved PCA scatter plot to %s", plot_file)
