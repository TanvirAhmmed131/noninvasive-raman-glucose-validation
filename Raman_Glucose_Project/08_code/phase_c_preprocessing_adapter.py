"""Phase C PP03 adapter with exact patient/day-block authorization.

The frozen Phase A preprocessing module is hash-gated and remains unchanged.
This adapter replaces only its Phase A partition guard. Numerical fitting and
application use the same frozen operations and an exact copy of the frozen fit
suffix after Phase C identity and raw-row authorization.
"""

from __future__ import annotations

import csv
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
EXPECTED_PHASE_C_PROTOCOL_SHA256 = (
    "fe5bfcc76670e72f380030a64ab5d5b12f700f33040e01d41a60988813fadc43"
)
EXPECTED_PHASE_C_INNER_MANIFEST_SHA256 = (
    "72bf2182f957d1bd4eb57ada9b45c869b7835d276058e35c820188a5f4733e9a"
)
EXPECTED_PHASE_C_FREEZE_SCRIPT_SHA256 = (
    "597fbfc6ce2a07dcd2caf0a948be1bad89fce4b7b378784021ad9fec18110fff"
)
EXPECTED_PHASE_C_SIDECAR_SHA256 = (
    "b23082453e546f14be2b88c4b14d54ccbb9e9322dc319e7688a57df0a666365e"
)
EXPECTED_TEMPORAL_SPLIT_SHA256 = (
    "b6f9dd723b1739ccef76c065cb54ceb7610e0537a995514cc4fb5ca7c6fda080"
)
EXPECTED_SPECTRA_SHA256 = (
    "eb3d7a1c831fecd36d46a9c826abb8a65be419553ea3acbac9adbcd369fc5e3d"
)
EXPECTED_RAMAN_AXIS_SHA256 = (
    "883498f3e48a314ca68564378d931ec3dd768bf2c761e6cd455bdbc7135ab86c"
)

PHASE_C_INNER_TRAIN = "PHASE_C_INNER_TRAIN"
PHASE_C_FINAL_CALIBRATION_REFIT = "PHASE_C_FINAL_CALIBRATION_REFIT"
PHASE_C_FIT_SCOPES = frozenset(
    (PHASE_C_INNER_TRAIN, PHASE_C_FINAL_CALIBRATION_REFIT)
)
ELIGIBLE_PATIENT_IDS = tuple(
    patient_id for patient_id in range(1, 36) if patient_id not in (18, 29)
)
PIPELINE_ID = "PP03_SG15P1_EMSC6_MC"
N_SPECTRA = 4341
IdentityKey = tuple[str, int, int, int]

INNER_COLUMNS = (
    "patient_id",
    "spectrum_id",
    "source_row",
    "analysis_day",
    "phase_c_role",
    "inner_block",
)
TEMPORAL_SAFE_COLUMNS = (
    "spectrum_id",
    "source_row",
    "patient_id",
    "analysis_day",
    "benchmark_patient_eligible",
    "benchmark_role",
)
TEMPORAL_HEADER = (
    "spectrum_id",
    "source_row",
    "patient_id",
    "analysis_day",
    "timestamp_raw",
    "calendar_date",
    "glucose_mmol_L",
    "collection_depth_um",
    "unique_analysis_day_count",
    "benchmark_patient_eligible",
    "benchmark_role",
    "assignment_reason",
    "primary_chronology",
    "patient16_calendar_sensitivity_flag",
    "patient21_mapping_note",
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
if _FROZEN_PATH.parent != Path(__file__).resolve().parent:
    raise RuntimeError("Frozen preprocessing module resolved outside project 08_code.")
if _sha256(_FROZEN_PATH) != EXPECTED_PHASE_A_PREPROCESSING_SHA256:
    raise RuntimeError("Frozen Phase A preprocessing module hash mismatch before import.")
frozen_preprocessing = importlib.import_module("raman_preprocessing")
if Path(frozen_preprocessing.__file__).resolve() != _FROZEN_PATH:
    raise RuntimeError("Imported preprocessing module origin differs from gated path.")
if _sha256(_FROZEN_PATH) != EXPECTED_PHASE_A_PREPROCESSING_SHA256:
    raise RuntimeError("Frozen Phase A preprocessing module changed during import.")


class PhaseCMembershipError(ValueError):
    """Raised before numerical work when Phase C authorization fails."""

    def __init__(
        self,
        message: str,
        code: str = "PHASE_C_MEMBERSHIP_ERROR",
        *,
        missing_count: int = 0,
        extra_count: int = 0,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.missing_count = int(missing_count)
        self.extra_count = int(extra_count)


def _require_file(path: Path) -> None:
    if path.is_symlink() or not path.is_file():
        raise PhaseCMembershipError(
            f"Required governed file is missing or unsafe: {path}",
            "GOVERNED_FILE_MISSING",
        )


def _header(path: Path) -> tuple[str, ...]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        try:
            return tuple(next(csv.reader(handle)))
        except StopIteration as exc:
            raise PhaseCMembershipError("Governed CSV is empty.", "EMPTY_MANIFEST") from exc


def _integral_vector(values: object, name: str, n_rows: int) -> np.ndarray:
    array = np.asarray(values).reshape(-1)
    if len(array) != n_rows:
        raise PhaseCMembershipError(
            f"{name} length must equal the number of rows.",
            f"{name.upper()}_LENGTH",
        )
    try:
        numeric = np.asarray(array, dtype=np.float64)
    except (TypeError, ValueError) as exc:
        raise PhaseCMembershipError(
            f"{name} must contain finite integers.", f"INVALID_{name.upper()}"
        ) from exc
    if not np.isfinite(numeric).all() or not np.all(numeric == np.floor(numeric)):
        raise PhaseCMembershipError(
            f"{name} must contain finite integers.", f"INVALID_{name.upper()}"
        )
    return numeric.astype(np.int64)


def _frame_integral(frame: pd.DataFrame, columns: Sequence[str]) -> None:
    for column in columns:
        values = pd.to_numeric(frame[column], errors="raise").to_numpy(dtype=np.float64)
        if not np.isfinite(values).all() or not np.all(values == np.floor(values)):
            raise PhaseCMembershipError(
                f"Manifest column {column} is not finite and integral.",
                "INVALID_MANIFEST_IDENTIFIERS",
            )
        frame[column] = values.astype(np.int64)


def _keys_from_frame(frame: pd.DataFrame) -> frozenset[IdentityKey]:
    return frozenset(
        (
            str(row.spectrum_id),
            int(row.source_row),
            int(row.patient_id),
            int(row.analysis_day),
        )
        for row in frame.itertuples(index=False)
    )


def canonical_identity_hash(keys: Iterable[IdentityKey]) -> str:
    records = sorted(
        f"{spectrum_id}|{source_row}|{patient_id}|{analysis_day}"
        for spectrum_id, source_row, patient_id, analysis_day in keys
    )
    return hashlib.sha256("\n".join(records).encode("utf-8")).hexdigest()


def _verify_temporal_sidecar(path: Path) -> None:
    raw = path.read_bytes()
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise PhaseCMembershipError("Phase C sidecar is not ASCII.", "SIDECAR_INVALID") from exc
    required = {
        "02_audit/phase_c_patient_specific_temporal_modeling_protocol.md": EXPECTED_PHASE_C_PROTOCOL_SHA256,
        "02_audit/phase_c_inner_day_block_manifest.csv": EXPECTED_PHASE_C_INNER_MANIFEST_SHA256,
        "08_code/29_freeze_phase_c_patient_specific_temporal_protocol.py": EXPECTED_PHASE_C_FREEZE_SCRIPT_SHA256,
        "02_audit/original_style_candidate_split_manifest.csv": EXPECTED_TEMPORAL_SPLIT_SHA256,
    }
    observed: dict[str, str] = {}
    for line in text.splitlines():
        parts = line.split("  ", 1)
        if len(parts) != 2 or len(parts[0]) != 64:
            raise PhaseCMembershipError("Malformed Phase C sidecar.", "SIDECAR_INVALID")
        observed[parts[1]] = parts[0]
    if any(observed.get(name) != digest for name, digest in required.items()):
        raise PhaseCMembershipError(
            "Phase C sidecar does not govern the required authorities.",
            "SIDECAR_MEMBERSHIP_MISMATCH",
        )


def _load_frozen_authorities(
    project_root: Path,
) -> tuple[pd.DataFrame, pd.DataFrame, tuple[tuple[str, str], ...]]:
    paths = {
        "02_audit/phase_c_patient_specific_temporal_modeling_protocol.md": (
            project_root / "02_audit" / "phase_c_patient_specific_temporal_modeling_protocol.md"
        ),
        "02_audit/phase_c_inner_day_block_manifest.csv": (
            project_root / "02_audit" / "phase_c_inner_day_block_manifest.csv"
        ),
        "08_code/29_freeze_phase_c_patient_specific_temporal_protocol.py": (
            project_root / "08_code" / "29_freeze_phase_c_patient_specific_temporal_protocol.py"
        ),
        "02_audit/phase_c_temporal_protocol_hashes.sha256": (
            project_root / "02_audit" / "phase_c_temporal_protocol_hashes.sha256"
        ),
        "02_audit/original_style_candidate_split_manifest.csv": (
            project_root / "02_audit" / "original_style_candidate_split_manifest.csv"
        ),
    }
    expected = {
        "02_audit/phase_c_patient_specific_temporal_modeling_protocol.md": EXPECTED_PHASE_C_PROTOCOL_SHA256,
        "02_audit/phase_c_inner_day_block_manifest.csv": EXPECTED_PHASE_C_INNER_MANIFEST_SHA256,
        "08_code/29_freeze_phase_c_patient_specific_temporal_protocol.py": EXPECTED_PHASE_C_FREEZE_SCRIPT_SHA256,
        "02_audit/phase_c_temporal_protocol_hashes.sha256": EXPECTED_PHASE_C_SIDECAR_SHA256,
        "02_audit/original_style_candidate_split_manifest.csv": EXPECTED_TEMPORAL_SPLIT_SHA256,
    }
    before: dict[str, str] = {}
    for name, path in paths.items():
        _require_file(path)
        before[name] = _sha256(path)
    if before != expected:
        raise PhaseCMembershipError(
            "Frozen Phase C authority hash mismatch.", "PHASE_C_AUTHORITY_HASH_MISMATCH"
        )
    _verify_temporal_sidecar(paths["02_audit/phase_c_temporal_protocol_hashes.sha256"])

    inner_path = paths["02_audit/phase_c_inner_day_block_manifest.csv"]
    temporal_path = paths["02_audit/original_style_candidate_split_manifest.csv"]
    if _header(inner_path) != INNER_COLUMNS:
        raise PhaseCMembershipError("Phase C inner manifest schema mismatch.", "INNER_SCHEMA")
    if _header(temporal_path) != TEMPORAL_HEADER:
        raise PhaseCMembershipError("Temporal split schema mismatch.", "TEMPORAL_SCHEMA")
    inner = pd.read_csv(inner_path, usecols=list(INNER_COLUMNS), dtype={"spectrum_id": str})
    inner = inner.loc[:, list(INNER_COLUMNS)]
    temporal = pd.read_csv(
        temporal_path,
        usecols=list(TEMPORAL_SAFE_COLUMNS),
        dtype={"spectrum_id": str},
        float_precision="round_trip",
    ).loc[:, list(TEMPORAL_SAFE_COLUMNS)]
    _frame_integral(inner, ("source_row", "patient_id", "analysis_day", "inner_block"))
    _frame_integral(temporal, ("source_row", "patient_id", "analysis_day"))

    if (
        len(inner) != 3279
        or not inner["spectrum_id"].is_unique
        or not inner["source_row"].is_unique
        or set(inner["patient_id"].tolist()) != set(ELIGIBLE_PATIENT_IDS)
        or set(inner["inner_block"].tolist()) != set(range(1, 11))
        or not inner["phase_c_role"].eq("calibration").all()
    ):
        raise PhaseCMembershipError("Frozen inner manifest structure is invalid.", "INNER_STRUCTURE")
    if (
        len(temporal) != N_SPECTRA
        or not temporal["spectrum_id"].is_unique
        or not temporal["source_row"].is_unique
        or temporal["patient_id"].nunique() != 35
    ):
        raise PhaseCMembershipError("Frozen temporal split structure is invalid.", "TEMPORAL_STRUCTURE")
    role_counts = temporal["benchmark_role"].value_counts().to_dict()
    if role_counts != {
        "calibration": 3279,
        "validation": 666,
        "unassigned_middle": 165,
        "ineligible_insufficient_days": 231,
    }:
        raise PhaseCMembershipError("Temporal role counts are invalid.", "TEMPORAL_ROLE_COUNTS")
    temporal_calibration = temporal.loc[
        temporal["benchmark_role"].eq("calibration"),
        ["spectrum_id", "source_row", "patient_id", "analysis_day"],
    ]
    if _keys_from_frame(temporal_calibration) != _keys_from_frame(inner):
        raise PhaseCMembershipError(
            "Inner manifest does not exactly equal temporal calibration.",
            "CALIBRATION_IDENTITY_MISMATCH",
        )
    if inner.groupby("patient_id")["analysis_day"].nunique().ne(25).any():
        raise PhaseCMembershipError("An eligible patient lacks 25 calibration days.", "DAY_COUNT")
    if inner.groupby(["patient_id", "analysis_day"])["inner_block"].nunique().ne(1).any():
        raise PhaseCMembershipError("A calibration day spans multiple blocks.", "DAY_SPLIT")

    after = {name: _sha256(path) for name, path in paths.items()}
    if after != before or after != expected:
        raise PhaseCMembershipError(
            "A frozen Phase C authority changed during loading.",
            "PHASE_C_AUTHORITY_CHANGED",
        )
    return inner, temporal, tuple(sorted(after.items()))


_MEMBERSHIP_TOKEN = object()


@dataclass(frozen=True)
class ExactPhaseCMembership:
    fit_scope: str
    patient_id: int
    held_out_block: int | None
    authorized_training_keys: frozenset[IdentityKey]
    held_out_keys: frozenset[IdentityKey]
    final_validation_keys: frozenset[IdentityKey]
    middle_keys: frozenset[IdentityKey]
    ineligible_keys: frozenset[IdentityKey]
    all_calibration_keys: frozenset[IdentityKey]
    contract_origin: str
    source_hashes: tuple[tuple[str, str], ...]
    _construction_token: object

    def __post_init__(self) -> None:
        if self._construction_token is not _MEMBERSHIP_TOKEN:
            raise PhaseCMembershipError(
                "Membership contracts require a governed factory.",
                "UNGOVERNED_MEMBERSHIP_CONSTRUCTION",
            )
        if self.fit_scope not in PHASE_C_FIT_SCOPES:
            raise PhaseCMembershipError("Invalid Phase C fit scope.", "INVALID_FIT_SCOPE")
        if self.patient_id not in ELIGIBLE_PATIENT_IDS:
            raise PhaseCMembershipError("Patient is not Phase C eligible.", "INELIGIBLE_PATIENT")
        if self.fit_scope == PHASE_C_INNER_TRAIN and (
            isinstance(self.held_out_block, (bool, np.bool_))
            or self.held_out_block not in range(1, 11)
        ):
            raise PhaseCMembershipError("Inner training requires block 1..10.", "INVALID_INNER_BLOCK")
        if self.fit_scope == PHASE_C_FINAL_CALIBRATION_REFIT and self.held_out_block is not None:
            raise PhaseCMembershipError("Final refit requires held_out_block=None.", "INVALID_INNER_BLOCK")
        collections = (
            self.authorized_training_keys,
            self.held_out_keys,
            self.final_validation_keys,
            self.middle_keys,
            self.ineligible_keys,
            self.all_calibration_keys,
        )
        if not all(isinstance(value, frozenset) for value in collections):
            raise PhaseCMembershipError("Membership sets must be immutable.", "MUTABLE_MEMBERSHIP")
        if not self.authorized_training_keys:
            raise PhaseCMembershipError("Authorized training set is empty.", "EMPTY_AUTHORIZATION")
        prohibited = self.held_out_keys | self.final_validation_keys | self.middle_keys | self.ineligible_keys
        if self.authorized_training_keys & prohibited:
            raise PhaseCMembershipError("Authorized and prohibited sets overlap.", "AUTHORIZATION_OVERLAP")
        if self.contract_origin.startswith("PHASE_A_") and self.contract_origin.endswith(
            "_NUMERICAL_EQUIVALENCE_FIXTURE"
        ):
            if (
                self.held_out_keys
                or self.final_validation_keys
                or self.middle_keys
                or self.ineligible_keys
                or self.authorized_training_keys != self.all_calibration_keys
            ):
                raise PhaseCMembershipError(
                    "Phase A equivalence fixture contains prohibited sets.",
                    "INVALID_EQUIVALENCE_FIXTURE",
                )
            return
        if self.fit_scope == PHASE_C_INNER_TRAIN:
            if (
                not self.held_out_keys
                or self.authorized_training_keys | self.held_out_keys != self.all_calibration_keys
            ):
                raise PhaseCMembershipError("Inner partition is not exact.", "INVALID_INNER_PARTITION")
        elif self.authorized_training_keys != self.all_calibration_keys or self.held_out_keys:
            raise PhaseCMembershipError("Final-refit partition is not exact.", "INVALID_FINAL_PARTITION")

    @property
    def training_identity_hash(self) -> str:
        return canonical_identity_hash(self.authorized_training_keys)

    @property
    def held_out_identity_hash(self) -> str:
        return canonical_identity_hash(self.held_out_keys)

    @property
    def final_validation_identity_hash(self) -> str:
        return canonical_identity_hash(self.final_validation_keys)

    @property
    def contract_fingerprint(self) -> str:
        state = {
            "fit_scope": self.fit_scope,
            "patient_id": self.patient_id,
            "held_out_block": self.held_out_block,
            "training_identity_hash": self.training_identity_hash,
            "held_out_identity_hash": self.held_out_identity_hash,
            "final_validation_identity_hash": self.final_validation_identity_hash,
            "middle_identity_hash": canonical_identity_hash(self.middle_keys),
            "ineligible_identity_hash": canonical_identity_hash(self.ineligible_keys),
            "all_calibration_identity_hash": canonical_identity_hash(
                self.all_calibration_keys
            ),
            "contract_origin": self.contract_origin,
            "source_hashes": list(self.source_hashes),
        }
        return hashlib.sha256(
            json.dumps(state, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()

    @classmethod
    def from_frozen_phase_c_authorities(
        cls,
        project_root: str | Path,
        *,
        fit_scope: str,
        patient_id: int,
        held_out_block: int | None = None,
    ) -> "ExactPhaseCMembership":
        if fit_scope not in PHASE_C_FIT_SCOPES:
            raise PhaseCMembershipError("Invalid Phase C fit scope.", "INVALID_FIT_SCOPE")
        if isinstance(patient_id, (bool, np.bool_)):
            raise PhaseCMembershipError("Invalid patient ID.", "INVALID_PATIENT_ID")
        try:
            patient = int(patient_id)
        except (TypeError, ValueError) as exc:
            raise PhaseCMembershipError("Invalid patient ID.", "INVALID_PATIENT_ID") from exc
        if patient != patient_id:
            raise PhaseCMembershipError("Invalid patient ID.", "INVALID_PATIENT_ID")
        if patient not in ELIGIBLE_PATIENT_IDS:
            raise PhaseCMembershipError("Patient is not Phase C eligible.", "INELIGIBLE_PATIENT")
        if fit_scope == PHASE_C_INNER_TRAIN:
            if isinstance(held_out_block, (bool, np.bool_)):
                raise PhaseCMembershipError("Inner training requires block 1..10.", "INVALID_INNER_BLOCK")
            try:
                block = int(held_out_block)
            except (TypeError, ValueError) as exc:
                raise PhaseCMembershipError(
                    "Inner training requires block 1..10.", "INVALID_INNER_BLOCK"
                ) from exc
            if block != held_out_block or block not in range(1, 11):
                raise PhaseCMembershipError("Inner training requires block 1..10.", "INVALID_INNER_BLOCK")
            held_out_block = block
        elif held_out_block is not None:
            raise PhaseCMembershipError("Final refit requires no held-out block.", "INVALID_INNER_BLOCK")

        inner, temporal, hashes = _load_frozen_authorities(Path(project_root).resolve())
        patient_inner = inner.loc[inner["patient_id"].eq(patient)]
        all_calibration = _keys_from_frame(patient_inner)
        final_validation = _keys_from_frame(
            temporal.loc[
                temporal["patient_id"].eq(patient) & temporal["benchmark_role"].eq("validation")
            ]
        )
        middle = _keys_from_frame(
            temporal.loc[
                temporal["patient_id"].eq(patient)
                & temporal["benchmark_role"].eq("unassigned_middle")
            ]
        )
        ineligible = _keys_from_frame(
            temporal.loc[temporal["benchmark_role"].eq("ineligible_insufficient_days")]
        )
        if len(all_calibration) != len(patient_inner) or patient_inner["analysis_day"].nunique() != 25:
            raise PhaseCMembershipError("Patient calibration membership is invalid.", "PATIENT_CALIBRATION_INVALID")
        if fit_scope == PHASE_C_INNER_TRAIN:
            held = _keys_from_frame(patient_inner.loc[patient_inner["inner_block"].eq(int(held_out_block))])
            training = _keys_from_frame(patient_inner.loc[~patient_inner["inner_block"].eq(int(held_out_block))])
        else:
            held = frozenset()
            training = all_calibration
        return cls(
            fit_scope=fit_scope,
            patient_id=patient,
            held_out_block=held_out_block,
            authorized_training_keys=training,
            held_out_keys=held,
            final_validation_keys=final_validation,
            middle_keys=middle,
            ineligible_keys=ineligible,
            all_calibration_keys=all_calibration,
            contract_origin="FROZEN_PHASE_C_AUTHORITIES",
            source_hashes=hashes,
            _construction_token=_MEMBERSHIP_TOKEN,
        )

    @classmethod
    def _for_phase_a_equivalence_fixture(
        cls,
        *,
        fit_stage: str,
        records: Sequence[IdentityKey],
    ) -> "ExactPhaseCMembership":
        normalized = frozenset(
            (str(spectrum), int(source), int(patient), int(day))
            for spectrum, source, patient, day in records
        )
        expected_patients = frozen_preprocessing.FIT_STAGES.get(fit_stage)
        if (
            len(normalized) != len(records)
            or expected_patients is None
            or len({key[2] for key in normalized}) != expected_patients
            or len(normalized) == N_SPECTRA
        ):
            raise PhaseCMembershipError("Illegal Phase A equivalence fixture.", "INVALID_EQUIVALENCE_FIXTURE")
        return cls(
            fit_scope=PHASE_C_INNER_TRAIN,
            patient_id=ELIGIBLE_PATIENT_IDS[0],
            held_out_block=1,
            authorized_training_keys=normalized,
            held_out_keys=frozenset(),
            final_validation_keys=frozenset(),
            middle_keys=frozenset(),
            ineligible_keys=frozenset(),
            all_calibration_keys=normalized,
            contract_origin=f"PHASE_A_{fit_stage}_NUMERICAL_EQUIVALENCE_FIXTURE",
            source_hashes=(("08_code/raman_preprocessing.py", EXPECTED_PHASE_A_PREPROCESSING_SHA256),),
            _construction_token=_MEMBERSHIP_TOKEN,
        )

    def _validate_exact(
        self,
        expected: frozenset[IdentityKey],
        spectrum_ids: object,
        source_rows: object,
        patient_ids: object,
        analysis_days: object,
        n_rows: int,
        purpose: str,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        ids = np.asarray(spectrum_ids).reshape(-1).astype(str)
        if len(ids) != n_rows:
            raise PhaseCMembershipError("spectrum_ids length mismatch.", "SPECTRUM_IDS_LENGTH")
        sources = _integral_vector(source_rows, "source_rows", n_rows)
        patients = _integral_vector(patient_ids, "patient_ids", n_rows)
        days = _integral_vector(analysis_days, "analysis_days", n_rows)
        if len(np.unique(ids)) != n_rows or len(np.unique(sources)) != n_rows:
            raise PhaseCMembershipError(
                "Duplicate spectrum or source-row identities are prohibited.",
                "DUPLICATE_SPECTRUM_IDENTITIES",
            )
        records = [
            (str(spectrum), int(source), int(patient), int(day))
            for spectrum, source, patient, day in zip(ids, sources, patients, days, strict=True)
        ]
        received = frozenset(records)
        if len(received) != n_rows:
            raise PhaseCMembershipError("Duplicate composite identities are prohibited.", "DUPLICATE_SPECTRUM_IDENTITIES")
        missing = expected - received
        extra = received - expected
        if missing or extra or len(received) != len(expected):
            raise PhaseCMembershipError(
                f"Received {purpose} rows do not exactly equal authorization "
                f"(missing={len(missing)}, extra={len(extra)}).",
                "PHASE_C_MEMBERSHIP_MISMATCH",
                missing_count=len(missing),
                extra_count=len(extra),
            )
        return ids, sources, patients, days

    def validate_training_received(self, *args: object, n_rows: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        return self._validate_exact(self.authorized_training_keys, *args, n_rows, "training")

    def validate_held_out_received(self, *args: object, n_rows: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        if self.fit_scope != PHASE_C_INNER_TRAIN:
            raise PhaseCMembershipError("Held-out authorization requires inner scope.", "INVALID_APPLICATION_SCOPE")
        return self._validate_exact(self.held_out_keys, *args, n_rows, "held-out")

    def validate_final_validation_received(self, *args: object, n_rows: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        if self.fit_scope != PHASE_C_FINAL_CALIBRATION_REFIT:
            raise PhaseCMembershipError("Final validation requires final-refit scope.", "INVALID_APPLICATION_SCOPE")
        return self._validate_exact(self.final_validation_keys, *args, n_rows, "final-validation")


def _feature_matrix_hash(
    matrix: np.ndarray,
    spectrum_ids: np.ndarray,
    source_rows: np.ndarray,
    patient_ids: np.ndarray,
    analysis_days: np.ndarray,
) -> str:
    ids = np.asarray(spectrum_ids).reshape(-1).astype(str)
    order = np.argsort(ids, kind="mergesort")
    state = {
        "spectrum_ids": frozen_preprocessing._hash_strings(ids[order]),
        "source_rows": frozen_preprocessing._hash_array(np.asarray(source_rows)[order]),
        "patient_ids": frozen_preprocessing._hash_array(np.asarray(patient_ids)[order]),
        "analysis_days": frozen_preprocessing._hash_array(np.asarray(analysis_days)[order]),
        "features": frozen_preprocessing._hash_array(np.asarray(matrix, dtype=np.float64)[order]),
    }
    return hashlib.sha256(
        json.dumps(state, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


_FEATURE_BINDING_TOKEN = object()


def _feature_binding_seal_values(
    *,
    fit_scope: str,
    patient_id: int,
    held_out_block: int | None,
    purpose: str,
    identity_hash: str,
    preprocessing_bound_state_hash: str,
    feature_matrix_hash: str,
    row_count: int,
) -> str:
    state = {
        "fit_scope": fit_scope,
        "patient_id": int(patient_id),
        "held_out_block": held_out_block,
        "purpose": purpose,
        "identity_hash": identity_hash,
        "preprocessing_bound_state_hash": preprocessing_bound_state_hash,
        "feature_matrix_hash": feature_matrix_hash,
        "row_count": int(row_count),
    }
    return hashlib.sha256(
        json.dumps(state, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


@dataclass(frozen=True)
class _PhaseCFeatureBinding:
    fit_scope: str
    patient_id: int
    held_out_block: int | None
    purpose: str
    identity_hash: str
    preprocessing_bound_state_hash: str
    feature_matrix_hash: str
    row_count: int
    binding_seal_hash: str
    _construction_token: object

    def __post_init__(self) -> None:
        if self._construction_token is not _FEATURE_BINDING_TOKEN:
            raise PhaseCMembershipError("Feature binding is not governed.", "UNGOVERNED_FEATURE_BINDING")
        self.validate_integrity()

    def validate_integrity(self) -> None:
        if self.purpose not in {"TRAINING", "INNER_HELDOUT", "FINAL_VALIDATION"}:
            raise PhaseCMembershipError("Invalid feature binding purpose.", "INVALID_FEATURE_BINDING")
        expected = _feature_binding_seal_values(
            fit_scope=self.fit_scope,
            patient_id=self.patient_id,
            held_out_block=self.held_out_block,
            purpose=self.purpose,
            identity_hash=self.identity_hash,
            preprocessing_bound_state_hash=self.preprocessing_bound_state_hash,
            feature_matrix_hash=self.feature_matrix_hash,
            row_count=self.row_count,
        )
        if expected != self.binding_seal_hash:
            raise PhaseCMembershipError("Feature binding integrity mismatch.", "FEATURE_BINDING_INTEGRITY_MISMATCH")


_ISSUED_FEATURE_BINDINGS: dict[int, _PhaseCFeatureBinding] = {}


def _register_issued_feature_binding(
    binding: _PhaseCFeatureBinding,
) -> _PhaseCFeatureBinding:
    _ISSUED_FEATURE_BINDINGS[id(binding)] = binding
    return binding


def _require_issued_feature_binding(binding: _PhaseCFeatureBinding) -> None:
    if _ISSUED_FEATURE_BINDINGS.get(id(binding)) is not binding:
        raise PhaseCMembershipError(
            "Feature binding was not issued by an authorized transform.",
            "UNISSUED_FEATURE_BINDING",
        )


def _fit_preprocessing_numerical_state(
    instance: frozen_preprocessing.RamanPreprocessor,
    X: np.ndarray,
    ids: np.ndarray,
    patients: np.ndarray,
) -> frozen_preprocessing.RamanPreprocessor:
    """Exact frozen fit suffix after external membership authorization."""

    unique_patients = np.unique(patients)
    order = np.argsort(ids, kind="mergesort")
    X, ids, patients = X[order], ids[order], patients[order]
    instance.training_patient_ids = np.sort(unique_patients)
    instance.training_patient_id_hash = frozen_preprocessing._hash_array(instance.training_patient_ids)
    instance.training_spectrum_id_hash = frozen_preprocessing._hash_strings(ids)
    instance.training_spectrum_count = int(X.shape[0])
    instance.training_patient_count = int(len(unique_patients))
    instance.emsc_reference = None
    instance.emsc_reference_hash = ""
    instance.emsc_design_diagnostics = {}
    if instance.pipeline_id == PIPELINE_ID:
        smoothed = instance._savgol(X)
        instance.emsc_reference = np.mean(smoothed, axis=0, dtype=np.float64)
        instance.emsc_reference.setflags(write=False)
        instance.emsc_reference_hash = frozen_preprocessing._hash_array(instance.emsc_reference)
        design = instance._emsc_design_matrix()
        instance.emsc_design_diagnostics = {
            "design_matrix_rank": int(np.linalg.matrix_rank(design)),
            "design_matrix_condition_number": float(np.linalg.cond(design)),
        }
    prior, _ = instance._prior_operations(X)
    instance.center_vector = np.mean(prior, axis=0, dtype=np.float64)
    instance.center_vector.setflags(write=False)
    instance.center_vector_hash = frozen_preprocessing._hash_array(instance.center_vector)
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


class PhaseCCompatibleRamanPreprocessor(frozen_preprocessing.RamanPreprocessor):
    """PP03 with exact Phase C membership and unchanged frozen numerics."""

    def __init__(
        self,
        pipeline_id: str,
        raman_axis: np.ndarray,
        fit_scope: str,
        patient_id: int,
        held_out_block: int | None,
        project_root: str | Path,
    ) -> None:
        if pipeline_id != PIPELINE_ID:
            raise frozen_preprocessing.PreprocessingContractError(
                "Phase C authorizes only PP03_SG15P1_EMSC6_MC.", "INVALID_PIPELINE_ID"
            )
        self.project_root = Path(project_root).resolve()
        axis_path = self.project_root / "01_raw_extracted" / "raman_axis.npy"
        _require_file(axis_path)
        axis_hash_before = _sha256(axis_path)
        if axis_hash_before != EXPECTED_RAMAN_AXIS_SHA256:
            raise PhaseCMembershipError("Frozen Raman axis hash mismatch.", "RAMAN_AXIS_HASH_MISMATCH")
        frozen_axis = np.load(axis_path, allow_pickle=False)
        supplied = np.asarray(raman_axis, dtype=np.float64)
        if supplied.shape != frozen_axis.shape or not np.array_equal(supplied, frozen_axis):
            raise PhaseCMembershipError("Supplied Raman axis is not frozen axis.", "RAMAN_AXIS_IDENTITY_MISMATCH")
        if _sha256(axis_path) != axis_hash_before:
            raise PhaseCMembershipError("Frozen Raman axis changed during load.", "RAMAN_AXIS_CHANGED")
        if fit_scope not in PHASE_C_FIT_SCOPES:
            raise PhaseCMembershipError("Invalid Phase C fit scope.", "INVALID_FIT_SCOPE")

        membership = ExactPhaseCMembership.from_frozen_phase_c_authorities(
            self.project_root,
            fit_scope=fit_scope,
            patient_id=patient_id,
            held_out_block=held_out_block,
        )

        axis = np.asarray(frozen_axis, dtype=np.float64)
        if axis.ndim != 1 or axis.shape[0] != 940 or not np.isfinite(axis).all() or not np.all(np.diff(axis) > 0):
            raise frozen_preprocessing.PreprocessingContractError("Frozen Raman axis is invalid.", "INVALID_AXIS")
        self.pipeline_id = pipeline_id
        self.fit_stage = fit_scope
        self.outer_fold = membership.patient_id
        self.inner_fold = membership.held_out_block
        self.raman_axis = np.array(axis, dtype=np.float64, copy=True)
        self.raman_axis.setflags(write=False)
        self.axis_hash = frozen_preprocessing._hash_array(self.raman_axis)
        self.parameters = frozen_preprocessing._PipelineParameters()
        self.is_fitted = False
        self.phase_c_fit_scope = fit_scope
        self.phase_c_patient_id = membership.patient_id
        self.phase_c_held_out_block = membership.held_out_block
        self._phase_c_membership = membership
        self._phase_c_membership_contract_fingerprint = membership.contract_fingerprint
        self.__feature_issue_token = object()
        if self._phase_c_membership.contract_origin != "FROZEN_PHASE_C_AUTHORITIES":
            raise PhaseCMembershipError("Production adapter requires frozen Phase C authority.", "NONPRODUCTION_MEMBERSHIP")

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

    def _validate_raw_rows(
        self, X: np.ndarray, source_rows: np.ndarray
    ) -> None:
        spectra_path = self.project_root / "01_raw_extracted" / "spectra.npy"
        _require_file(spectra_path)
        hash_before = _sha256(spectra_path)
        if hash_before != EXPECTED_SPECTRA_SHA256:
            raise PhaseCMembershipError("Frozen spectra hash mismatch.", "SPECTRA_HASH_MISMATCH")
        spectra = np.load(spectra_path, mmap_mode="r", allow_pickle=False)
        if spectra.shape != (N_SPECTRA, 940):
            raise PhaseCMembershipError("Frozen spectra shape mismatch.", "SPECTRA_SHAPE_MISMATCH")
        if np.any(source_rows < 0) or np.any(source_rows >= N_SPECTRA):
            raise PhaseCMembershipError("source_row is outside frozen spectra.", "INVALID_SOURCE_ROWS")
        expected = np.asarray(spectra[source_rows], dtype=np.float64)
        if X.shape != expected.shape or not np.array_equal(X, expected):
            raise PhaseCMembershipError("Raw feature rows do not match source_row.", "RAW_FEATURE_IDENTITY_MISMATCH")
        if _sha256(spectra_path) != hash_before:
            raise PhaseCMembershipError("Frozen spectra changed during validation.", "SPECTRA_CHANGED")

    def fit(
        self,
        X_train: np.ndarray,
        spectrum_ids: np.ndarray,
        source_rows: np.ndarray,
        patient_ids: np.ndarray,
        analysis_days: np.ndarray,
    ) -> "PhaseCCompatibleRamanPreprocessor":
        self._assert_membership_context()
        X = self._validate_matrix(X_train)
        ids = self._validate_spectrum_ids(spectrum_ids, len(X))
        base_patients = self._validate_patient_ids(patient_ids, len(X))
        ids, sources, patients, _ = self.membership.validate_training_received(
            ids, source_rows, base_patients, analysis_days, n_rows=len(X)
        )
        if not np.array_equal(base_patients, patients) or set(patients.tolist()) != {self.phase_c_patient_id}:
            raise PhaseCMembershipError("Training patient identity changed.", "IDENTITY_VALIDATION_MISMATCH")
        self._validate_raw_rows(X, sources)
        _fit_preprocessing_numerical_state(self, X, ids, patients)
        bound = {
            "legacy_shared_state_hash": self.shared_state_hash,
            "fit_scope": self.phase_c_fit_scope,
            "patient_id": self.phase_c_patient_id,
            "held_out_block": self.phase_c_held_out_block,
            "training_identity_hash": self.membership.training_identity_hash,
            "source_hashes": dict(self.membership.source_hashes),
            "axis_sha256": EXPECTED_RAMAN_AXIS_SHA256,
            "spectra_sha256": EXPECTED_SPECTRA_SHA256,
            "adapter_sha256": _sha256(Path(__file__).resolve()),
        }
        self.phase_c_bound_shared_state_hash = hashlib.sha256(
            json.dumps(bound, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        return self

    def __issue_feature_binding(
        self,
        purpose: str,
        transformed: np.ndarray,
        ids: np.ndarray,
        sources: np.ndarray,
        patients: np.ndarray,
        days: np.ndarray,
        identity_hash: str,
        issue_token: object,
    ) -> _PhaseCFeatureBinding:
        if issue_token is not self.__feature_issue_token:
            raise PhaseCMembershipError(
                "Feature binding issue token is invalid.",
                "UNAUTHORIZED_FEATURE_BINDING_ISSUE",
            )
        feature_hash = _feature_matrix_hash(transformed, ids, sources, patients, days)
        seal = _feature_binding_seal_values(
            fit_scope=self.phase_c_fit_scope,
            patient_id=self.phase_c_patient_id,
            held_out_block=self.phase_c_held_out_block,
            purpose=purpose,
            identity_hash=identity_hash,
            preprocessing_bound_state_hash=self.phase_c_bound_shared_state_hash,
            feature_matrix_hash=feature_hash,
            row_count=len(transformed),
        )
        binding = _PhaseCFeatureBinding(
            fit_scope=self.phase_c_fit_scope,
            patient_id=self.phase_c_patient_id,
            held_out_block=self.phase_c_held_out_block,
            purpose=purpose,
            identity_hash=identity_hash,
            preprocessing_bound_state_hash=self.phase_c_bound_shared_state_hash,
            feature_matrix_hash=feature_hash,
            row_count=len(transformed),
            binding_seal_hash=seal,
            _construction_token=_FEATURE_BINDING_TOKEN,
        )
        return _register_issued_feature_binding(binding)

    def _authorized_transform(
        self,
        purpose: str,
        X_raw: np.ndarray,
        spectrum_ids: np.ndarray,
        source_rows: np.ndarray,
        patient_ids: np.ndarray,
        analysis_days: np.ndarray,
    ) -> tuple[np.ndarray, _PhaseCFeatureBinding]:
        self._assert_membership_context()
        if not self.is_fitted:
            raise frozen_preprocessing.PreprocessingNotFittedError()
        X = self._validate_matrix(X_raw)
        ids = self._validate_spectrum_ids(spectrum_ids, len(X))
        patients_base = self._validate_patient_ids(patient_ids, len(X))
        if purpose == "TRAINING":
            ids, sources, patients, days = self.membership.validate_training_received(
                ids, source_rows, patients_base, analysis_days, n_rows=len(X)
            )
            identity_hash = self.membership.training_identity_hash
        elif purpose == "INNER_HELDOUT":
            ids, sources, patients, days = self.membership.validate_held_out_received(
                ids, source_rows, patients_base, analysis_days, n_rows=len(X)
            )
            identity_hash = self.membership.held_out_identity_hash
        elif purpose == "FINAL_VALIDATION":
            ids, sources, patients, days = self.membership.validate_final_validation_received(
                ids, source_rows, patients_base, analysis_days, n_rows=len(X)
            )
            identity_hash = self.membership.final_validation_identity_hash
        else:
            raise PhaseCMembershipError("Invalid transform purpose.", "INVALID_APPLICATION_SCOPE")
        self._validate_raw_rows(X, sources)
        transformed = frozen_preprocessing.RamanPreprocessor.transform(self, X)
        return transformed, self.__issue_feature_binding(
            purpose,
            transformed,
            ids,
            sources,
            patients,
            days,
            identity_hash,
            self.__feature_issue_token,
        )

    def transform_training_and_bind(self, *args: np.ndarray) -> tuple[np.ndarray, _PhaseCFeatureBinding]:
        return self._authorized_transform("TRAINING", *args)

    def transform_held_out_and_bind(self, *args: np.ndarray) -> tuple[np.ndarray, _PhaseCFeatureBinding]:
        if self.phase_c_fit_scope != PHASE_C_INNER_TRAIN:
            raise PhaseCMembershipError("Held-out transform requires inner scope.", "INVALID_APPLICATION_SCOPE")
        return self._authorized_transform("INNER_HELDOUT", *args)

    def transform_final_validation_and_bind(self, *args: np.ndarray) -> tuple[np.ndarray, _PhaseCFeatureBinding]:
        if self.phase_c_fit_scope != PHASE_C_FINAL_CALIBRATION_REFIT:
            raise PhaseCMembershipError("Final validation requires final-refit scope.", "INVALID_APPLICATION_SCOPE")
        return self._authorized_transform("FINAL_VALIDATION", *args)

    def transform(self, *args: object, **kwargs: object) -> None:
        raise PhaseCMembershipError(
            "Use an identity-authorized Phase C transform method.",
            "AUTHORIZED_TRANSFORM_REQUIRED",
        )


__all__ = [
    "PHASE_C_INNER_TRAIN",
    "PHASE_C_FINAL_CALIBRATION_REFIT",
    "PhaseCMembershipError",
    "PhaseCCompatibleRamanPreprocessor",
]
