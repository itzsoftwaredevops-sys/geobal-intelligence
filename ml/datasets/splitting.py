"""Deterministic anti-leakage grouped dataset splitting (prohibits random image splits)."""

from __future__ import annotations

import hashlib
import json
import random
from collections import Counter, defaultdict
from dataclasses import dataclass
from enum import StrEnum


class SplitStrategy(StrEnum):
    FARM_GROUPED = "FARM_GROUPED"
    GEO_GROUPED = "GEO_GROUPED"
    SESSION_GROUPED = "SESSION_GROUPED"
    PLANT_GROUPED = "PLANT_GROUPED"


@dataclass(frozen=True)
class SampleRecord:
    sample_id: str
    label: str
    group_id: str
    is_simulated: bool = False
    content_sha256: str | None = None
    source_group: str | None = None
    temporal_group: str | None = None
    geo_group: str | None = None
    explicit_partition: str | None = None


@dataclass(frozen=True)
class SplitManifest:
    strategy: SplitStrategy
    seed: int
    train: list[SampleRecord]
    val: list[SampleRecord]
    independent_test: list[SampleRecord]
    class_distribution: dict[str, int]
    manifest_hash_sha256: str

    def assert_zero_leakage(self) -> None:
        """Raise ValueError if any group_id or content_sha256 appears in more than one split."""
        train_groups = {r.group_id for r in self.train}
        val_groups = {r.group_id for r in self.val}
        test_groups = {r.group_id for r in self.independent_test}
        overlap = (
            (train_groups & val_groups)
            | (train_groups & test_groups)
            | (val_groups & test_groups)
        )
        if overlap:
            raise ValueError(f"Data leakage detected across splits for groups: {sorted(overlap)}")

        train_hashes = {
            r.content_sha256.lower().strip()
            for r in self.train
            if r.content_sha256 and r.content_sha256.strip()
        }
        val_hashes = {
            r.content_sha256.lower().strip()
            for r in self.val
            if r.content_sha256 and r.content_sha256.strip()
        }
        test_hashes = {
            r.content_sha256.lower().strip()
            for r in self.independent_test
            if r.content_sha256 and r.content_sha256.strip()
        }
        hash_overlap = (
            (train_hashes & val_hashes)
            | (train_hashes & test_hashes)
            | (val_hashes & test_hashes)
        )
        if hash_overlap:
            raise ValueError(
                "Duplicate content hash leakage detected across splits: "
                f"{sorted(h[:12] for h in hash_overlap)}"
            )

        for field_name in ("source_group", "temporal_group", "geo_group"):
            train_vals = {
                getattr(r, field_name).strip()
                for r in self.train
                if getattr(r, field_name) and getattr(r, field_name).strip()
            }
            val_vals = {
                getattr(r, field_name).strip()
                for r in self.val
                if getattr(r, field_name) and getattr(r, field_name).strip()
            }
            test_vals = {
                getattr(r, field_name).strip()
                for r in self.independent_test
                if getattr(r, field_name) and getattr(r, field_name).strip()
            }
            meta_overlap = (
                (train_vals & val_vals) | (train_vals & test_vals) | (val_vals & test_vals)
            )
            if meta_overlap:
                raise ValueError(
                    f"Protected {field_name} leakage detected across splits: "
                    f"{sorted(meta_overlap)}"
                )


def assert_calibration_excludes_test(
    calibration_ids: set[str] | list[str],
    test_ids: set[str] | list[str],
) -> None:
    """Reject any overlap between calibration/threshold-tuning IDs and held-out test IDs."""
    overlap = set(calibration_ids) & set(test_ids)
    if overlap:
        raise ValueError(
            f"Held-out test partition leakage into calibration detected: {sorted(overlap)[:5]}"
        )


def build_grouped_splits(
    records: list[SampleRecord],
    split_strategy: str | SplitStrategy,
    *,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    seed: int = 42,
) -> SplitManifest:
    """Split samples strictly by group_id; rejects RANDOM and rejects simulated records."""
    try:
        strategy = (
            split_strategy
            if isinstance(split_strategy, SplitStrategy)
            else SplitStrategy(str(split_strategy).upper())
        )
    except ValueError as exc:
        allowed = [s.value for s in SplitStrategy]
        raise ValueError(
            f"Unsupported split strategy {split_strategy!r}. Allowed: {allowed}. "
            "Random image-level splits are strictly prohibited."
        ) from exc

    if not records:
        raise ValueError("Cannot build splits from an empty record list.")

    simulated = [r.sample_id for r in records if r.is_simulated]
    if simulated:
        raise ValueError(
            f"Simulated/demo records are forbidden in ML datasets: {simulated[:5]}"
        )

    if train_ratio <= 0 or val_ratio <= 0 or train_ratio + val_ratio >= 1.0:
        raise ValueError("train_ratio and val_ratio must be > 0 and sum to < 1.0.")

    grouped: dict[str, list[SampleRecord]] = defaultdict(list)
    for rec in records:
        if not rec.group_id:
            raise ValueError(f"Record {rec.sample_id!r} is missing required group_id.")
        grouped[rec.group_id].append(rec)

    group_keys = sorted(grouped.keys())
    if len(group_keys) < 3:
        raise ValueError(
            "At least 3 distinct groups are required to produce train/val/independent_test splits."
        )

    # Non-cryptographic deterministic RNG strictly for reproducible grouped dataset splits.
    rng = random.Random(seed)  # noqa: S311
    rng.shuffle(group_keys)

    n_groups = len(group_keys)
    n_train = max(1, int(n_groups * train_ratio))
    n_val = max(1, int(n_groups * val_ratio))
    if n_train + n_val >= n_groups:
        n_train = max(1, n_groups - 2)
        n_val = 1

    train_keys = set(group_keys[:n_train])
    val_keys = set(group_keys[n_train : n_train + n_val])
    test_keys = set(group_keys[n_train + n_val :])

    train_records = [r for k in sorted(train_keys) for r in grouped[k]]
    val_records = [r for k in sorted(val_keys) for r in grouped[k]]
    test_records = [r for k in sorted(test_keys) for r in grouped[k]]

    class_dist = dict(sorted(Counter(r.label for r in records).items()))
    canonical_payload = json.dumps(
        {
            "strategy": strategy.value,
            "seed": seed,
            "train": sorted(r.sample_id for r in train_records),
            "val": sorted(r.sample_id for r in val_records),
            "independent_test": sorted(r.sample_id for r in test_records),
        },
        sort_keys=True,
    )
    digest = hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()

    manifest = SplitManifest(
        strategy=strategy,
        seed=seed,
        train=train_records,
        val=val_records,
        independent_test=test_records,
        class_distribution=class_dist,
        manifest_hash_sha256=digest,
    )
    manifest.assert_zero_leakage()
    return manifest
