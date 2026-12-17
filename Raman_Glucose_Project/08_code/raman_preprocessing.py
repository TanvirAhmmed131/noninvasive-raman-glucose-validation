"""Leakage-safe, label-free implementations of the four frozen Raman pipelines."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

import numpy as np
from scipy.signal import savgol_filter


PIPELINE_IDS = {"PP00_RAW_MC", "PP01_SG15P1_MC", "PP02_SG15P1_SNV_MC", "PP03_SG15P1_EMSC6_MC"}
FIT_STAGES = {"INNER_TRAIN": 21, "OUTER_DEVELOPMENT_REFIT": 28}
N_VARIABLES = 940
SNV_STD_MINIMUM = 1e-12
EMSC_B_MINIMUM_ABSOLUTE = 1e-8


class PreprocessingContractError(ValueError):
    """Raised when the frozen preprocessing contract is violated."""

    def __init__(self, message: str, code: str = "CONTRACT_ERROR") -> None:
        super().__init__(message)
        self.code = code


class PreprocessingNumericalError(RuntimeError):
    """Raised when a frozen numerical failure condition occurs."""

    def __init__(self, message: str, code: str = "NUMERICAL_ERROR") -> None:
        super().__init__(message)
        self.code = code


class PreprocessingNotFittedError(RuntimeError):
    """Raised if transform is called before fit."""

    def __init__(self) -> None:
        super().__init__("RamanPreprocessor must be fitted before transform.")
        self.code = "NOT_FITTED"


def _hash_array(values: np.ndarray) -> str:
    array = np.ascontiguousarray(np.asarray(values))
    digest = hashlib.sha256()
    digest.update(array.dtype.str.encode("utf-8"))
    digest.update(json.dumps(list(array.shape), separators=(",", ":")).encode("utf-8"))
    digest.update(array.tobytes(order="C"))
    return digest.hexdigest()


def _hash_strings(values: np.ndarray) -> str:
    normalized = [str(value) for value in np.asarray(values).reshape(-1)]
    return hashlib.sha256("\n".join(normalized).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class _PipelineParameters:
    window_length: int = 15
    polyorder: int = 1
    deriv: int = 0
    delta: float = 1.0
    mode: str = "interp"
    snv_ddof: int = 1
    snv_std_minimum: float = SNV_STD_MINIMUM
    emsc_degree: int = 6
    emsc_b_minimum_absolute: float = EMSC_B_MINIMUM_ABSOLUTE


class RamanPreprocessor:
    """Fit shared state on one declared patient partition and transform spectra.

    The public API deliberately does not accept labels, metadata, validation
    data, test data, or per-spectrum identifiers at transform time.
    """

    def __init__(self, pipeline_id: str, raman_axis: np.ndarray, fit_stage: str,
                 outer_fold: int, inner_fold: int | None = None) -> None:
        if pipeline_id not in PIPELINE_IDS:
            raise PreprocessingContractError(f"Unsupported pipeline_id: {pipeline_id}", "INVALID_PIPELINE_ID")
        if fit_stage not in FIT_STAGES:
            raise PreprocessingContractError(f"Unsupported fit_stage: {fit_stage}", "INVALID_FIT_STAGE")
        if fit_stage == "INNER_TRAIN" and inner_fold not in {1, 2, 3, 4}:
            raise PreprocessingContractError("INNER_TRAIN requires inner_fold in 1..4.", "INVALID_INNER_FOLD")
        if fit_stage == "OUTER_DEVELOPMENT_REFIT" and inner_fold is not None:
            raise PreprocessingContractError("OUTER_DEVELOPMENT_REFIT requires inner_fold=None.", "INVALID_INNER_FOLD")
        axis = np.asarray(raman_axis, dtype=np.float64)
        if axis.ndim != 1 or axis.shape[0] != N_VARIABLES or not np.isfinite(axis).all() or not np.all(np.diff(axis) > 0):
            raise PreprocessingContractError("raman_axis must be finite, strictly increasing, and length 940.", "INVALID_AXIS")
        self.pipeline_id = pipeline_id
        self.fit_stage = fit_stage
        self.outer_fold = int(outer_fold)
        self.inner_fold = inner_fold
        self.raman_axis = np.array(axis, dtype=np.float64, copy=True)
        self.raman_axis.setflags(write=False)
        self.axis_hash = _hash_array(self.raman_axis)
        self.parameters = _PipelineParameters()
        self.is_fitted = False

    @staticmethod
    def _validate_matrix(X: np.ndarray) -> np.ndarray:
        matrix = np.asarray(X, dtype=np.float64)
        if matrix.ndim != 2 or matrix.shape[1] != N_VARIABLES:
            raise PreprocessingContractError("X must be two-dimensional with exactly 940 Raman variables.", "INVALID_X_DIMENSIONS")
        if matrix.shape[0] == 0:
            raise PreprocessingContractError("X must contain at least one spectrum.", "EMPTY_X")
        if not np.isfinite(matrix).all():
            raise PreprocessingNumericalError("X contains NaN or Inf.", "NONFINITE_INPUT")
        return np.array(matrix, dtype=np.float64, copy=True, order="C")

    @staticmethod
    def _validate_patient_ids(patient_ids: np.ndarray, n_rows: int) -> np.ndarray:
        values = np.asarray(patient_ids).reshape(-1)
        if len(values) != n_rows:
            raise PreprocessingContractError("patient_ids length must equal X rows.", "PATIENT_ID_LENGTH")
        try:
            numeric = np.asarray(values, dtype=np.float64)
        except (TypeError, ValueError) as exc:
            raise PreprocessingContractError("patient_ids must be finite integer-compatible values.", "INVALID_PATIENT_IDS") from exc
        if not np.isfinite(numeric).all() or not np.all(numeric == np.floor(numeric)):
            raise PreprocessingContractError("patient_ids must be finite integer-compatible values.", "INVALID_PATIENT_IDS")
        return numeric.astype(np.int64)

    @staticmethod
    def _validate_spectrum_ids(spectrum_ids: np.ndarray, n_rows: int) -> np.ndarray:
        values = np.asarray(spectrum_ids).reshape(-1).astype(str)
        if len(values) != n_rows:
            raise PreprocessingContractError("spectrum_ids length must equal X rows.", "SPECTRUM_ID_LENGTH")
        if len(np.unique(values)) != len(values):
            raise PreprocessingContractError("Duplicate spectrum_ids are not allowed in fit.", "DUPLICATE_SPECTRUM_IDS")
        return values

    def _savgol(self, X: np.ndarray) -> np.ndarray:
        return np.asarray(savgol_filter(X, window_length=15, polyorder=1, deriv=0, delta=1.0, mode="interp", axis=1), dtype=np.float64)

    def _snv(self, X: np.ndarray) -> tuple[np.ndarray, dict[str, int]]:
        means = np.mean(X, axis=1, keepdims=True)
        std = np.std(X, axis=1, ddof=1, keepdims=True)
        if not np.isfinite(std).all() or np.any(std < SNV_STD_MINIMUM):
            raise PreprocessingNumericalError("SNV standard deviation is non-finite or < 1e-12.", "INVALID_SNV_STANDARD_DEVIATION")
        return (X - means) / std, {}

    def _emsc_design_matrix(self) -> np.ndarray:
        t = 2.0 * (self.raman_axis - self.raman_axis.min()) / (self.raman_axis.max() - self.raman_axis.min()) - 1.0
        return np.column_stack((self.emsc_reference, *(t ** degree for degree in range(7))))

    def _emsc(self, X: np.ndarray) -> tuple[np.ndarray, dict[str, float | int]]:
        B = self._emsc_design_matrix()
        coefficients, _, rank, _ = np.linalg.lstsq(B, X.T, rcond=None)
        b = coefficients[0]
        nonfinite = int(np.count_nonzero(~np.isfinite(b)))
        near_zero = int(np.count_nonzero(np.abs(b) < EMSC_B_MINIMUM_ABSOLUTE))
        if nonfinite or near_zero:
            raise PreprocessingNumericalError("EMSC b is non-finite or abs(b) < 1e-8.", "INVALID_EMSC_B")
        additive = coefficients[1:].T @ B[:, 1:].T
        corrected = (X - additive) / b[:, np.newaxis]
        if not np.isfinite(corrected).all():
            raise PreprocessingNumericalError("EMSC corrected output contains NaN or Inf.", "NONFINITE_EMSC_OUTPUT")
        condition = float(np.linalg.cond(B))
        return corrected, {
            "design_matrix_rank": int(rank),
            "design_matrix_condition_number": condition,
            "minimum_b": float(np.min(b)), "maximum_b": float(np.max(b)),
            "minimum_absolute_b": float(np.min(np.abs(b))),
            "negative_b_count": int(np.count_nonzero(b < 0)),
            "nonfinite_b_count": nonfinite, "near_zero_b_count": near_zero,
        }

    def _prior_operations(self, X: np.ndarray) -> tuple[np.ndarray, dict[str, float | int]]:
        diagnostics: dict[str, float | int] = {}
        if self.pipeline_id in {"PP01_SG15P1_MC", "PP02_SG15P1_SNV_MC", "PP03_SG15P1_EMSC6_MC"}:
            X = self._savgol(X)
        if self.pipeline_id == "PP02_SG15P1_SNV_MC":
            X, diagnostics = self._snv(X)
        elif self.pipeline_id == "PP03_SG15P1_EMSC6_MC":
            X, diagnostics = self._emsc(X)
        return X, diagnostics

    def fit(self, X_train: np.ndarray, spectrum_ids: np.ndarray, patient_ids: np.ndarray) -> "RamanPreprocessor":
        X = self._validate_matrix(X_train)
        ids = self._validate_spectrum_ids(spectrum_ids, X.shape[0])
        patients = self._validate_patient_ids(patient_ids, X.shape[0])
        unique_patients = np.unique(patients)
        expected_count = FIT_STAGES[self.fit_stage]
        if len(unique_patients) != expected_count:
            raise PreprocessingContractError(f"{self.fit_stage} requires exactly {expected_count} unique training patients; received {len(unique_patients)}.", "INVALID_TRAINING_PATIENT_COUNT")
        if len(unique_patients) == 35 or X.shape[0] == 4341:
            raise PreprocessingContractError("Fitting on all 35 patients or all 4341 spectra is prohibited.", "GLOBAL_FIT_PROHIBITED")
        order = np.argsort(ids, kind="mergesort")
        X, ids, patients = X[order], ids[order], patients[order]
        self.training_patient_ids = np.sort(unique_patients)
        self.training_patient_id_hash = _hash_array(self.training_patient_ids)
        self.training_spectrum_id_hash = _hash_strings(ids)
        self.training_spectrum_count = int(X.shape[0])
        self.training_patient_count = int(len(unique_patients))
        self.emsc_reference = None
        self.emsc_reference_hash = ""
        self.emsc_design_diagnostics: dict[str, float | int] = {}
        if self.pipeline_id == "PP03_SG15P1_EMSC6_MC":
            smoothed = self._savgol(X)
            self.emsc_reference = np.mean(smoothed, axis=0, dtype=np.float64)
            self.emsc_reference.setflags(write=False)
            self.emsc_reference_hash = _hash_array(self.emsc_reference)
            B = self._emsc_design_matrix()
            self.emsc_design_diagnostics = {"design_matrix_rank": int(np.linalg.matrix_rank(B)), "design_matrix_condition_number": float(np.linalg.cond(B))}
        prior, _ = self._prior_operations(X)
        self.center_vector = np.mean(prior, axis=0, dtype=np.float64)
        self.center_vector.setflags(write=False)
        self.center_vector_hash = _hash_array(self.center_vector)
        state = {
            "pipeline_id": self.pipeline_id, "axis_hash": self.axis_hash, "fit_stage": self.fit_stage,
            "outer_fold": self.outer_fold, "inner_fold": self.inner_fold,
            "training_patient_id_hash": self.training_patient_id_hash,
            "training_spectrum_id_hash": self.training_spectrum_id_hash,
            "training_spectrum_count": self.training_spectrum_count,
            "training_patient_count": self.training_patient_count,
            "parameters": self.parameters.__dict__, "emsc_reference_hash": self.emsc_reference_hash,
            "center_vector_hash": self.center_vector_hash, "emsc_design_diagnostics": self.emsc_design_diagnostics,
        }
        self.shared_state_hash = hashlib.sha256(json.dumps(state, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
        self.is_fitted = True
        return self

    def transform(self, X: np.ndarray, return_diagnostics: bool = False):
        if not self.is_fitted:
            raise PreprocessingNotFittedError()
        matrix = self._validate_matrix(X)
        state_hash_before = self.shared_state_hash
        transformed, diagnostics = self._prior_operations(matrix)
        transformed = transformed - self.center_vector
        if transformed.shape != matrix.shape or not np.isfinite(transformed).all():
            raise PreprocessingNumericalError("Transformed output has invalid shape or non-finite values.", "INVALID_TRANSFORM_OUTPUT")
        if self.shared_state_hash != state_hash_before:
            raise PreprocessingContractError("Transform modified shared fitted state.", "SHARED_STATE_MUTATED")
        if return_diagnostics:
            return np.asarray(transformed, dtype=np.float64), diagnostics
        return np.asarray(transformed, dtype=np.float64)
