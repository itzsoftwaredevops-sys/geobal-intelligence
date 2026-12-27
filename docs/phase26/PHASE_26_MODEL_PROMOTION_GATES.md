# GEOBAL INTELLIGENCE — Phase 26 Model Promotion Gates (`26I`)

**Implementation:** `ml/governance.py`
**Production Model Status:** `NOT_TRAINED` (`OD-ML-12`)
**Deployment Authorized:** `false`

## 1. Twenty Required Promotion Criteria

`evaluate_scientific_promotion(PromotionEvidenceBundle)` blocks promotion (`status="BLOCKED"`) unless ALL 20 independent criteria AND all fail-closed checks pass:
1. `dataset_authorization_and_licensing`
2. `consent_and_privacy_approval`
3. `agronomic_taxonomy_validation`
4. `annotation_quality_verified`
5. `dataset_provenance_verified`
6. `leakage_prevention_verified`
7. `training_reproducibility_verified`
8. `held_out_evaluation_verified`
9. `scientific_performance_thresholds_passed`
10. `calibration_verified`
11. `unknown_and_uncertainty_verified`
12. `robustness_evaluation_verified`
13. `subgroup_evaluation_verified`
14. `artifact_integrity_and_authenticity_verified`
15. `runtime_compatibility_verified`
16. `resource_constraints_verified`
17. `security_approval`
18. `scientific_expert_approval`
19. `governance_approval`
20. `project_owner_authorization`

## 2. Hard Fail-Closed Blocks

Even if all 20 boolean flags were set `True`, promotion remains `BLOCKED` whenever:
- `is_synthetic_only=True` or `evaluation_evidence_class == "SYNTHETIC_METRIC_ONLY"` (`GOV-04`).
- `artifact_integrity_valid=False` or `artifact_authenticity_verified=False` (`GOV-05`).
- `evaluation_valid=False` (`GOV-06`).
- `expert_approval_present=False` (`GOV-02`).
- `owner_authorization_present=False` (`GOV-03`).
- `sec_001_hold_active=True` (`GOV-07`).
- `operational_blockers_open > 0` (`GOV-09`, currently `16/16` open).

## 3. Drift Monitoring & Rollback Contracts

- `build_drift_monitoring_contract()` keeps `auto_retrain_enabled=False` and `feedback_collection_active=False`.
- `build_rollback_policy()` defaults to `NotTrainedInferenceBackend` and maps unknown model versions to `FAIL_CLOSED_MODEL_UNAVAILABLE`.
