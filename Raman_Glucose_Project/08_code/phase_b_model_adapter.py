"""Phase B model compatibility adapter with exact-spectrum authorization.

Only the Phase A patient-count partition guard is replaced. Estimator
construction, optional scaling, warning handling, state validation, and
prediction are inherited from the hash-pinned frozen Phase A implementation.
"""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np


EXPECTED_PHASE_A_MODEL_SHA256 = (
    "211880e080b41b29989763729e7bcbd57f0ef0e51bc542541f848afd6ad6ddbb"
)
EXPECTED_PHASE_B_TARGET_LOADER_SHA256 = (
    "f1eea62af9d8db6dbe2cd02a66e86ff43019ce3ce62dbb8368c12fecb677ce9e"
)
EXPECTED_METADATA_SHA256 = (
    "42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd"
)
EXPECTED_OUTER_MANIFEST_SHA256 = (
    "63d455b1ffa10805947b82fc5793d1ee63d4475142945e36a12b4d92cabcc4e0"
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


_FROZEN_SPEC = importlib.util.find_spec("raman_models")
if _FROZEN_SPEC is None or _FROZEN_SPEC.origin is None:
    raise RuntimeError("Frozen Phase A model module could not be resolved.")
_FROZEN_PATH = Path(_FROZEN_SPEC.origin).resolve()
_FROZEN_HASH_BEFORE_IMPORT = _sha256(_FROZEN_PATH)
if _FROZEN_HASH_BEFORE_IMPORT != EXPECTED_PHASE_A_MODEL_SHA256:
    raise RuntimeError(
        "Frozen Phase A model module hash mismatch before import: "
        f"expected {EXPECTED_PHASE_A_MODEL_SHA256}, "
        f"observed {_FROZEN_HASH_BEFORE_IMPORT}."
    )
frozen_models = importlib.import_module("raman_models")
if Path(frozen_models.__file__).resolve() != _FROZEN_PATH:
    raise RuntimeError("Imported model module origin differs from hash-gated path.")
if _sha256(_FROZEN_PATH) != EXPECTED_PHASE_A_MODEL_SHA256:
    raise RuntimeError("Frozen model module changed during import.")

from phase_b_preprocessing_adapter import (
    ExactSpectrumMembership,
    PhaseBMembershipError,
    _PhaseBTrainingFeatureBinding,
    _feature_matrix_hash,
)


TargetRecord = tuple[str, int, int, float]
_TARGET_BINDING_TOKEN = object()


def _canonical_target_value_hash(records: tuple[TargetRecord, ...]) -> str:
    digest = hashlib.sha256()
    for spectrum_id, source_row, patient_id, value in sorted(
        records, key=lambda row: (row[0], row[1], row[2])
    ):
        identity = f"{spectrum_id}|{source_row}|{patient_id}|".encode("utf-8")
        digest.update(len(identity).to_bytes(8, "big"))
        digest.update(identity)
        digest.update(np.asarray([value], dtype="<f8").tobytes())
    return digest.hexdigest()


def _target_binding_seal(
    *,
    fit_stage: str,
    outer_fold: int,
    inner_fold: int | None,
    membership_identity_hash: str,
    target_identity_value_hash: str,
    target_count: int,
    contract_origin: str,
    source_hashes: tuple[tuple[str, str], ...],
) -> str:
    state = {
        "fit_stage": fit_stage,
        "outer_fold": int(outer_fold),
        "inner_fold": inner_fold,
        "membership_identity_hash": membership_identity_hash,
        "target_identity_value_hash": target_identity_value_hash,
        "target_count": int(target_count),
        "contract_origin": contract_origin,
        "source_hashes": list(source_hashes),
    }
    return hashlib.sha256(
        json.dumps(state, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


@dataclass(frozen=True)
class _PhaseBDevelopmentTargetBinding:
    """Immutable development-only targets sealed to exact composite identities."""

    fit_stage: str
    outer_fold: int
    inner_fold: int | None
    membership_identity_hash: str
    target_records: tuple[TargetRecord, ...]
    target_identity_value_hash: str
    contract_origin: str
    source_hashes: tuple[tuple[str, str], ...]
    binding_seal_hash: str
    _construction_token: object

    def __post_init__(self) -> None:
        if self._construction_token is not _TARGET_BINDING_TOKEN:
            raise PhaseBMembershipError(
                "Target bindings must be issued by the governed development-target loader.",
                "UNGOVERNED_TARGET_BINDING",
            )
        self.validate_integrity()

    def validate_integrity(self) -> None:
        records = self.target_records
        keys = [(row[0], int(row[1]), int(row[2])) for row in records]
        values = np.asarray([row[3] for row in records], dtype=np.float64)
        if (
            not isinstance(records, tuple)
            or len(keys) == 0
            or len(set(keys)) != len(keys)
            or not np.isfinite(values).all()
            or tuple(sorted(records, key=lambda row: (row[0], row[1], row[2])))
            != records
        ):
            raise PhaseBMembershipError(
                "Development target binding records are invalid.",
                "INVALID_TARGET_BINDING",
            )
        value_hash = _canonical_target_value_hash(records)
        expected_seal = _target_binding_seal(
            fit_stage=self.fit_stage,
            outer_fold=self.outer_fold,
            inner_fold=self.inner_fold,
            membership_identity_hash=self.membership_identity_hash,
            target_identity_value_hash=value_hash,
            target_count=len(records),
            contract_origin=self.contract_origin,
            source_hashes=self.source_hashes,
        )
        if (
            value_hash != self.target_identity_value_hash
            or expected_seal != self.binding_seal_hash
        ):
            raise PhaseBMembershipError(
                "Development target binding integrity check failed.",
                "TARGET_BINDING_INTEGRITY_MISMATCH",
            )


def _mint_development_target_binding(
    *,
    fit_stage: str,
    outer_fold: int,
    inner_fold: int | None,
    membership_identity_hash: str,
    target_values: dict[tuple[str, int, int], float],
    contract_origin: str,
    source_hashes: tuple[tuple[str, str], ...],
) -> _PhaseBDevelopmentTargetBinding:
    records: tuple[TargetRecord, ...] = tuple(
        (str(key[0]), int(key[1]), int(key[2]), float(value))
        for key, value in sorted(target_values.items())
    )
    value_hash = _canonical_target_value_hash(records)
    seal = _target_binding_seal(
        fit_stage=fit_stage,
        outer_fold=outer_fold,
        inner_fold=inner_fold,
        membership_identity_hash=membership_identity_hash,
        target_identity_value_hash=value_hash,
        target_count=len(records),
        contract_origin=contract_origin,
        source_hashes=source_hashes,
    )
    return _PhaseBDevelopmentTargetBinding(
        fit_stage=fit_stage,
        outer_fold=int(outer_fold),
        inner_fold=inner_fold,
        membership_identity_hash=membership_identity_hash,
        target_records=records,
        target_identity_value_hash=value_hash,
        contract_origin=contract_origin,
        source_hashes=source_hashes,
        binding_seal_hash=seal,
        _construction_token=_TARGET_BINDING_TOKEN,
    )


def _fit_model_numerical_state(
    instance: frozen_models.FrozenRamanRegressor,
    X: np.ndarray,
    y: np.ndarray,
    ids: np.ndarray,
    patients: np.ndarray,
) -> frozen_models.FrozenRamanRegressor:
    """Exact frozen fit suffix after external partition authorization."""

    unique_patients = np.unique(patients)
    order = np.argsort(ids, kind="mergesort")
    X, y, ids, patients = X[order], y[order], ids[order], patients[order]
    instance.training_spectrum_id_hash = frozen_models._strings_hash(ids)
    instance.training_patient_id_hash = frozen_models._array_hash(
        np.sort(unique_patients)
    )
    instance.training_spectrum_count = len(X)
    instance.training_patient_count = len(unique_patients)
    instance.scaler = (
        frozen_models.StandardScaler(**frozen_models.SCALER_PARAMETERS)
        if instance.uses_scaler
        else None
    )
    if instance.scaler is not None:
        X_fit = instance.scaler.fit_transform(X)
        state = {
            name: frozen_models._value_hash(getattr(instance.scaler, name))
            for name in (
                "mean_",
                "var_",
                "scale_",
                "n_features_in_",
                "n_samples_seen_",
            )
            if hasattr(instance.scaler, name)
        }
        if not all(
            frozen_models._finite(getattr(instance.scaler, name))
            for name in ("mean_", "var_", "scale_")
            if hasattr(instance.scaler, name)
        ):
            raise frozen_models.ModelNumericalError(
                "Non-finite scaler state.", "NONFINITE_SCALER_STATE"
            )
        instance.scaler_state_hash = frozen_models._value_hash(state)
        instance.scaler_parameter_hash = frozen_models._value_hash(
            frozen_models.SCALER_PARAMETERS
        )
        instance.zero_variance_feature_count = int(
            np.count_nonzero(instance.scaler.var_ == 0)
        )
        instance.scaler_state_is_finite = True
    else:
        X_fit = X
        instance.scaler_state_hash = ""
        instance.scaler_parameter_hash = ""
        instance.zero_variance_feature_count = 0
        instance.scaler_state_is_finite = True
    instance.estimator = instance._estimator()
    instance.warning_messages = instance._fit_with_warning_capture(
        instance.estimator, X_fit, y
    )
    instance._validate_estimator_state()
    instance.complete_model_state_hash = frozen_models._value_hash(
        {
            "configuration": instance.parameter_hash,
            "training_spectrum": instance.training_spectrum_id_hash,
            "training_patients": instance.training_patient_id_hash,
            "scaler": instance.scaler_state_hash,
            "estimator": instance.estimator_state_hash,
            "fit_stage": instance.fit_stage,
            "outer": instance.outer_fold,
            "inner": instance.inner_fold,
        }
    )
    instance.is_fitted = True
    return instance


class PhaseBCompatibleRamanRegressor(frozen_models.FrozenRamanRegressor):
    """Frozen numerical regressor with internally derived Phase B authorization."""

    def __init__(
        self,
        model_configuration: dict,
        fit_stage: str,
        outer_fold: int,
        inner_fold: int | None,
        project_root: str | Path,
    ) -> None:
        super().__init__(model_configuration, fit_stage, outer_fold, inner_fold)
        self.project_root = Path(project_root).resolve()
        self.membership = ExactSpectrumMembership.from_frozen_phase_b_manifests(
            self.project_root,
            fit_stage=fit_stage,
            outer_fold=int(outer_fold),
            inner_fold=inner_fold,
        )
        if self.membership.contract_origin != "FROZEN_PHASE_B_MANIFESTS":
            raise PhaseBMembershipError(
                "Production model fitting requires frozen Phase B manifest authorization.",
                "NONPRODUCTION_MEMBERSHIP_CONTRACT",
            )
        self.membership_identity_hash = self.membership.authorized_identity_hash

    def validate_fit_membership(
        self,
        spectrum_ids: object,
        source_rows: object,
        patient_ids: object,
        n_rows: int,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        return self.membership.validate_received(
            spectrum_ids, source_rows, patient_ids, n_rows
        )

    def load_development_target_binding(self) -> _PhaseBDevelopmentTargetBinding:
        """Load only frozen outer-development targets and bind the fit subset."""

        loader_path = (
            self.project_root
            / "08_code"
            / "23_run_phase_b_random_spectrum_leakage.py"
        )
        metadata_path = self.project_root / "01_raw_extracted" / "metadata.csv"
        outer_manifest_path = (
            self.project_root
            / "05_modeling"
            / "phase_b_random_spectrum_leakage"
            / "outer_spectrum_fold_manifest.csv"
        )
        hashes_before = {
            "23_run_phase_b_random_spectrum_leakage.py": _sha256(loader_path),
            "metadata.csv": _sha256(metadata_path),
            "outer_spectrum_fold_manifest.csv": _sha256(outer_manifest_path),
        }
        expected_hashes = {
            "23_run_phase_b_random_spectrum_leakage.py": EXPECTED_PHASE_B_TARGET_LOADER_SHA256,
            "metadata.csv": EXPECTED_METADATA_SHA256,
            "outer_spectrum_fold_manifest.csv": EXPECTED_OUTER_MANIFEST_SHA256,
        }
        if hashes_before != expected_hashes:
            raise PhaseBMembershipError(
                "Development-target provenance hash gate failed.",
                "TARGET_SOURCE_HASH_MISMATCH",
            )

        specification = importlib.util.spec_from_file_location(
            "_phase_b_hash_gated_target_loader", loader_path
        )
        if specification is None or specification.loader is None:
            raise PhaseBMembershipError(
                "Development-target loader could not be resolved.",
                "TARGET_LOADER_UNAVAILABLE",
            )
        module = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(module)
        loaded, provenance = module.load_frozen_development_targets(
            metadata_path, outer_manifest_path, self.outer_fold
        )

        outer_development_keys = (
            self.membership.authorized_keys | self.membership.inner_validation_keys
        )
        loaded_keys = frozenset(loaded)
        if (
            loaded_keys != outer_development_keys
            or loaded_keys & self.membership.outer_test_keys
            or int(provenance.get("outer_test_target_count_loaded", -1)) != 0
        ):
            raise PhaseBMembershipError(
                "Target loader did not return the exact frozen outer-development set.",
                "DEVELOPMENT_TARGET_AUTHORIZATION_MISMATCH",
            )
        selected = {key: loaded[key] for key in self.membership.authorized_keys}
        if frozenset(selected) != self.membership.authorized_keys:
            raise PhaseBMembershipError(
                "Fit targets do not exactly match the authorized training set.",
                "TARGET_MEMBERSHIP_MISMATCH",
            )

        hashes_after = {
            "23_run_phase_b_random_spectrum_leakage.py": _sha256(loader_path),
            "metadata.csv": _sha256(metadata_path),
            "outer_spectrum_fold_manifest.csv": _sha256(outer_manifest_path),
        }
        if hashes_after != hashes_before or hashes_after != expected_hashes:
            raise PhaseBMembershipError(
                "A development-target provenance source changed during loading.",
                "TARGET_SOURCE_CHANGED_DURING_LOAD",
            )
        source_hashes = tuple(sorted(hashes_after.items()))
        return _mint_development_target_binding(
            fit_stage=self.fit_stage,
            outer_fold=self.outer_fold,
            inner_fold=self.inner_fold,
            membership_identity_hash=self.membership_identity_hash,
            target_values=selected,
            contract_origin="FROZEN_PHASE_B_DEVELOPMENT_TARGET_LOADER",
            source_hashes=source_hashes,
        )

    def validate_feature_binding(
        self,
        X: np.ndarray,
        ids: np.ndarray,
        feature_binding: _PhaseBTrainingFeatureBinding,
    ) -> None:
        if not isinstance(feature_binding, _PhaseBTrainingFeatureBinding):
            raise PhaseBMembershipError(
                "A fitted Phase B preprocessing feature binding is required.",
                "MISSING_FEATURE_BINDING",
            )
        feature_binding.validate_integrity()
        if (
            feature_binding.fit_stage != self.fit_stage
            or feature_binding.outer_fold != self.outer_fold
            or feature_binding.inner_fold != self.inner_fold
            or feature_binding.membership_identity_hash
            != self.membership_identity_hash
            or feature_binding.feature_matrix_hash != _feature_matrix_hash(X, ids)
        ):
            raise PhaseBMembershipError(
                "Model features do not match the authorized preprocessing binding.",
                "FEATURE_BINDING_MISMATCH",
            )

    def validate_target_binding(
        self,
        ids: np.ndarray,
        source_rows: np.ndarray,
        patients: np.ndarray,
        target_binding: _PhaseBDevelopmentTargetBinding,
    ) -> np.ndarray:
        if not isinstance(target_binding, _PhaseBDevelopmentTargetBinding):
            raise PhaseBMembershipError(
                "A sealed development-only target binding is required.",
                "MISSING_TARGET_BINDING",
            )
        target_binding.validate_integrity()
        source_hashes = dict(target_binding.source_hashes)
        expected_hashes = {
            "23_run_phase_b_random_spectrum_leakage.py": EXPECTED_PHASE_B_TARGET_LOADER_SHA256,
            "metadata.csv": EXPECTED_METADATA_SHA256,
            "outer_spectrum_fold_manifest.csv": EXPECTED_OUTER_MANIFEST_SHA256,
        }
        target_keys = frozenset(
            (str(row[0]), int(row[1]), int(row[2]))
            for row in target_binding.target_records
        )
        if (
            target_binding.contract_origin
            != "FROZEN_PHASE_B_DEVELOPMENT_TARGET_LOADER"
            or target_binding.fit_stage != self.fit_stage
            or target_binding.outer_fold != self.outer_fold
            or target_binding.inner_fold != self.inner_fold
            or target_binding.membership_identity_hash
            != self.membership_identity_hash
            or target_keys != self.membership.authorized_keys
            or target_keys & self.membership.outer_test_keys
            or source_hashes != expected_hashes
        ):
            raise PhaseBMembershipError(
                "Targets do not match the authorized frozen development binding.",
                "TARGET_BINDING_MISMATCH",
            )
        target_map = {
            (str(row[0]), int(row[1]), int(row[2])): float(row[3])
            for row in target_binding.target_records
        }
        received_keys = [
            (str(spectrum_id), int(source_row), int(patient_id))
            for spectrum_id, source_row, patient_id in zip(
                ids, source_rows, patients, strict=True
            )
        ]
        try:
            y = np.asarray([target_map[key] for key in received_keys], dtype=np.float64)
        except KeyError as exc:
            raise PhaseBMembershipError(
                "A received identity has no bound development target.",
                "TARGET_BINDING_MISMATCH",
            ) from exc
        if len(y) != len(ids) or not np.isfinite(y).all():
            raise frozen_models.ModelContractError(
                "Bound targets must be finite and match X rows.", "INVALID_Y"
            )
        return y

    def fit(
        self,
        X_train: np.ndarray,
        spectrum_ids: np.ndarray,
        source_rows: np.ndarray,
        patient_ids: np.ndarray,
        feature_binding: _PhaseBTrainingFeatureBinding,
        target_binding: _PhaseBDevelopmentTargetBinding,
    ) -> "PhaseBCompatibleRamanRegressor":
        """Fit unchanged frozen model numerics after exact authorization."""

        X = self._X(X_train)
        ids = self._spectrum_ids(spectrum_ids, len(X))
        patients = self._patient_ids(patient_ids, len(X))

        # Membership and feature provenance are validated before any target is
        # exposed or any scaler/estimator is constructed or fitted.
        _, authorized_rows, membership_patients = self.validate_fit_membership(
            ids, source_rows, patients, len(X)
        )
        if not np.array_equal(patients, membership_patients):
            raise PhaseBMembershipError(
                "Patient identities changed during validation.",
                "IDENTITY_VALIDATION_MISMATCH",
            )
        if len(X) == 4341:
            raise frozen_models.ModelContractError(
                "Fitting on all 4341 spectra is prohibited.",
                "GLOBAL_FIT_PROHIBITED",
            )
        self.validate_feature_binding(X, ids, feature_binding)
        y = self.validate_target_binding(
            ids, authorized_rows, membership_patients, target_binding
        )

        _fit_model_numerical_state(self, X, y, ids, patients)
        bound_state = {
            "legacy_complete_model_state_hash": self.complete_model_state_hash,
            "membership_identity_hash": self.membership_identity_hash,
            "contract_origin": self.membership.contract_origin,
            "source_hashes": dict(self.membership.source_hashes),
            "preprocessing_bound_state_hash": feature_binding.preprocessing_bound_state_hash,
            "feature_matrix_hash": feature_binding.feature_matrix_hash,
            "target_identity_value_hash": target_binding.target_identity_value_hash,
            "target_binding_seal_hash": target_binding.binding_seal_hash,
            "adapter_sha256": _sha256(Path(__file__).resolve()),
        }
        self.phase_b_bound_model_state_hash = hashlib.sha256(
            json.dumps(bound_state, sort_keys=True, separators=(",", ":")).encode(
                "utf-8"
            )
        ).hexdigest()
        return self


__all__ = ["PhaseBCompatibleRamanRegressor"]
