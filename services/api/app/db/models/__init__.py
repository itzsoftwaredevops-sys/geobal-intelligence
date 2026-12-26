"""Export all ORM models so Base.metadata discovers every table (43 tables total)."""

from app.db.models.agriculture import (
    Crop,
    CropCalendar,
    CropCycle,
    Farm,
    FarmMembership,
    Field,
)
from app.db.models.environment import (
    EnvironmentalRecord,
    SatelliteObservation,
    VegetationIndex,
    WeatherObservation,
)
from app.db.models.identity import (
    Membership,
    Organization,
    Permission,
    Role,
    RolePermission,
    Session,
    User,
)
from app.db.models.intelligence import (
    AdvisorySession,
    Alert,
    Prediction,
    Recommendation,
    RiskAssessment,
)
from app.db.models.ml import (
    Dataset,
    DatasetVersion,
    EvaluationRun,
    InferenceRecord,
    ModelVersion,
    TrainingExperiment,
)
from app.db.models.monitoring import FieldActivity, GrowthRecord, PestReport
from app.db.models.observations import (
    CropImage,
    Diagnosis,
    ExpertReview,
    FieldReport,
    Observation,
)
from app.db.models.operations import (
    AccountDeletionRequest,
    AuditLog,
    DataAccessGrant,
    DurableJob,
    IdempotencyRecord,
    Notification,
    Report,
)

__all__ = [
    "User",
    "Role",
    "Permission",
    "RolePermission",
    "Organization",
    "Membership",
    "Session",
    "Farm",
    "Field",
    "Crop",
    "CropCycle",
    "CropCalendar",
    "FarmMembership",
    "Observation",
    "CropImage",
    "Diagnosis",
    "FieldReport",
    "ExpertReview",
    "Prediction",
    "Recommendation",
    "RiskAssessment",
    "Alert",
    "AdvisorySession",
    "WeatherObservation",
    "SatelliteObservation",
    "VegetationIndex",
    "EnvironmentalRecord",
    "GrowthRecord",
    "PestReport",
    "FieldActivity",
    "Dataset",
    "DatasetVersion",
    "TrainingExperiment",
    "ModelVersion",
    "EvaluationRun",
    "InferenceRecord",
    "Notification",
    "AuditLog",
    "Report",
    "DataAccessGrant",
    "AccountDeletionRequest",
    "IdempotencyRecord",
    "DurableJob",
]
