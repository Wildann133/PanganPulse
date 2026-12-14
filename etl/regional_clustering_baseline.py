"""Baseline tingkat harga. Jalankan dengan python etl/regional_clustering_baseline.py."""
from itertools import islice
from io import StringIO
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.cluster.vq import kmeans2
from scipy.spatial.distance import cdist


DATA = Path(__file__).resolve().parent / "data" / "processed"


def silhouette(distances, labels):
    scores = np.zeros(len(labels))
    for group in np.unique(labels):
        member = labels == group
        within = distances[member][:, member].sum(axis=1) / (member.sum() - 1)
        other = np.min([
            distances[member][:, labels == g].mean(axis=1)
            for g in np.unique(labels) if g != group
        ], axis=0)
        denom = np.maximum(within, other)
        scores[member] = np.divide(other - within, denom, out=np.zeros_like(other), where=denom > 0)
    return scores.mean()


def main():
    with (DATA / "clustering_matrix_after_ffill.csv").open(encoding="utf-8-sig") as source:
        sample = pd.read_csv(StringIO("".join(islice(source, 200))), dtype={"kode_daerah": str})
    prices = sample.set_index("kode_daerah", verify_integrity=True)
    if prices.index.hasnans:
        raise ValueError("Kode daerah kosong.")
    prices = prices.apply(pd.to_numeric, errors="raise")
    prices = prices.where(np.isfinite(prices) & (prices > 0))
    covered = prices.loc[:, prices.notna().mean() >= 0.90]
    complete = covered.dropna()
    complete = complete.loc[:, complete.std(ddof=0) > 0]
    if len(complete) < 10 or complete.shape[1] < 2:
        raise ValueError("Data lengkap terlalu sedikit untuk membandingkan cluster.")
    scaled = (complete - complete.mean()) / complete.std(ddof=0)
    x = scaled.to_numpy()
    distances = cdist(x, x)
    candidates = []
    for k in range(2, min(6, len(x) // 5) + 1):
        fits = []
        for seed in range(20):
            _, labels = kmeans2(x, k, iter=100, minit="++", seed=seed)
            if np.bincount(labels, minlength=k).min() < 5:
                continue
            centers = np.array([x[labels == i].mean(axis=0) for i in range(k)])
            fits.append((np.square(x - centers[labels]).sum(), labels))
        if fits:
            _, labels = min(fits, key=lambda fit: fit[0])
            score = silhouette(distances, labels)
            candidates.append((score, k, labels))
            print(f"k={k}, silhouette={score:.3f}")
    if not candidates:
        raise ValueError("Tidak ada solusi dengan minimal lima wilayah per cluster.")
    score, k, labels = max(candidates, key=lambda fit: fit[0])
    order = sorted(range(k), key=lambda i: x[labels == i].mean())
    clusters = pd.Series([order.index(i) + 1 for i in labels], index=complete.index, name="cluster")
    assignment = prices.index.to_frame(index=False).set_index("kode_daerah")
    assignment["cluster"] = clusters.astype("Int64")
    assignment["jumlah_harga_kosong"] = covered.isna().sum(axis=1)
    profile = complete.groupby(clusters).median()
    profile.insert(0, "jumlah_wilayah", clusters.value_counts())
    assert profile.jumlah_wilayah.sum() == len(complete)
    assignment.to_csv(DATA / "regional_clustering_baseline.csv")
    profile.to_csv(DATA / "regional_clustering_profiles.csv")
    print(f"Sampel {prices.shape}, fitur model {complete.shape}, sel tidak valid/kosong {prices.isna().sum().sum()}")
    print(f"Kode {prices.index[0]} sampai {prices.index[-1]}, k={k}, silhouette={score:.3f}")
    for group, row in scaled.groupby(clusters).mean().iterrows():
        print(group, int(profile.loc[group, "jumlah_wilayah"]), row.nsmallest(2).round(2).to_dict(), row.nlargest(2).round(2).to_dict())


if __name__ == "__main__":
    main()
