"""Phase 26A/26B/26C regression tests: TAX-01..06, DATA-01..10, SPLIT-01..08."""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest
from ml.datasets.governance import (
    AnnotationRecord,
    DatasetAuthorizationStatus,
    SourceClassification,
    compute_synthetic_inter_annotator_agreement,
    generate_synthetic_fixture_dataset,
    validate_annotation_records,
    validate_dataset_manifest,
    validate_partition_integrity,
)
from ml.datasets.splitting import (
    SampleRecord,
    SplitManifest,
    SplitStrategy,
    assert_calibration_excludes_test,
    build_grouped_splits,
)
from ml.taxonomy import (
    CropTaxon,
    DiseaseProposal,
    ExpertValidationEvidence,
    TaxonomyRegistry,
    TaxonStatus,
    build_default_proposed_taxonomy,
)


def test_tax01_to_tax06_taxonomy_contracts_and_fail_closed_readiness() -> None:
    tax = build_default_proposed_taxonomy()
    # TAX-01: valid proposed taxonomy for maize, rice, sorghum
    assert {c.crop_id for c in tax.crops} == {"maize", "rice", "sorghum"}
    assert tax.supported_production_classes() == ()

    # TAX-02: duplicate crop and disease identifiers rejected
    with pytest.raises(ValueError, match="Duplicate crop_id"):
        TaxonomyRegistry(
            version="0.1.0-test",
            crops=(CropTaxon("maize", "M1"), CropTaxon("maize", "M2")),
            proposals=(),
        )
    with pytest.raises(ValueError, match="Duplicate disease_id"):
        TaxonomyRegistry(
            version="0.1.0-test",
            crops=(CropTaxon("maize", "M"),),
            proposals=(
                DiseaseProposal("cls_a", "maize", "A"),
                DiseaseProposal("cls_a", "maize", "A2"),
            ),
        )

    # TAX-03: unsupported crop rejected
    with pytest.raises(ValueError, match="Unsupported crop"):
        tax.resolve_crop("cassava")
    assert tax.classify_label_status("cassava", "anything").status == "UNSUPPORTED"

    # TAX-04: unknown label handled safely
    unk = tax.classify_label_status("maize", "nonexistent_disease")
    assert unk.status == "UNKNOWN"
    assert unk.production_eligible is False

    # TAX-05: taxonomy version incompatibility rejected
    with pytest.raises(ValueError, match="version mismatch"):
        tax.check_taxonomy_compatibility("9.9.9")

    # TAX-06: proposed class cannot become production supported without real expert evidence
    with pytest.raises(ValueError, match="production_supported"):
        TaxonomyRegistry(
            version="0.1.0-test",
            crops=(CropTaxon("maize", "M"),),
            proposals=(
                DiseaseProposal(
                    "cls_a",
                    "maize",
                    "A",
                    status=TaxonStatus.PROPOSED_RESEARCH,
                    production_supported=True,
                ),
            ),
        )
    syn_reasons = tax.validate_production_readiness(
        evidence_by_disease_id={
            "maize_proposed_healthy": ExpertValidationEvidence(
                reviewer_id="syn-rev",
                qualification_reference="SYN-ONLY",
                evidence_uri_or_ref="syn-doc",
                taxonomy_version=tax.version,
                is_synthetic=True,
                approved=True,
            )
        }
    )
    assert any("synthetic validation evidence" in r for r in syn_reasons)
    assert len(tax.validate_production_readiness()) > 0


def test_data01_to_data10_dataset_provenance_and_filesystem_safety(tmp_path: Path) -> None:
    manifest = generate_synthetic_fixture_dataset(tmp_path, crop_id="maize", num_groups=6)
    # DATA-01: valid synthetic manifest passes
    validated = validate_dataset_manifest(manifest, tmp_path)
    assert len(validated) == len(manifest.records)

    first = manifest.records[0]

    # DATA-02: missing provenance rejected
    bad_prov = dataclasses.replace(
        manifest, records=(dataclasses.replace(first, provenance_ref=""),)
    )
    with pytest.raises(ValueError, match="provenance_ref"):
        validate_dataset_manifest(bad_prov, tmp_path)

    # DATA-03: invalid digest rejected
    bad_dig = dataclasses.replace(
        manifest, records=(dataclasses.replace(first, content_sha256="not-a-sha256"),)
    )
    with pytest.raises(ValueError, match="invalid SHA-256"):
        validate_dataset_manifest(bad_dig, tmp_path)

    # DATA-04: manifest-to-file digest mismatch rejected
    wrong_dig = dataclasses.replace(
        manifest, records=(dataclasses.replace(first, content_sha256="0" * 64),)
    )
    with pytest.raises(ValueError, match="digest mismatch"):
        validate_dataset_manifest(wrong_dig, tmp_path)

    # DATA-05: missing/unverified authorization rejected
    bad_auth = dataclasses.replace(
        manifest, authorization_status=DatasetAuthorizationStatus.UNVERIFIED
    )
    with pytest.raises(ValueError, match="authorization status"):
        validate_dataset_manifest(bad_auth, tmp_path)

    # DATA-06: real-data classification rejected under Phase 26 workflow
    real_rec = dataclasses.replace(
        manifest,
        records=(
            dataclasses.replace(
                first,
                is_synthetic=False,
                source_classification=SourceClassification.EXTERNAL_FIELD,
                authorization_status=DatasetAuthorizationStatus.AUTHORIZED_LICENSED_FIELD,
            ),
        ),
    )
    with pytest.raises(ValueError, match="synthetic-only"):
        validate_dataset_manifest(real_rec, tmp_path, allow_real_data=False)

    # DATA-07: path traversal rejected
    trav = dataclasses.replace(
        manifest, records=(dataclasses.replace(first, relative_path="../escape.png"),)
    )
    with pytest.raises(ValueError, match="traversal"):
        validate_dataset_manifest(trav, tmp_path)

    # DATA-08: unsafe external URL rejected
    ext_url = dataclasses.replace(
        manifest,
        records=(dataclasses.replace(first, relative_path="https://example.invalid/leaf.png"),),
    )
    with pytest.raises(ValueError, match="external URL"):
        validate_dataset_manifest(ext_url, tmp_path)

    # DATA-09: duplicate record identifier rejected
    dup_id = dataclasses.replace(manifest, records=(first, first))
    with pytest.raises(ValueError, match="Duplicate record_id"):
        validate_dataset_manifest(dup_id, tmp_path)

    # DATA-10: empty dataset rejected
    empty = dataclasses.replace(manifest, records=())
    with pytest.raises(ValueError, match="zero records"):
        validate_dataset_manifest(empty, tmp_path)


def test_split01_to_split08_and_synthetic_annotation_agreement(tmp_path: Path) -> None:
    manifest = generate_synthetic_fixture_dataset(tmp_path, crop_id="rice", num_groups=6)
    validate_partition_integrity(manifest.records)

    # SPLIT-01: deterministic split reproducibility
    samples = [
        SampleRecord(
            sample_id=r.record_id,
            label=r.proposed_disease_label,
            group_id=r.source_group,
            content_sha256=r.content_sha256,
            source_group=r.source_group,
            geo_group=r.geo_group,
            temporal_group=r.temporal_group,
        )
        for r in manifest.records
    ]
    sp1 = build_grouped_splits(samples, SplitStrategy.GEO_GROUPED, seed=99)
    sp2 = build_grouped_splits(samples, SplitStrategy.GEO_GROUPED, seed=99)
    assert sp1.manifest_hash_sha256 == sp2.manifest_hash_sha256

    r0, r1 = manifest.records[0], manifest.records[-1]
    assert r0.partition == "train" and r1.partition == "independent_test"

    # SPLIT-02: exact duplicate cross-split rejection
    with pytest.raises(ValueError, match="Exact duplicate"):
        validate_partition_integrity(
            (r0, dataclasses.replace(r1, content_sha256=r0.content_sha256))
        )

    # SPLIT-03: source-group leakage rejection
    with pytest.raises(ValueError, match="source_group leakage"):
        validate_partition_integrity((r0, dataclasses.replace(r1, source_group=r0.source_group)))

    # SPLIT-04: temporal-group leakage rejection
    with pytest.raises(ValueError, match="temporal_group leakage"):
        validate_partition_integrity(
            (r0, dataclasses.replace(r1, temporal_group=r0.temporal_group))
        )

    # SPLIT-05: geographic-group leakage rejection
    with pytest.raises(ValueError, match="geo_group leakage"):
        validate_partition_integrity((r0, dataclasses.replace(r1, geo_group=r0.geo_group)))

    # SPLIT-05b: SplitManifest.assert_zero_leakage also catches geo/source/temporal overlap
    leaky_manifest = SplitManifest(
        strategy=SplitStrategy.GEO_GROUPED,
        seed=1,
        train=[SampleRecord("a", "l1", "g1", geo_group="shared-geo")],
        val=[SampleRecord("b", "l1", "g2", geo_group="other-geo")],
        independent_test=[SampleRecord("c", "l1", "g3", geo_group="shared-geo")],
        class_distribution={"l1": 3},
        manifest_hash_sha256="a" * 64,
    )
    with pytest.raises(ValueError, match="geo_group leakage"):
        leaky_manifest.assert_zero_leakage()

    # SPLIT-06: conflicting explicit partition assignment rejected
    with pytest.raises(ValueError, match="Conflicting explicit partition"):
        validate_partition_integrity(
            (r0, dataclasses.replace(r0, partition="val", content_sha256="f" * 64))
        )

    # SPLIT-07: missing group metadata rejected when required
    with pytest.raises(ValueError, match="missing required"):
        validate_partition_integrity((dataclasses.replace(r0, geo_group=""),))

    # SPLIT-08: held-out test partition protected from calibration
    with pytest.raises(ValueError, match="calibration"):
        assert_calibration_excludes_test({"r1", "r2"}, {"r2", "r3"})

    # Synthetic annotation validation & agreement (never expert-validated)
    tax = build_default_proposed_taxonomy()
    anns = [
        AnnotationRecord("rec-1", "ann-a", "rice", "rice_proposed_healthy", tax.version),
        AnnotationRecord("rec-1", "ann-b", "rice", "rice_proposed_healthy", tax.version),
        AnnotationRecord("rec-2", "ann-a", "rice", "rice_proposed_healthy", tax.version),
        AnnotationRecord("rec-2", "ann-b", "rice", "rice_proposed_stress_a", tax.version),
    ]
    validate_annotation_records(anns, tax)
    summary = compute_synthetic_inter_annotator_agreement(anns)
    assert summary.pair_count == 2
    assert summary.raw_agreement == 0.5
    assert summary.disagreement_record_ids == ("rec-2",)
    assert summary.adjudication_required is True
    assert summary.synthetic_only is True
    assert summary.expert_validated is False
