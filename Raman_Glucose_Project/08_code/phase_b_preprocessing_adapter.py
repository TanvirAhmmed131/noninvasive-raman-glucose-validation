"""Phase B preprocessing compatibility adapter with exact-spectrum authorization.

Only the Phase A patient-count partition guard is replaced. All numerical
preprocessing and transform operations are inherited from the frozen Phase A
implementation, whose source hash is verified at import time.
"""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

import numpy as np
import pandas as pd

EXPECTED_PHASE_A_PREPROCESSING_SHA256 = (
    "5590e2a409d4060b733688d241bd2380e7465a8a9b726de742fbf32a3cda5bd0"
)
EXPECTED_SPECTRA_SHA256 = (
    "eb3d7a1c831fecd36d46a9c826abb8a65be419553ea3acbac9adbcd369fc5e3d"
)
EXPECTED_RAMAN_AXIS_SHA256 = (
    "883498f3e48a314ca68564378d931ec3dd768bf2c761e6cd455bdbc7135ab86c"
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


_FROZEN_SPEC = importlib.util.find_spec("raman_preprocessing")
if _FROZEN_SPEC is None or _FROZEN_SPEC.origin is None:
    raise RuntimeError("Frozen Phase A preprocessing module could not be resolved.")
_FROZEN_PATH = Path(_FROZEN_SPEC.origin).resolve()
_FROZEN_HASH_BEFORE_IMPORT = _sha256(_FROZEN_PATH)
if _FROZEN_HASH_BEFORE_IMPORT != EXPECTED_PHASE_A_PREPROCESSING_SHA256:
    raise RuntimeError(
        "Frozen Phase A preprocessing module hash mismatch before import: "
        f"expected {EXPECTED_PHASE_A_PREPROCESSING_SHA256}, "
        f"observed {_FROZEN_HASH_BEFORE_IMPORT}."
    )
frozen_preprocessing = importlib.import_module("raman_preprocessing")
if Path(frozen_preprocessing.__file__).resolve() != _FROZEN_PATH:
    raise RuntimeError("Imported preprocessing module origin differs from hash-gated path.")
if _sha256(_FROZEN_PATH) != EXPECTED_PHASE_A_PREPROCESSING_SHA256:
    raise RuntimeError("Frozen preprocessing module changed during import.")


EXPECTED_OUTER_MANIFEST_SHA256 = (
    "63d455b1ffa10805947b82fc5793d1ee63d4475142945e36a12b4d92cabcc4e0"
)
EXPECTED_INNER_MANIFEST_SHA256 = (
    "a7b7ee17d530c01f3910ab6a32008013cb2e2f4c6c802ab2256a37c120a063e4"
)
PHASE_B_RELATIVE = Path("05_modeling") / "phase_b_random_spectrum_leakage"
OUTER_MANIFEST_NAME = "outer_spectrum_fold_manifest.csv"
INNER_MANIFEST_NAME = "inner_spectrum_fold_manifest.csv"
OUTER_SAFE_COLUMNS = (
    "spectrum_id",
    "source_row",
    "patient_id",
    "outer_test_fold",
)
INNER_SAFE_COLUMNS = (
    "spectrum_id",
    "source_row",
    "patient_id",
    "outer_fold",
    "inner_validation_fold",
)
FIT_STAGES = frozenset(("INNER_TRAIN", "OUTER_DEVELOPMENT_REFIT"))
IdentityKey = tuple[str, int, int]
_CONSTRUCTION_TOKEN = object()


class PhaseBMembershipError(ValueError):
    """Raised before fitting when exact spectrum membership is not authorized."""

    def __init__(
        self,
        message: str,
        code: str = "PHASE_B_MEMBERSHIP_ERROR",
        *,
        missing_count: int = 0,
        extra_count: int = 0,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.missing_count = int(missing_count)
        self.extra_count = int(extra_count)


def _integral_vector(values: object, name: str, n_rows: int) -> np.ndarray:
    array = np.asarray(values).reshape(-1)
    if len(array) != n_rows:
        raise PhaseBMembershipError(
            f"{name} length must equal the number of fit rows.",
            f"{name.upper()}_LENGTH",
        )
    try:
        numeric = np.asarray(array, dtype=np.float64)
    except (TypeError, ValueError) as exc:
        raise PhaseBMembershipError(
            f"{name} must contain finite integer-compatible values.",
            f"INVALID_{name.upper()}",
        ) from exc
    if not np.isfinite(numeric).all() or not np.all(numeric == np.floor(numeric)):
        raise PhaseBMembershipError(
            f"{name} must contain finite integer-compatible values.",
            f"INVALID_{name.upper()}",
        )
    return numeric.astype(np.int64)


def _frame_integral(frame: pd.DataFrame, columns: Sequence[str]) -> None:
    for column in columns:
        values = pd.to_numeric(frame[column], errors="raise").to_numpy(
            dtype=np.float64
        )
        if not np.isfinite(values).all() or not np.all(values == np.floor(values)):
            raise PhaseBMembershipError(
                f"Manifest column {column} is not finite and integral.",
                "INVALID_MANIFEST_IDENTIFIERS",
            )
        frame[column] = values.astype(np.int64)


def _keys_from_frame(frame: pd.DataFrame) -> frozenset[IdentityKey]:
    return frozenset(
        (str(row.spectrum_id), int(row.source_row), int(row.patient_id))
        for row in frame.itertuples(index=False)
    )


def canonical_identity_hash(keys: Iterable[IdentityKey]) -> str:
    """Hash lexically sorted ``spectrum_id|source_row|patient_id`` records."""

    records = sorted(f"{sid}|{source_row}|{patient_id}" for sid, source_row, patient_id in keys)
    return hashlib.sha256("\n".join(records).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ExactSpectrumMembership:
    """Immutable exact-spectrum fit authorization.

    Public Phase B construction is permitted only through
    :meth:`from_frozen_phase_b_manifests`. The private equivalence-fixture
    constructor is restricted to the original legally callable Phase A
    patient counts and exists solely for numerical comparison testing.
    """

    fit_stage: str
    outer_fold: int
    inner_fold: int | None
    authorized_keys: frozenset[IdentityKey]
    inner_validation_keys: frozenset[IdentityKey]
    outer_test_keys: frozenset[IdentityKey]
    contract_origin: str
    source_hashes: tuple[tuple[str, str], ...]
    _construction_token: object

    def __post_init__(self) -> None:
        if self._construction_token is not _CONSTRUCTION_TOKEN:
            raise PhaseBMembershipError(
                "Membership contracts must be derived by a governed classmethod.",
                "UNGOVERNED_MEMBERSHIP_CONSTRUCTION",
            )
        if not all(
            isinstance(value, frozenset)
            for value in (
                self.authorized_keys,
                self.inner_validation_keys,
                self.outer_test_keys,
            )
        ):
            raise PhaseBMembershipError(
                "Membership identity collections must be immutable frozensets.",
                "MUTABLE_MEMBERSHIP_CONTRACT",
            )
        if self.fit_stage not in FIT_STAGES:
            raise PhaseBMembershipError("Invalid fit stage.", "INVALID_FIT_STAGE")
        if self.outer_fold not in range(1, 6):
            raise PhaseBMembershipError("outer_fold must be 1..5.", "INVALID_OUTER_FOLD")
        if self.fit_stage == "INNER_TRAIN" and self.inner_fold not in range(1, 5):
            raise PhaseBMembershipError(
                "INNER_TRAIN requires inner_fold 1..4.", "INVALID_INNER_FOLD"
            )
        if self.fit_stage == "OUTER_DEVELOPMENT_REFIT" and self.inner_fold is not None:
            raise PhaseBMembershipError(
                "OUTER_DEVELOPMENT_REFIT requires inner_fold=None.",
                "INVALID_INNER_FOLD",
            )
        if not self.authorized_keys:
            raise PhaseBMembershipError("Authorized set is empty.", "EMPTY_AUTHORIZATION")
        if len(self.authorized_keys) == 4341:
            raise PhaseBMembershipError(
                "All 4,341 spectra may not be authorized for fitting.",
                "GLOBAL_FIT_PROHIBITED",
            )
        if self.authorized_keys & self.inner_validation_keys:
            raise PhaseBMembershipError(
                "Authorized and inner-validation sets overlap.",
                "AUTHORIZATION_OVERLAP",
            )
        if self.authorized_keys & self.outer_test_keys:
            raise PhaseBMembershipError(
                "Authorized and outer-test sets overlap.",
                "AUTHORIZATION_OVERLAP",
            )

    @property
    def authorized_count(self) -> int:
        return len(self.authorized_keys)

    @property
    def authorized_identity_hash(self) -> str:
        return canonical_identity_hash(self.authorized_keys)

    @property
    def authorized_patient_count(self) -> int:
        return len({key[2] for key in self.authorized_keys})

    @classmethod
    def from_frozen_phase_b_manifests(
        cls,
        project_root: str | Path,
        *,
        fit_stage: str,
        outer_fold: int,
        inner_fold: int | None = None,
    ) -> "ExactSpectrumMembership":
        if fit_stage not in FIT_STAGES:
            raise PhaseBMembershipError("Invalid fit stage.", "INVALID_FIT_STAGE")
        if outer_fold not in range(1, 6):
            raise PhaseBMembershipError(
                "outer_fold must be 1..5.", "INVALID_OUTER_FOLD"
            )
        if fit_stage == "INNER_TRAIN" and inner_fold not in range(1, 5):
            raise PhaseBMembershipError(
                "INNER_TRAIN requires inner_fold 1..4.", "INVALID_INNER_FOLD"
            )
        if fit_stage == "OUTER_DEVELOPMENT_REFIT" and inner_fold is not None:
            raise PhaseBMembershipError(
                "OUTER_DEVELOPMENT_REFIT requires inner_fold=None.",
                "INVALID_INNER_FOLD",
            )
        root = Path(project_root).resolve()
        outer_path = root / PHASE_B_RELATIVE / OUTER_MANIFEST_NAME
        inner_path = root / PHASE_B_RELATIVE / INNER_MANIFEST_NAME
        outer_hash_before = _sha256(outer_path)
        inner_hash_before = _sha256(inner_path)
        if outer_hash_before != EXPECTED_OUTER_MANIFEST_SHA256:
            raise PhaseBMembershipError(
                "Frozen Phase B outer manifest hash mismatch.",
                "OUTER_MANIFEST_HASH_MISMATCH",
            )
        if inner_hash_before != EXPECTED_INNER_MANIFEST_SHA256:
            raise PhaseBMembershipError(
                "Frozen Phase B inner manifest hash mismatch.",
                "INNER_MANIFEST_HASH_MISMATCH",
            )

        outer = pd.read_csv(
            outer_path,
            usecols=list(OUTER_SAFE_COLUMNS),
            dtype={"spectrum_id": str},
            float_precision="round_trip",
        ).loc[:, list(OUTER_SAFE_COLUMNS)]
        inner = pd.read_csv(
            inner_path,
            usecols=list(INNER_SAFE_COLUMNS),
            dtype={"spectrum_id": str},
            float_precision="round_trip",
        ).loc[:, list(INNER_SAFE_COLUMNS)]
        _frame_integral(outer, ("source_row", "patient_id", "outer_test_fold"))
        _frame_integral(
            inner,
            ("source_row", "patient_id", "outer_fold", "inner_validation_fold"),
        )

        if (
            len(outer) != 4341
            or not outer["spectrum_id"].is_unique
            or not outer["source_row"].is_unique
            or set(outer["outer_test_fold"].tolist()) != set(range(1, 6))
        ):
            raise PhaseBMembershipError(
                "Frozen outer manifest structure is invalid.",
                "INVALID_OUTER_MANIFEST",
            )
        outer_all_keys = _keys_from_frame(outer)
        if len(outer_all_keys) != len(outer):
            raise PhaseBMembershipError(
                "Frozen outer manifest contains duplicate composite identities.",
                "DUPLICATE_MANIFEST_IDENTITIES",
            )
        outer_test = outer.loc[outer["outer_test_fold"].eq(int(outer_fold))]
        outer_development = outer.loc[~outer["outer_test_fold"].eq(int(outer_fold))]
        outer_test_keys = _keys_from_frame(outer_test)
        outer_development_keys = _keys_from_frame(outer_development)
        if (
            outer_test_keys & outer_development_keys
            or outer_test_keys | outer_development_keys != outer_all_keys
        ):
            raise PhaseBMembershipError(
                "Outer development/test partition is not exact.",
                "INVALID_OUTER_PARTITION",
            )

        if fit_stage == "OUTER_DEVELOPMENT_REFIT":
            authorized_keys = outer_development_keys
            inner_validation_keys: frozenset[IdentityKey] = frozenset()
        elif fit_stage == "INNER_TRAIN":
            block = inner.loc[inner["outer_fold"].eq(int(outer_fold))]
            if len(block) != len(outer_development_keys):
                raise PhaseBMembershipError(
                    "Inner outer-development block has the wrong size.",
                    "INVALID_INNER_MANIFEST",
                )
            block_keys = _keys_from_frame(block)
            if block_keys != outer_development_keys or len(block_keys) != len(block):
                raise PhaseBMembershipError(
                    "Inner manifest does not exactly reproduce outer development.",
                    "INVALID_INNER_MANIFEST",
                )
            validation = block.loc[
                block["inner_validation_fold"].eq(int(inner_fold))
            ]
            training = block.loc[
                ~block["inner_validation_fold"].eq(int(inner_fold))
            ]
            inner_validation_keys = _keys_from_frame(validation)
            authorized_keys = _keys_from_frame(training)
            if (
                authorized_keys & inner_validation_keys
                or authorized_keys | inner_validation_keys != block_keys
            ):
                raise PhaseBMembershipError(
                    "Inner training/validation partition is not exact.",
                    "INVALID_INNER_PARTITION",
                )
        else:
            raise PhaseBMembershipError("Invalid fit stage.", "INVALID_FIT_STAGE")

        outer_hash_after = _sha256(outer_path)
        inner_hash_after = _sha256(inner_path)
        if (
            outer_hash_after != outer_hash_before
            or inner_hash_after != inner_hash_before
            or outer_hash_after != EXPECTED_OUTER_MANIFEST_SHA256
            or inner_hash_after != EXPECTED_INNER_MANIFEST_SHA256
        ):
            raise PhaseBMembershipError(
                "Frozen Phase B manifest changed during authorization.",
                "MANIFEST_CHANGED_DURING_AUTHORIZATION",
            )

        return cls(
            fit_stage=fit_stage,
            outer_fold=int(outer_fold),
            inner_fold=inner_fold,
            authorized_keys=authorized_keys,
            inner_validation_keys=inner_validation_keys,
            outer_test_keys=outer_test_keys,
            contract_origin="FROZEN_PHASE_B_MANIFESTS",
            source_hashes=(
                (OUTER_MANIFEST_NAME, outer_hash_after),
                (INNER_MANIFEST_NAME, inner_hash_after),
            ),
            _construction_token=_CONSTRUCTION_TOKEN,
        )

    @classmethod
    def _for_phase_a_equivalence_fixture(
        cls,
        *,
        fit_stage: str,
        outer_fold: int,
        inner_fold: int | None,
        records: Sequence[IdentityKey],
    ) -> "ExactSpectrumMembership":
        """Create an exact, non-Phase-B contract only for locked-code comparison."""

        normalized = frozenset((str(a), int(b), int(c)) for a, b, c in records)
        if len(normalized) != len(records):
            raise PhaseBMembershipError(
                "Equivalence fixture contains duplicate identities.",
                "DUPLICATE_EQUIVALENCE_IDENTITIES",
            )
        expected_patients = frozen_preprocessing.FIT_STAGES.get(fit_stage)
        observed_patients = len({key[2] for key in normalized})
        if expected_patients is None or observed_patients != expected_patients:
            raise PhaseBMembershipError(
                "Equivalence fixture must use the legally callable Phase A patient count.",
                "INVALID_EQUIVALENCE_FIXTURE",
            )
        if observed_patients == 35 or len(normalized) == 4341:
            raise PhaseBMembershipError(
                "Equivalence fixtures cannot authorize a Phase B or global fit.",
                "INVALID_EQUIVALENCE_FIXTURE",
            )
        return cls(
            fit_stage=fit_stage,
            outer_fold=int(outer_fold),
            inner_fold=inner_fold,
            authorized_keys=normalized,
            inner_validation_keys=frozenset(),
            outer_test_keys=frozenset(),
            contract_origin="PHASE_A_NUMERICAL_EQUIVALENCE_FIXTURE",
            source_hashes=(("frozen_phase_a_preprocessing.py", EXPECTED_PHASE_A_PREPROCESSING_SHA256),),
            _construction_token=_CONSTRUCTION_TOKEN,
        )

    def validate_received(
        self,
        spectrum_ids: object,
        source_rows: object,
        patient_ids: object,
        n_rows: int,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        ids = np.asarray(spectrum_ids).reshape(-1).astype(str)
        if len(ids) != n_rows:
            raise PhaseBMembershipError(
                "spectrum_ids length must equal the number of fit rows.",
                "SPECTRUM_ID_LENGTH",
            )
        sources = _integral_vector(source_rows, "source_rows", n_rows)
        patients = _integral_vector(patient_ids, "patient_ids", n_rows)
        received_records = [
            (str(spectrum_id), int(source_row), int(patient_id))
            for spectrum_id, source_row, patient_id in zip(
                ids, sources, patients, strict=True
            )
        ]
        received = frozenset(received_records)
        if len(received) != n_rows:
            raise PhaseBMembershipError(
                "Duplicate composite spectrum identities are prohibited.",
                "DUPLICATE_SPECTRUM_IDENTITIES",
            )
        missing = self.authorized_keys - received
        extra = received - self.authorized_keys
        if missing or extra or len(received) != len(self.authorized_keys):
            raise PhaseBMembershipError(
                "Received fit rows do not exactly equal the authorized spectrum set "
                f"(missing={len(missing)}, extra={len(extra)}).",
                "PHASE_B_MEMBERSHIP_MISMATCH",
                missing_count=len(missing),
                extra_count=len(extra),
            )
        return ids, sources, patients


def _feature_matrix_hash(X: np.ndarray, spectrum_ids: np.ndarray) -> str:
    ids = np.asarray(spectrum_ids).reshape(-1).astype(str)
    matrix = np.asarray(X, dtype=np.float64)
    order = np.argsort(ids, kind="mergesort")
    state = {
        "spectrum_id_hash": frozen_preprocessing._hash_strings(ids[order]),
        "feature_array_hash": frozen_preprocessing._hash_array(matrix[order]),
    }
    return hashlib.sha256(
        json.dumps(state, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


_FEATURE_BINDING_TOKEN = object()


def _feature_binding_seal(
    *,
    fit_stage: str,
    outer_fold: int,
    inner_fold: int | None,
    membership_identity_hash: str,
    preprocessing_bound_state_hash: str,
    feature_matrix_hash: str,
) -> str:
    state = {
        "fit_stage": fit_stage,
        "outer_fold": int(outer_fold),
        "inner_fold": inner_fold,
        "membership_identity_hash": membership_identity_hash,
        "preprocessing_bound_state_hash": preprocessing_bound_state_hash,
        "feature_matrix_hash": feature_matrix_hash,
    }
    return hashlib.sha256(
        json.dumps(state, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


@dataclass(frozen=True)
class _PhaseBTrainingFeatureBinding:
    fit_stage: str
    outer_fold: int
    inner_fold: int | None
    membership_identity_hash: str
    preprocessing_bound_state_hash: str
    feature_matrix_hash: str
    binding_seal_hash: str
    _construction_token: object

    def __post_init__(self) -> None:
        if self._construction_token is not _FEATURE_BINDING_TOKEN:
            raise PhaseBMembershipError(
                "Training feature bindings must be created by the fitted Phase B preprocessor.",
                "UNGOVERNED_FEATURE_BINDING",
            )
        self.validate_integrity()

    def validate_integrity(self) -> None:
        expected = _feature_binding_seal(
            fit_stage=self.fit_stage,
            outer_fold=self.outer_fold,
            inner_fold=self.inner_fold,
            membership_identity_hash=self.membership_identity_hash,
            preprocessing_bound_state_hash=self.preprocessing_bound_state_hash,
            feature_matrix_hash=self.feature_matrix_hash,
        )
        if expected != self.binding_seal_hash:
            raise PhaseBMembershipError(
                "Training feature binding integrity check failed.",
                "FEATURE_BINDING_INTEGRITY_MISMATCH",
            )


def _fit_preprocessing_numerical_state(
    instance: frozen_preprocessing.RamanPreprocessor,
    X: np.ndarray,
    ids: np.ndarray,
    patients: np.ndarray,
) -> frozen_preprocessing.RamanPreprocessor:
    """Exact frozen fit suffix after external partition authorization."""

    unique_patients = np.unique(patients)
    order = np.argsort(ids, kind="mergesort")
    X, ids, patients = X[order], ids[order], patients[order]
    instance.training_patient_ids = np.sort(unique_patients)
    instance.training_patient_id_hash = frozen_preprocessing._hash_array(
        instance.training_patient_ids
    )
    instance.training_spectrum_id_hash = frozen_preprocessing._hash_strings(ids)
    instance.training_spectrum_count = int(X.shape[0])
    instance.training_patient_count = int(len(unique_patients))
    instance.emsc_reference = None
    instance.emsc_reference_hash = ""
    instance.emsc_design_diagnostics = {}
    if instance.pipeline_id == "PP03_SG15P1_EMSC6_MC":
        smoothed = instance._savgol(X)
        instance.emsc_reference = np.mean(smoothed, axis=0, dtype=np.float64)
        instance.emsc_reference.setflags(write=False)
        instance.emsc_reference_hash = frozen_preprocessing._hash_array(
            instance.emsc_reference
        )
        design = instance._emsc_design_matrix()
        instance.emsc_design_diagnostics = {
            "design_matrix_rank": int(np.linalg.matrix_rank(design)),
            "design_matrix_condition_number": float(np.linalg.cond(design)),
        }
    prior, _ = instance._prior_operations(X)
    instance.center_vector = np.mean(prior, axis=0, dtype=np.float64)
    instance.center_vector.setflags(write=False)
    instance.center_vector_hash = frozen_preprocessing._hash_array(
        instance.center_vector
    )
    state = {
        "pipeline_id": instance.pipeline_id,
        "axis_hash": instance.axis_hash,
        "fit_stage": instance.fit_stage,
        "outer_fold": instance.outer_fold,
        "inner_fold": instance.inner_fold,
        "training_patient_id_hash": instance.training_patient_id_hash,
        "training_spectrum_id_hash": instance.training_spectrum_id_hash,
        "training_spectrum_count": instance.training_spectrum_count,
        "training_patient_count": instance.training_patient_count,
        "parameters": instance.parameters.__dict__,
        "emsc_reference_hash": instance.emsc_reference_hash,
        "center_vector_hash": instance.center_vector_hash,
        "emsc_design_diagnostics": instance.emsc_design_diagnostics,
    }
    instance.shared_state_hash = hashlib.sha256(
        json.dumps(state, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    instance.is_fitted = True
    return instance


class PhaseBCompatibleRamanPreprocessor(frozen_preprocessing.RamanPreprocessor):
    """Frozen numerical preprocessor with internally derived Phase B authorization."""

    def __init__(
        self,
        pipeline_id: str,
        raman_axis: np.ndarray,
        fit_stage: str,
        outer_fold: int,
        inner_fold: int | None,
        project_root: str | Path,
    ) -> None:
        self.project_root = Path(project_root).resolve()
        axis_path = self.project_root / "01_raw_extracted" / "raman_axis.npy"
        axis_hash_before = _sha256(axis_path)
        if axis_hash_before != EXPECTED_RAMAN_AXIS_SHA256:
            raise PhaseBMembershipError(
                "Frozen Raman axis hash mismatch.", "RAMAN_AXIS_HASH_MISMATCH"
            )
        frozen_axis = np.load(axis_path, allow_pickle=False)
        supplied_axis = np.asarray(raman_axis, dtype=np.float64)
        if supplied_axis.shape != frozen_axis.shape or not np.array_equal(
            supplied_axis, frozen_axis
        ):
            raise PhaseBMembershipError(
                "Supplied Raman axis does not exactly match the frozen axis.",
                "RAMAN_AXIS_IDENTITY_MISMATCH",
            )
        if _sha256(axis_path) != axis_hash_before:
            raise PhaseBMembershipError(
                "Frozen Raman axis changed during authorization.",
                "RAMAN_AXIS_CHANGED_DURING_AUTHORIZATION",
            )
        super().__init__(
            pipeline_id, frozen_axis, fit_stage, outer_fold, inner_fold
        )
        self.membership = ExactSpectrumMembership.from_frozen_phase_b_manifests(
            self.project_root,
            fit_stage=fit_stage,
            outer_fold=int(outer_fold),
            inner_fold=inner_fold,
        )
        if self.membership.contract_origin != "FROZEN_PHASE_B_MANIFESTS":
            raise PhaseBMembershipError(
                "Production preprocessing requires frozen Phase B manifest authorization.",
                "NONPRODUCTION_MEMBERSHIP_CONTRACT",
            )
        self.membership_identity_hash = self.membership.authorized_identity_hash
        self.spectra_path = self.project_root / "01_raw_extracted" / "spectra.npy"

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

    def _verify_raw_spectrum_rows(
        self, X: np.ndarray, source_rows: np.ndarray
    ) -> None:
        hash_before = _sha256(self.spectra_path)
        if hash_before != EXPECTED_SPECTRA_SHA256:
            raise PhaseBMembershipError(
                "Frozen raw spectra hash mismatch.", "SPECTRA_HASH_MISMATCH"
            )
        spectra = np.load(self.spectra_path, mmap_mode="r", allow_pickle=False)
        expected = np.asarray(spectra[source_rows], dtype=np.float64)
        if X.shape != expected.shape or not np.array_equal(X, expected):
            raise PhaseBMembershipError(
                "Fit features do not exactly match their authorized raw source rows.",
                "FEATURE_IDENTITY_MISMATCH",
            )
        if _sha256(self.spectra_path) != hash_before:
            raise PhaseBMembershipError(
                "Frozen raw spectra changed during identity verification.",
                "SPECTRA_CHANGED_DURING_AUTHORIZATION",
            )

    def _seal_bound_state(self) -> None:
        binding = {
            "legacy_shared_state_hash": self.shared_state_hash,
            "membership_identity_hash": self.membership_identity_hash,
            "contract_origin": self.membership.contract_origin,
            "source_hashes": dict(self.membership.source_hashes),
            "raw_spectra_sha256": EXPECTED_SPECTRA_SHA256,
            "raman_axis_sha256": EXPECTED_RAMAN_AXIS_SHA256,
            "adapter_sha256": _sha256(Path(__file__).resolve()),
        }
        self.phase_b_bound_shared_state_hash = hashlib.sha256(
            json.dumps(binding, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()

    def fit(
        self,
        X_train: np.ndarray,
        spectrum_ids: np.ndarray,
        source_rows: np.ndarray,
        patient_ids: np.ndarray,
    ) -> "PhaseBCompatibleRamanPreprocessor":
        """Fit unchanged frozen numerics after exact-spectrum authorization."""

        X = self._validate_matrix(X_train)
        ids = self._validate_spectrum_ids(spectrum_ids, X.shape[0])
        patients = self._validate_patient_ids(patient_ids, X.shape[0])
        _, authorized_rows, membership_patients = self.validate_fit_membership(
            ids, source_rows, patients, X.shape[0]
        )
        if not np.array_equal(patients, membership_patients):
            raise PhaseBMembershipError(
                "Patient identities changed during validation.",
                "IDENTITY_VALIDATION_MISMATCH",
            )
        if X.shape[0] == 4341:
            raise frozen_preprocessing.PreprocessingContractError(
                "Fitting on all 4341 spectra is prohibited.",
                "GLOBAL_FIT_PROHIBITED",
            )
        self._verify_raw_spectrum_rows(X, authorized_rows)
        _fit_preprocessing_numerical_state(self, X, ids, patients)
        self._seal_bound_state()
        return self

    def transform_training_and_bind(
        self,
        X_raw: np.ndarray,
        spectrum_ids: np.ndarray,
        source_rows: np.ndarray,
        patient_ids: np.ndarray,
    ) -> tuple[np.ndarray, _PhaseBTrainingFeatureBinding]:
        """Transform the exact training rows and seal their model-fit feature identity."""

        if not self.is_fitted:
            raise frozen_preprocessing.PreprocessingNotFittedError()
        X = self._validate_matrix(X_raw)
        ids = self._validate_spectrum_ids(spectrum_ids, X.shape[0])
        patients = self._validate_patient_ids(patient_ids, X.shape[0])
        _, authorized_rows, _ = self.validate_fit_membership(
            ids, source_rows, patients, X.shape[0]
        )
        self._verify_raw_spectrum_rows(X, authorized_rows)
        transformed = super().transform(X)
        feature_hash = _feature_matrix_hash(transformed, ids)
        binding_seal = _feature_binding_seal(
            fit_stage=self.fit_stage,
            outer_fold=self.outer_fold,
            inner_fold=self.inner_fold,
            membership_identity_hash=self.membership_identity_hash,
            preprocessing_bound_state_hash=self.phase_b_bound_shared_state_hash,
            feature_matrix_hash=feature_hash,
        )
        binding = _PhaseBTrainingFeatureBinding(
            fit_stage=self.fit_stage,
            outer_fold=self.outer_fold,
            inner_fold=self.inner_fold,
            membership_identity_hash=self.membership_identity_hash,
            preprocessing_bound_state_hash=self.phase_b_bound_shared_state_hash,
            feature_matrix_hash=feature_hash,
            binding_seal_hash=binding_seal,
            _construction_token=_FEATURE_BINDING_TOKEN,
        )
        return transformed, binding


__all__ = [
    "PhaseBCompatibleRamanPreprocessor",
    "PhaseBMembershipError",
]
