"""Phase C PLSR adapter with exact feature and calibration-target bindings."""

from __future__ import annotations

import csv
import hashlib
import importlib
import importlib.util
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd


EXPECTED_PHASE_A_MODEL_SHA256 = (
    "211880e080b41b29989763729e7bcbd57f0ef0e51bc542541f848afd6ad6ddbb"
)
EXPECTED_METADATA_SHA256 = (
    "42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd"
)
PLS_CONFIG_IDS = tuple(f"PLS_N{value:02d}" for value in (2, 4, 6, 8, 10, 12, 15, 20))
METADATA_HEADER = (
    "spectrum_id",
    "source_row",
    "patient_id",
    "analysis_day",
    "timestamp_raw",
    "glucose_mmol_L",
    "collection_depth_um",
    "skin_thickness_um",
)
TARGET_COLUMNS = (
    "spectrum_id",
    "source_row",
    "patient_id",
    "analysis_day",
    "glucose_mmol_L",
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
if _FROZEN_PATH.parent != Path(__file__).resolve().parent:
    raise RuntimeError("Frozen model module resolved outside project 08_code.")
if _sha256(_FROZEN_PATH) != EXPECTED_PHASE_A_MODEL_SHA256:
    raise RuntimeError("Frozen Phase A model module hash mismatch before import.")
frozen_models = importlib.import_module("raman_models")
if Path(frozen_models.__file__).resolve() != _FROZEN_PATH:
    raise RuntimeError("Imported model module origin differs from gated path.")
if _sha256(_FROZEN_PATH) != EXPECTED_PHASE_A_MODEL_SHA256:
    raise RuntimeError("Frozen Phase A model module changed during import.")

from phase_c_preprocessing_adapter import (  # noqa: E402
    PHASE_C_FINAL_CALIBRATION_REFIT,
    PHASE_C_FIT_SCOPES,
    PHASE_C_INNER_TRAIN,
    ExactPhaseCMembership,
    IdentityKey,
    PhaseCMembershipError,
    _PhaseCFeatureBinding,
    _feature_matrix_hash,
    _require_issued_feature_binding,
)


TargetRecord = tuple[str, int, int, int, float]
_TARGET_BINDING_TOKEN = object()


def _canonical_target_value_hash(records: tuple[TargetRecord, ...]) -> str:
    digest = hashlib.sha256()
    for spectrum_id, source_row, patient_id, analysis_day, value in records:
        identity = (
            f"{spectrum_id}|{source_row}|{patient_id}|{analysis_day}|"
        ).encode("utf-8")
        digest.update(len(identity).to_bytes(8, "big"))
        digest.update(identity)
        digest.update(np.asarray([value], dtype="<f8").tobytes())
    return digest.hexdigest()


def _target_binding_seal_values(
    *,
    fit_scope: str,
    patient_id: int,
    held_out_block: int | None,
    membership_identity_hash: str,
    target_identity_value_hash: str,
    target_count: int,
    contract_origin: str,
    source_hashes: tuple[tuple[str, str], ...],
) -> str:
    state = {
        "fit_scope": fit_scope,
        "patient_id": int(patient_id),
        "held_out_block": held_out_block,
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
class _PhaseCCalibrationTargetBinding:
    fit_scope: str
    patient_id: int
    held_out_block: int | None
    membership_identity_hash: str
    target_records: tuple[TargetRecord, ...]
    target_identity_value_hash: str
    contract_origin: str
    source_hashes: tuple[tuple[str, str], ...]
    binding_seal_hash: str
    _construction_token: object

    def __post_init__(self) -> None:
        if self._construction_token is not _TARGET_BINDING_TOKEN:
            raise PhaseCMembershipError(
                "Target bindings require the governed calibration loader.",
                "UNGOVERNED_TARGET_BINDING",
            )
        self.validate_integrity()

    def validate_integrity(self) -> None:
        if not isinstance(self.target_records, tuple) or not self.target_records:
            raise PhaseCMembershipError("Target binding is empty or mutable.", "INVALID_TARGET_BINDING")
        keys = [(row[0], int(row[1]), int(row[2]), int(row[3])) for row in self.target_records]
        values = np.asarray([row[4] for row in self.target_records], dtype=np.float64)
        if (
            len(set(keys)) != len(keys)
            or not np.isfinite(values).all()
            or tuple(sorted(self.target_records, key=lambda row: row[:4])) != self.target_records
        ):
            raise PhaseCMembershipError("Target binding records are invalid.", "INVALID_TARGET_BINDING")
        value_hash = _canonical_target_value_hash(self.target_records)
        seal = _target_binding_seal_values(
            fit_scope=self.fit_scope,
            patient_id=self.patient_id,
            held_out_block=self.held_out_block,
            membership_identity_hash=self.membership_identity_hash,
            target_identity_value_hash=value_hash,
            target_count=len(self.target_records),
            contract_origin=self.contract_origin,
            source_hashes=self.source_hashes,
        )
        if value_hash != self.target_identity_value_hash or seal != self.binding_seal_hash:
            raise PhaseCMembershipError("Target binding integrity mismatch.", "TARGET_BINDING_INTEGRITY_MISMATCH")


def _mint_calibration_target_binding(
    *,
    fit_scope: str,
    patient_id: int,
    held_out_block: int | None,
    membership_identity_hash: str,
    target_values: dict[IdentityKey, float],
    contract_origin: str,
    source_hashes: tuple[tuple[str, str], ...],
) -> _PhaseCCalibrationTargetBinding:
    records: tuple[TargetRecord, ...] = tuple(
        (
            str(key[0]),
            int(key[1]),
            int(key[2]),
            int(key[3]),
            float(value),
        )
        for key, value in sorted(target_values.items())
    )
    value_hash = _canonical_target_value_hash(records)
    seal = _target_binding_seal_values(
        fit_scope=fit_scope,
        patient_id=patient_id,
        held_out_block=held_out_block,
        membership_identity_hash=membership_identity_hash,
        target_identity_value_hash=value_hash,
        target_count=len(records),
        contract_origin=contract_origin,
        source_hashes=source_hashes,
    )
    return _PhaseCCalibrationTargetBinding(
        fit_scope=fit_scope,
        patient_id=int(patient_id),
        held_out_block=held_out_block,
        membership_identity_hash=membership_identity_hash,
        target_records=records,
        target_identity_value_hash=value_hash,
        contract_origin=contract_origin,
        source_hashes=source_hashes,
        binding_seal_hash=seal,
        _construction_token=_TARGET_BINDING_TOKEN,
    )


def _parse_authorized_calibration_targets(
    metadata_path: Path,
    authorized_keys: frozenset[IdentityKey],
) -> dict[IdentityKey, float]:
    """Parse only authorized physical rows; skipped target cells are not converted."""

    with metadata_path.open("r", encoding="utf-8-sig", newline="") as handle:
        try:
            header = tuple(next(csv.reader(handle)))
        except StopIteration as exc:
            raise PhaseCMembershipError("Metadata is empty.", "EMPTY_METADATA") from exc
    if header != METADATA_HEADER:
        raise PhaseCMembershipError("Metadata schema mismatch.", "METADATA_SCHEMA_MISMATCH")
    authorized_sources = {int(key[1]) for key in authorized_keys}
    if len(authorized_sources) != len(authorized_keys):
        raise PhaseCMembershipError("Authorized source rows are duplicated.", "DUPLICATE_TARGET_SOURCES")
    frame = pd.read_csv(
        metadata_path,
        usecols=list(TARGET_COLUMNS),
        dtype={"spectrum_id": str},
        skiprows=lambda physical_row: (
            physical_row != 0 and physical_row - 1 not in authorized_sources
        ),
        float_precision="round_trip",
    ).loc[:, list(TARGET_COLUMNS)]
    for column in ("source_row", "patient_id", "analysis_day"):
        numeric = pd.to_numeric(frame[column], errors="raise").to_numpy(dtype=np.float64)
        if not np.isfinite(numeric).all() or not np.all(numeric == np.floor(numeric)):
            raise PhaseCMembershipError("Metadata identity is not integral.", "INVALID_TARGET_IDENTITIES")
        frame[column] = numeric.astype(np.int64)
    values = pd.to_numeric(frame["glucose_mmol_L"], errors="raise").to_numpy(dtype=np.float64)
    if not np.isfinite(values).all():
        raise PhaseCMembershipError("Authorized calibration targets are non-finite.", "NONFINITE_TARGETS")
    keys = [
        (str(row.spectrum_id), int(row.source_row), int(row.patient_id), int(row.analysis_day))
        for row in frame.itertuples(index=False)
    ]
    if len(keys) != len(set(keys)) or frozenset(keys) != authorized_keys:
        raise PhaseCMembershipError("Parsed targets do not equal authorization.", "TARGET_MEMBERSHIP_MISMATCH")
    return {key: float(value) for key, value in zip(keys, values, strict=True)}


def _fit_model_numerical_state(
    instance: frozen_models.FrozenRamanRegressor,
    X: np.ndarray,
    y: np.ndarray,
    ids: np.ndarray,
    patients: np.ndarray,
) -> frozen_models.FrozenRamanRegressor:
    """Exact frozen fit suffix after external membership/target authorization."""

    unique_patients = np.unique(patients)
    order = np.argsort(ids, kind="mergesort")
    X, y, ids, patients = X[order], y[order], ids[order], patients[order]
    instance.training_spectrum_id_hash = frozen_models._strings_hash(ids)
    instance.training_patient_id_hash = frozen_models._array_hash(np.sort(unique_patients))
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
            for name in ("mean_", "var_", "scale_", "n_features_in_", "n_samples_seen_")
            if hasattr(instance.scaler, name)
        }
        if not all(
            frozen_models._finite(getattr(instance.scaler, name))
            for name in ("mean_", "var_", "scale_")
            if hasattr(instance.scaler, name)
        ):
            raise frozen_models.ModelNumericalError("Non-finite scaler state.", "NONFINITE_SCALER_STATE")
        instance.scaler_state_hash = frozen_models._value_hash(state)
        instance.scaler_parameter_hash = frozen_models._value_hash(frozen_models.SCALER_PARAMETERS)
        instance.zero_variance_feature_count = int(np.count_nonzero(instance.scaler.var_ == 0))
        instance.scaler_state_is_finite = True
    else:
        X_fit = X
        instance.scaler_state_hash = ""
        instance.scaler_parameter_hash = ""
        instance.zero_variance_feature_count = 0
        instance.scaler_state_is_finite = True
    instance.estimator = instance._estimator()
    instance.warning_messages = instance._fit_with_warning_capture(instance.estimator, X_fit, y)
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


class PhaseCCompatibleRamanRegressor(frozen_models.FrozenRamanRegressor):
    """PLSR-only Phase C model with exact bound inputs and frozen numerics."""

    def __init__(
        self,
        model_configuration: dict,
        fit_scope: str,
        patient_id: int,
        held_out_block: int | None,
        project_root: str | Path,
    ) -> None:
        if not isinstance(model_configuration, dict):
            raise frozen_models.ModelContractError("Configuration must be a dictionary.", "INVALID_CONFIGURATION")
        required = {
            "model_config_id",
            "model_family",
            "estimator_module",
            "estimator_class",
            "parameter_json",
            "uses_model_specific_scaler",
        }
        if not required.issubset(model_configuration):
            raise frozen_models.ModelContractError("Incomplete model configuration.", "INVALID_CONFIGURATION")
        config_id = str(model_configuration["model_config_id"])
        if config_id not in PLS_CONFIG_IDS:
            raise frozen_models.ModelContractError("Phase C authorizes only eight PLSR configs.", "MODEL_CONFIGURATION_MISMATCH")
        scaler_raw = model_configuration.get("scaler_parameter_json")
        scaler_blank = scaler_raw is None or scaler_raw == "" or (
            isinstance(scaler_raw, float) and np.isnan(scaler_raw)
        )
        received = {
            "model_family": str(model_configuration["model_family"]),
            "estimator_module": str(model_configuration["estimator_module"]),
            "estimator_class": str(model_configuration["estimator_class"]),
            "parameter_json": (
                json.loads(model_configuration["parameter_json"])
                if isinstance(model_configuration["parameter_json"], str)
                else dict(model_configuration["parameter_json"])
            ),
            "uses_model_specific_scaler": bool(model_configuration["uses_model_specific_scaler"]),
            "scaler_parameter_json": (
                None
                if scaler_blank
                else (
                    json.loads(scaler_raw) if isinstance(scaler_raw, str) else dict(scaler_raw)
                )
            ),
        }
        if received != frozen_models.CANONICAL_CONFIGURATIONS[config_id]:
            raise frozen_models.ModelContractError("Configuration differs from frozen registry.", "MODEL_CONFIGURATION_MISMATCH")
        if fit_scope not in PHASE_C_FIT_SCOPES:
            raise PhaseCMembershipError("Invalid Phase C fit scope.", "INVALID_FIT_SCOPE")
        membership = ExactPhaseCMembership.from_frozen_phase_c_authorities(
            Path(project_root).resolve(),
            fit_scope=fit_scope,
            patient_id=patient_id,
            held_out_block=held_out_block,
        )
        self.configuration = dict(model_configuration)
        self.fit_stage = fit_scope
        self.outer_fold = membership.patient_id
        self.inner_fold = membership.held_out_block
        self.model_config_id = config_id
        self.model_family = "PLSR"
        self.parameters = dict(received["parameter_json"])
        self.uses_scaler = False
        self.parameter_hash = frozen_models._value_hash(
            {
                "id": self.model_config_id,
                "family": self.model_family,
                "parameters": self.parameters,
                "uses_scaler": self.uses_scaler,
            }
        )
        self.is_fitted = False
        self.project_root = Path(project_root).resolve()
        self.phase_c_fit_scope = fit_scope
        self.phase_c_patient_id = membership.patient_id
        self.phase_c_held_out_block = membership.held_out_block
        self._phase_c_membership = membership
        self._phase_c_membership_contract_fingerprint = membership.contract_fingerprint
        self._issued_calibration_target_binding: (
            _PhaseCCalibrationTargetBinding | None
        ) = None
        if self._phase_c_membership.contract_origin != "FROZEN_PHASE_C_AUTHORITIES":
            raise PhaseCMembershipError("Production model requires frozen Phase C authority.", "NONPRODUCTION_MEMBERSHIP")

    @property
    def membership(self) -> ExactPhaseCMembership:
        return self._phase_c_membership

    def _assert_membership_context(self) -> ExactPhaseCMembership:
        membership = self._phase_c_membership
        if (
            not isinstance(membership, ExactPhaseCMembership)
            or membership.contract_origin != "FROZEN_PHASE_C_AUTHORITIES"
            or membership.fit_scope != self.phase_c_fit_scope
            or membership.patient_id != self.phase_c_patient_id
            or membership.held_out_block != self.phase_c_held_out_block
            or membership.contract_fingerprint
            != self._phase_c_membership_contract_fingerprint
        ):
            raise PhaseCMembershipError(
                "Phase C membership differs from the constructor-sealed contract.",
                "MEMBERSHIP_CONTEXT_MISMATCH",
            )
        return membership

    def load_calibration_target_binding(self) -> _PhaseCCalibrationTargetBinding:
        self._assert_membership_context()
        metadata_path = self.project_root / "01_raw_extracted" / "metadata.csv"
        if metadata_path.is_symlink() or not metadata_path.is_file():
            raise PhaseCMembershipError("Metadata is missing or unsafe.", "METADATA_MISSING")
        hash_before = _sha256(metadata_path)
        if hash_before != EXPECTED_METADATA_SHA256:
            raise PhaseCMembershipError("Frozen metadata hash mismatch.", "METADATA_HASH_MISMATCH")
        targets = _parse_authorized_calibration_targets(
            metadata_path, self.membership.authorized_training_keys
        )
        if frozenset(targets) & self.membership.final_validation_keys:
            raise PhaseCMembershipError("Final-validation target entered binding.", "FINAL_VALIDATION_TARGET_PROHIBITED")
        hash_after = _sha256(metadata_path)
        if hash_after != hash_before or hash_after != EXPECTED_METADATA_SHA256:
            raise PhaseCMembershipError("Metadata changed during target loading.", "METADATA_CHANGED")
        source_hashes = tuple(
            sorted(
                self.membership.source_hashes
                + (("01_raw_extracted/metadata.csv", hash_after),)
            )
        )
        binding = _mint_calibration_target_binding(
            fit_scope=self.phase_c_fit_scope,
            patient_id=self.phase_c_patient_id,
            held_out_block=self.phase_c_held_out_block,
            membership_identity_hash=self.membership.training_identity_hash,
            target_values=targets,
            contract_origin="FROZEN_PHASE_C_CALIBRATION_TARGET_LOADER",
            source_hashes=source_hashes,
        )
        self._issued_calibration_target_binding = binding
        return binding

    def _validate_feature_binding(
        self,
        X: np.ndarray,
        ids: np.ndarray,
        sources: np.ndarray,
        patients: np.ndarray,
        days: np.ndarray,
        binding: _PhaseCFeatureBinding,
        purpose: str,
        identity_hash: str,
    ) -> None:
        if not isinstance(binding, _PhaseCFeatureBinding):
            raise PhaseCMembershipError("A governed Phase C feature binding is required.", "MISSING_FEATURE_BINDING")
        _require_issued_feature_binding(binding)
        binding.validate_integrity()
        if (
            binding.fit_scope != self.phase_c_fit_scope
            or binding.patient_id != self.phase_c_patient_id
            or binding.held_out_block != self.phase_c_held_out_block
            or binding.purpose != purpose
            or binding.identity_hash != identity_hash
            or binding.row_count != len(X)
            or binding.feature_matrix_hash
            != _feature_matrix_hash(X, ids, sources, patients, days)
        ):
            raise PhaseCMembershipError("Feature binding does not match model input.", "FEATURE_BINDING_MISMATCH")

    def _validate_target_binding(
        self,
        ids: np.ndarray,
        sources: np.ndarray,
        patients: np.ndarray,
        days: np.ndarray,
        binding: _PhaseCCalibrationTargetBinding,
    ) -> np.ndarray:
        if not isinstance(binding, _PhaseCCalibrationTargetBinding):
            raise PhaseCMembershipError("A governed calibration target binding is required.", "MISSING_TARGET_BINDING")
        if binding is not self._issued_calibration_target_binding:
            raise PhaseCMembershipError(
                "Target binding was not issued by this model's governed loader.",
                "UNISSUED_TARGET_BINDING",
            )
        binding.validate_integrity()
        keys = frozenset((row[0], int(row[1]), int(row[2]), int(row[3])) for row in binding.target_records)
        expected_source_hashes = tuple(
            sorted(
                self.membership.source_hashes
                + (("01_raw_extracted/metadata.csv", EXPECTED_METADATA_SHA256),)
            )
        )
        if (
            binding.contract_origin != "FROZEN_PHASE_C_CALIBRATION_TARGET_LOADER"
            or binding.fit_scope != self.phase_c_fit_scope
            or binding.patient_id != self.phase_c_patient_id
            or binding.held_out_block != self.phase_c_held_out_block
            or binding.membership_identity_hash != self.membership.training_identity_hash
            or keys != self.membership.authorized_training_keys
            or keys & self.membership.final_validation_keys
            or binding.source_hashes != expected_source_hashes
        ):
            raise PhaseCMembershipError("Target binding does not match authorization.", "TARGET_BINDING_MISMATCH")
        target_map = {
            (row[0], int(row[1]), int(row[2]), int(row[3])): float(row[4])
            for row in binding.target_records
        }
        received = [
            (str(spectrum), int(source), int(patient), int(day))
            for spectrum, source, patient, day in zip(ids, sources, patients, days, strict=True)
        ]
        try:
            y = np.asarray([target_map[key] for key in received], dtype=np.float64)
        except KeyError as exc:
            raise PhaseCMembershipError("Received identity has no bound target.", "TARGET_BINDING_MISMATCH") from exc
        if len(y) != len(X := ids) or not np.isfinite(y).all():
            raise frozen_models.ModelContractError("Bound targets are invalid.", "INVALID_Y")
        return y

    def fit(
        self,
        X_train: np.ndarray,
        spectrum_ids: np.ndarray,
        source_rows: np.ndarray,
        patient_ids: np.ndarray,
        analysis_days: np.ndarray,
        feature_binding: _PhaseCFeatureBinding,
        target_binding: _PhaseCCalibrationTargetBinding,
    ) -> "PhaseCCompatibleRamanRegressor":
        self._assert_membership_context()
        X = self._X(X_train)
        ids = self._spectrum_ids(spectrum_ids, len(X))
        base_patients = self._patient_ids(patient_ids, len(X))
        ids, sources, patients, days = self.membership.validate_training_received(
            ids, source_rows, base_patients, analysis_days, n_rows=len(X)
        )
        if not np.array_equal(base_patients, patients):
            raise PhaseCMembershipError("Patient identity changed during validation.", "IDENTITY_VALIDATION_MISMATCH")
        self._validate_feature_binding(
            X,
            ids,
            sources,
            patients,
            days,
            feature_binding,
            "TRAINING",
            self.membership.training_identity_hash,
        )
        y = self._validate_target_binding(ids, sources, patients, days, target_binding)
        _fit_model_numerical_state(self, X, y, ids, patients)
        self.phase_c_preprocessing_bound_state_hash = feature_binding.preprocessing_bound_state_hash
        bound = {
            "legacy_complete_model_state_hash": self.complete_model_state_hash,
            "fit_scope": self.phase_c_fit_scope,
            "patient_id": self.phase_c_patient_id,
            "held_out_block": self.phase_c_held_out_block,
            "training_identity_hash": self.membership.training_identity_hash,
            "preprocessing_bound_state_hash": feature_binding.preprocessing_bound_state_hash,
            "feature_matrix_hash": feature_binding.feature_matrix_hash,
            "target_identity_value_hash": target_binding.target_identity_value_hash,
            "target_binding_seal_hash": target_binding.binding_seal_hash,
            "adapter_sha256": _sha256(Path(__file__).resolve()),
        }
        self.phase_c_bound_model_state_hash = hashlib.sha256(
            json.dumps(bound, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        return self

    def _authorized_predict(
        self,
        purpose: str,
        X: np.ndarray,
        spectrum_ids: np.ndarray,
        source_rows: np.ndarray,
        patient_ids: np.ndarray,
        analysis_days: np.ndarray,
        feature_binding: _PhaseCFeatureBinding,
    ) -> np.ndarray:
        self._assert_membership_context()
        if not self.is_fitted:
            raise frozen_models.ModelNotFittedError()
        matrix = self._X(X)
        ids = self._spectrum_ids(spectrum_ids, len(matrix))
        base_patients = self._patient_ids(patient_ids, len(matrix))
        if purpose == "INNER_HELDOUT":
            ids, sources, patients, days = self.membership.validate_held_out_received(
                ids, source_rows, base_patients, analysis_days, n_rows=len(matrix)
            )
            identity_hash = self.membership.held_out_identity_hash
        elif purpose == "FINAL_VALIDATION":
            ids, sources, patients, days = self.membership.validate_final_validation_received(
                ids, source_rows, base_patients, analysis_days, n_rows=len(matrix)
            )
            identity_hash = self.membership.final_validation_identity_hash
        else:
            raise PhaseCMembershipError("Invalid prediction purpose.", "INVALID_APPLICATION_SCOPE")
        self._validate_feature_binding(
            matrix, ids, sources, patients, days, feature_binding, purpose, identity_hash
        )
        if (
            feature_binding.preprocessing_bound_state_hash
            != self.phase_c_preprocessing_bound_state_hash
        ):
            raise PhaseCMembershipError("Prediction preprocessing state differs from training.", "FEATURE_BINDING_MISMATCH")
        return frozen_models.FrozenRamanRegressor.predict(self, matrix)

    def predict_held_out(self, *args: object) -> np.ndarray:
        if self.phase_c_fit_scope != PHASE_C_INNER_TRAIN:
            raise PhaseCMembershipError("Held-out prediction requires inner scope.", "INVALID_APPLICATION_SCOPE")
        return self._authorized_predict("INNER_HELDOUT", *args)

    def predict_final_validation(self, *args: object) -> np.ndarray:
        if self.phase_c_fit_scope != PHASE_C_FINAL_CALIBRATION_REFIT:
            raise PhaseCMembershipError("Final prediction requires final-refit scope.", "INVALID_APPLICATION_SCOPE")
        return self._authorized_predict("FINAL_VALIDATION", *args)

    def predict(self, *args: object, **kwargs: object) -> None:
        raise PhaseCMembershipError(
            "Use an identity-authorized Phase C prediction method.",
            "AUTHORIZED_PREDICT_REQUIRED",
        )


__all__ = ["PhaseCCompatibleRamanRegressor"]
