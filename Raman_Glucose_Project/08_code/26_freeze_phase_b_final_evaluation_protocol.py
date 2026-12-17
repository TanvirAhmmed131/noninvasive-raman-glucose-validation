"""Freeze the Phase B final-evaluation and Validation Optimism Gap protocol.

This standard-library-only script semantically reads only the new Markdown
protocol and its own source. Existing governed artifacts are streamed as opaque
bytes solely for SHA-256 immutability checks. It does not parse predictions,
references, manifests, metrics, arrays, or model outputs.
"""

from __future__ import annotations

import hashlib
import os
import re
import sys
import tempfile
from pathlib import Path


PROTOCOL_RELATIVE = Path(
    "02_audit/phase_b_final_evaluation_and_validation_optimism_gap_protocol.md"
)
SCRIPT_RELATIVE = Path("08_code/26_freeze_phase_b_final_evaluation_protocol.py")
SIDECAR_RELATIVE = Path(
    "02_audit/phase_b_final_evaluation_protocol_hashes.sha256"
)
EXPECTED_PROTOCOL_SHA256 = (
    "dc97734374a34678781ba2512865daea322faaa44288863cd7f0cbc192200b40"
)

PHASE_B_OUTER_TEST_GLUCOSE_LOADED = False
PHASE_B_PERFORMANCE_CALCULATED = False
VALIDATION_OPTIMISM_GAP_CALCULATED = False
PHASE_A_RESULT_RECALCULATED = False
OUTER_FOLD_2_STARTED = False
BOOTSTRAP_UNIT = "PATIENT"
BOOTSTRAP_REPLICATES = 10000
BOOTSTRAP_SEED = 20260804
PAIRED_DRAWS = True
PRIMARY_GAP_SIGN = "PHASE_A_MINUS_PHASE_B"
PB_RMSE_DEFINITION = "SQRT_MEAN_PATIENT_MSE"

MACHINE_START = "<!-- BEGIN_PHASE_B_FINAL_EVALUATION_MACHINE_CONTRACT -->"
MACHINE_END = "<!-- END_PHASE_B_FINAL_EVALUATION_MACHINE_CONTRACT -->"
MACHINE_LINES = (
    "PROTOCOL_VERSION=1.0",
    "PROTOCOL_DATE=2026-08-11",
    "STATUS=FROZEN_BEFORE_PHASE_B_REFERENCE_JOIN",
    "REQUIRED_LABEL=Intentional random spectrum-level subject-leakage stress test. Not a valid estimate of unseen-patient generalization.",
    "PHASE_B_SPECTRA=4341",
    "PHASE_B_PATIENTS=35",
    "OUTER_FOLDS=5",
    "OUTER_TEST_COUNTS=1:869,2:868,3:868,4:868,5:868",
    "ALL_FIVE_LOCKS_REQUIRED=True",
    "LOCKS_VALIDATED_BEFORE_REFERENCE_JOIN=True",
    "PREDICTION_SCHEMA_EXCLUDES_REFERENCE_AND_ERROR=True",
    "PREDICTIONS_FINITE=True",
    "PREDICTION_SCHEMA=spectrum_id|source_row|patient_id|outer_fold|selected_joint_candidate_id|selected_pipeline_id|selected_model_config_id|prediction_glucose_mmol_L|prediction_order|preprocessing_state_hash|model_state_hash",
    "PREDICTION_LOCK_AUTHORITY=08_code/25_run_phase_b_random_spectrum_leakage.py",
    "PREDICTION_LOCK_AUTHORITY_SHA256=e4691d2bf6449c68158c05450202678bf7b5dfa02cae8c6ca77e71e178440406",
    "COMPOSITE_IDENTITY=spectrum_id|source_row|patient_id",
    "REFERENCE_JOIN_CARDINALITY=ONE_TO_ONE_4341",
    "REFERENCE_MAPPING=01_raw_extracted/metadata.csv",
    "REFERENCE_MAPPING_SHA256=42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd",
    "REFERENCE_COLUMNS=spectrum_id|source_row|patient_id|glucose_mmol_L",
    "PATIENT_METRIC_MAE=mean(abs(prediction-reference))",
    "PATIENT_METRIC_MSE=mean((prediction-reference)^2)",
    "PATIENT_METRIC_RMSE=sqrt(MSE_p)",
    "PATIENT_METRIC_BIAS=mean(prediction-reference)",
    "PHASE_B_PB_MAE=mean_35_patient_MAE",
    "PHASE_B_PB_RMSE=sqrt(mean_35_patient_MSE)",
    "PHASE_B_PB_RMSE_NOT_MEAN_PATIENT_RMSE=True",
    "PHASE_B_MEAN_PATIENT_BIAS=mean_35_patient_Bias",
    "PHASE_B_POOLED_MAE=mean_4341_absolute_errors",
    "PHASE_B_POOLED_RMSE=sqrt(mean_4341_squared_errors)",
    "BOOTSTRAP_UNIT=PATIENT",
    "SPECTRUM_LEVEL_BOOTSTRAP_PROHIBITED=True",
    "BOOTSTRAP_STRATA=FROZEN_PHASE_A_OUTER_FOLDS_1_TO_5",
    "BOOTSTRAP_PATIENTS_PER_STRATUM=7",
    "BOOTSTRAP_DRAWS_PER_REPLICATE=35",
    "BOOTSTRAP_REPLICATES=10000",
    "BOOTSTRAP_SEED=20260804",
    "BOOTSTRAP_GENERATOR=numpy.random.default_rng(20260804)",
    "BOOTSTRAP_STREAM=ONE_CONTINUING_RNG",
    "BOOTSTRAP_ORDER=REPLICATE_1_TO_10000_THEN_STRATUM_1_TO_5",
    "BOOTSTRAP_STRATUM_IDS=SORTED_ASCENDING_NUMERIC",
    "BOOTSTRAP_DRAW_CALL=rng.choice(sorted_stratum_patient_ids,size=7,replace=True)",
    "PAIRED_PHASE_A_PHASE_B_DRAWS=True",
    "PHASE_A_PB_MAE_REPLICATE=mean_sampled_occurrences(Phase_A_MAE_p)",
    "PHASE_A_PB_RMSE_REPLICATE=sqrt(mean_sampled_occurrences(Phase_A_MSE_p))",
    "PHASE_A_MEAN_PATIENT_BIAS_REPLICATE=mean_sampled_occurrences(Phase_A_Bias_p)",
    "INVALID_REPLICATE_ACTION=STOP_NO_DISCARD_NO_REDRAW",
    "CI_PERCENTILES=2.5,97.5",
    "CI_QUANTILE_METHOD=linear",
    "POINT_ESTIMATES=ORIGINAL_35_PATIENT_METRICS",
    "PRIMARY_GAP_SIGN=PHASE_A_MINUS_PHASE_B",
    "GAP_MAE=Phase_A_PB_MAE-Phase_B_PB_MAE",
    "GAP_RMSE=Phase_A_PB_RMSE-Phase_B_PB_RMSE",
    "GAP_MAE_REPLICATE=Phase_A_PB_MAE_b-Phase_B_PB_MAE_b",
    "GAP_RMSE_REPLICATE=Phase_A_PB_RMSE_b-Phase_B_PB_RMSE_b",
    "BIAS_DIFFERENCE=Phase_A_mean_patient_bias-Phase_B_mean_patient_bias",
    "PHASE_A_RETRAIN_OR_RECALCULATION_PROHIBITED=True",
    "PHASE_A_PHASE_B_COMMON_PATIENTS=35",
    "PHASE_A_PATIENT_METRIC_SCHEMA=patient_id|outer_fold|n_spectra|mae_mmol_L|mse_mmol2_L2|rmse_mmol_L|bias_mmol_L",
    "PHASE_B_MEAN_PATIENT_BIAS_CI=PATIENT_BOOTSTRAP_95_PERCENTILE",
    "BIAS_DIFFERENCE_CI=NOT_AUTHORIZED",
    "PHASE_A_POOLED_MAE_RMSE_REPORTING=REQUIRED_SECONDARY_POINT_ESTIMATES",
    "PHASE_B_POOLED_MAE_RMSE_REPORTING=REQUIRED_SECONDARY_POINT_ESTIMATES",
    "PHASE_B_OUTER_TEST_GLUCOSE_LOADED_DURING_FREEZE=False",
    "PHASE_B_PERFORMANCE_CALCULATED_DURING_FREEZE=False",
    "VALIDATION_OPTIMISM_GAP_CALCULATED_DURING_FREEZE=False",
    "OUTER_FOLD_2_STARTED_DURING_FREEZE=False",
    "PROHIBITED_ADDITIONAL_METRICS=MARD|R2|SLOPE_INTERCEPT|GLUCOSE_RANGE|CONSENSUS_ERROR_GRID|BLAND_ALTMAN|CORRELATION",
)
EXPECTED_MACHINE_BLOCK = (
    MACHINE_START + "\n" + "\n".join(MACHINE_LINES) + "\n" + MACHINE_END
)

REQUIRED_PROTOCOL_SNIPPETS = (
    "Reference glucose may be loaded only after every prediction-set gate passes.",
    "The sole authoritative Phase B reference mapping is `01_raw_extracted/metadata.csv`",
    "42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd",
    "(spectrum_id, source_row, patient_id)",
    "Phase_B_PB_MAE = mean_p(MAE_p)",
    "Phase_B_PB_RMSE = sqrt(mean_p(MSE_p))",
    "Phase_B_mean_patient_bias = mean_p(Bias_p)",
    "Phase_B_pooled_MAE = mean_i(abs(prediction_i - reference_i))",
    "Phase_B_pooled_RMSE = sqrt(mean_i((prediction_i - reference_i)^2))",
    "rng = numpy.random.default_rng(20260804)",
    "rng.choice(sorted_stratum_patient_ids, size=7, replace=True)",
    'numpy.quantile(values, [0.025, 0.975], method="linear")',
    "Gap_MAE = Phase_A_PB_MAE - Phase_B_PB_MAE",
    "Gap_RMSE = Phase_A_PB_RMSE - Phase_B_PB_RMSE",
    "Gap_MAE_b = Phase_A_PB_MAE_b - Phase_B_PB_MAE_b",
    "Gap_RMSE_b = Phase_A_PB_RMSE_b - Phase_B_PB_RMSE_b",
    "Bias_difference = Phase_A_mean_patient_bias - Phase_B_mean_patient_bias",
    "Phase_A_PB_MAE_b = mean_sampled_occurrences(Phase_A_MAE_p)",
    "Phase_A_PB_RMSE_b = sqrt(mean_sampled_occurrences(Phase_A_MSE_p))",
    "Phase_A_mean_patient_bias_b = mean_sampled_occurrences(Phase_A_Bias_p)",
    "The patient is the resampling unit. Spectrum-level bootstrap is prohibited.",
    "No invalid replicate may be discarded, redrawn, replaced, or omitted",
    "Do not retrain, refit, repair, or replace any Phase A model",
    "Phase A and Phase B pooled MAE and pooled RMSE must be reported as secondary point estimates.",
    "Intentional random spectrum-level subject-leakage stress test. Not a valid estimate of unseen-patient generalization.",
)

EXPECTED_GOVERNED_INPUT_HASHES = {
    "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_patient_metrics.csv": "5d2cfa4b0e687d97f95658fa5810bc4606aa5e8617fa9808a76e8f6780d1db48",
    "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_headline_metrics.json": "39c7c46dc8c1f719aa4e71916a3b9577b2a3b61a5f6bc578d450944c26d8e227",
    "02_audit/participant_disjoint_outer_fold_manifest.csv": "6758d6a6fc3e4dbae2da588606a9a135ac80ba3a266accfd6ce195037f63347f",
    "02_audit/phase_a_final_evaluation_protocol.md": "5ba1f8bd7e3341056062bb24cef2f490044487dac0282fa267e117861b8c3f18",
    "02_audit/phase_a_final_evaluation_ci_amendment_01.md": "bd8a50e89730482f2ac380410317f534b8040a5b2d1972eca3d5dfba6c250fa2",
    "01_raw_extracted/metadata.csv": "42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd",
    "08_code/25_run_phase_b_random_spectrum_leakage.py": "e4691d2bf6449c68158c05450202678bf7b5dfa02cae8c6ca77e71e178440406",
}

REQUIRED_GOVERNANCE_FILES = (
    "02_audit/participant_disjoint_validation_protocol.md",
    "02_audit/participant_disjoint_outer_fold_manifest.csv",
    "02_audit/participant_disjoint_validation_hashes.sha256",
    "02_audit/phase_a_final_evaluation_protocol.md",
    "02_audit/phase_a_final_evaluation_ci_amendment_01.md",
    "05_modeling/participant_disjoint_nested_cv_phase_a/outer_prediction_lock_manifest.json",
    "05_modeling/participant_disjoint_nested_cv_phase_a/phase_a_hashes.sha256",
    "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_final_evaluation_audit.json",
    "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_patient_metrics.csv",
    "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_headline_metrics.json",
    "05_modeling/phase_b_random_spectrum_leakage/phase_b_random_spectrum_validation_protocol.md",
    "05_modeling/phase_b_random_spectrum_leakage/outer_spectrum_fold_manifest.csv",
    "05_modeling/phase_b_random_spectrum_leakage/inner_spectrum_fold_manifest.csv",
    "05_modeling/phase_b_random_spectrum_leakage/phase_b_split_hashes.sha256",
    "05_modeling/phase_b_random_spectrum_leakage/phase_b_split_audit.json",
    "05_modeling/phase_b_random_spectrum_leakage/split_balance_report.md",
    "02_audit/phase_b_implementation_contract_amendment_01.md",
    "02_audit/phase_b_implementation_compatibility_hashes.sha256",
    "05_modeling/phase_b_random_spectrum_leakage/phase_b_implementation_compatibility_audit.json",
    "08_code/25_run_phase_b_random_spectrum_leakage.py",
    "05_modeling/phase_b_random_spectrum_leakage/phase_b_execution_preflight_v2.json",
    "05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_01/checkpoint_state.json",
    "05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_01/outer_prediction_lock.sha256",
    "01_raw_extracted/metadata.csv",
    PROTOCOL_RELATIVE.as_posix(),
    SCRIPT_RELATIVE.as_posix(),
)


class FreezeError(RuntimeError):
    pass


def locate_root() -> Path:
    root = Path(__file__).resolve().parents[1]
    if not (root / "02_audit").is_dir() or not (root / "08_code").is_dir():
        raise FreezeError(f"Project root could not be resolved from {__file__}.")
    return root


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def require_regular_file(root: Path, relative: str | Path) -> Path:
    candidate = root / relative
    if candidate.is_symlink():
        raise FreezeError(f"Required file is a symbolic link: {relative}")
    path = candidate.resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError as exc:
        raise FreezeError(f"Protected path escapes project root: {relative}") from exc
    if path.is_symlink() or not path.is_file():
        raise FreezeError(f"Required regular file is missing or unsafe: {relative}")
    return path


def protected_snapshot(root: Path) -> dict[str, str]:
    """Hash every regular project file opaquely, excluding only this sidecar.

    File bytes are streamed directly into SHA-256 and are never decoded here.
    This broad snapshot detects any concurrent mutation to an existing Phase A,
    Phase B, source, code, or audit artifact without inspecting its semantics.
    """

    if len(REQUIRED_GOVERNANCE_FILES) != len(set(REQUIRED_GOVERNANCE_FILES)):
        raise FreezeError("Required governance inventory contains duplicates.")
    for relative in REQUIRED_GOVERNANCE_FILES:
        require_regular_file(root, relative)

    snapshot: dict[str, str] = {}
    excluded = SIDECAR_RELATIVE.as_posix()
    root_resolved = root.resolve()
    for directory, directory_names, file_names in os.walk(
        root_resolved, topdown=True, followlinks=False
    ):
        directory_path = Path(directory)
        kept_directories: list[str] = []
        for name in sorted(directory_names):
            child = directory_path / name
            if name == ".git":
                continue
            if child.is_symlink():
                raise FreezeError(
                    f"Symbolic-link directory is not allowed in snapshot: {child}"
                )
            kept_directories.append(name)
        directory_names[:] = kept_directories
        for name in sorted(file_names):
            candidate = directory_path / name
            relative = candidate.relative_to(root_resolved).as_posix()
            if relative == excluded:
                continue
            if candidate.is_symlink() or not candidate.is_file():
                raise FreezeError(
                    f"Non-regular or symbolic-link file in snapshot: {relative}"
                )
            snapshot[relative] = sha256(candidate)
    return snapshot


def validate_governed_inputs(root: Path) -> None:
    observed = {
        relative: sha256(require_regular_file(root, relative))
        for relative in EXPECTED_GOVERNED_INPUT_HASHES
    }
    if observed != EXPECTED_GOVERNED_INPUT_HASHES:
        raise FreezeError(
            "Frozen Phase A input, Phase B reference mapping, or lock-authority hash mismatch."
        )


def normalized_text(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def validate_protocol(protocol_text: str) -> None:
    if protocol_text.count(MACHINE_START) != 1 or protocol_text.count(MACHINE_END) != 1:
        raise FreezeError("Protocol machine-contract delimiters are not unique.")
    start = protocol_text.index(MACHINE_START)
    end = protocol_text.index(MACHINE_END, start) + len(MACHINE_END)
    if protocol_text[start:end] != EXPECTED_MACHINE_BLOCK:
        raise FreezeError("Protocol machine-contract block is not exact.")
    missing = [text for text in REQUIRED_PROTOCOL_SNIPPETS if text not in protocol_text]
    if missing:
        raise FreezeError(f"Protocol is missing required clauses: {missing}")


def validate_script_safety(script_text: str) -> None:
    forbidden_tokens = (
        "read_" + "csv(",
        "np." + "load(",
        "numpy." + "load(",
        "load_frozen_" + "development_targets",
        "load_development_" + "target_binding",
        ".fit" + "(",
        ".predict" + "(",
        ".transform" + "(",
    )
    found = [token for token in forbidden_tokens if token in script_text]
    if found:
        raise FreezeError(f"Freeze script contains prohibited data/fit API: {found}")
    if any(
        (
            PHASE_B_OUTER_TEST_GLUCOSE_LOADED,
            PHASE_B_PERFORMANCE_CALCULATED,
            VALIDATION_OPTIMISM_GAP_CALCULATED,
            PHASE_A_RESULT_RECALCULATED,
            OUTER_FOLD_2_STARTED,
        )
    ):
        raise FreezeError("A prohibited freeze-step operation counter is true.")


def canonical_sidecar(protocol_hash: str, script_hash: str) -> bytes:
    return (
        f"{protocol_hash}  {PROTOCOL_RELATIVE.as_posix()}\n"
        f"{script_hash}  {SCRIPT_RELATIVE.as_posix()}\n"
    ).encode("ascii")


def publish_exclusive(path: Path, content: bytes) -> None:
    if path.exists() or path.is_symlink():
        raise FreezeError(f"Refusing to overwrite existing sidecar: {path}")
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".phase_b_final_evaluation_freeze.", suffix=".tmp", dir=path.parent
    )
    temporary = Path(temporary_name)
    linked = False
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        if temporary.read_bytes() != content:
            raise FreezeError("Staged sidecar failed byte-for-byte validation.")
        os.link(temporary, path)
        linked = True
    except FileExistsError as exc:
        raise FreezeError(f"Refusing to overwrite existing sidecar: {path}") from exc
    except BaseException:
        if linked and path.is_file():
            path.unlink()
        raise
    finally:
        if temporary.exists():
            try:
                temporary.unlink()
            except BaseException as cleanup_error:
                if linked and path.is_file():
                    try:
                        path.unlink()
                    except BaseException as rollback_error:
                        raise FreezeError(
                            "Temporary cleanup and sidecar rollback both failed."
                        ) from rollback_error
                raise FreezeError(
                    "Temporary cleanup failed; the newly linked sidecar was rolled back."
                ) from cleanup_error
    if not linked:
        raise FreezeError("Sidecar was not published.")


def validate_sidecar(
    root: Path, sidecar_path: Path, expected_bytes: bytes
) -> None:
    if sidecar_path.read_bytes() != expected_bytes:
        raise FreezeError("Published sidecar bytes do not match the canonical form.")
    lines = sidecar_path.read_text(encoding="ascii").splitlines()
    pattern = re.compile(r"^([0-9a-f]{64})  ([^\\]+)$")
    if len(lines) != 2:
        raise FreezeError("Sidecar must contain exactly two entries.")
    parsed: dict[str, str] = {}
    for line in lines:
        match = pattern.fullmatch(line)
        if match is None:
            raise FreezeError(f"Malformed sidecar line: {line!r}")
        digest, relative = match.groups()
        if relative in parsed or Path(relative).is_absolute() or ".." in Path(relative).parts:
            raise FreezeError(f"Unsafe or duplicate sidecar member: {relative}")
        parsed[relative] = digest
    expected_members = {
        PROTOCOL_RELATIVE.as_posix(): sha256(root / PROTOCOL_RELATIVE),
        SCRIPT_RELATIVE.as_posix(): sha256(root / SCRIPT_RELATIVE),
    }
    if parsed != expected_members:
        raise FreezeError("Sidecar member hashes do not match current bytes.")


def print_summary(
    status: str,
    protocol_hash: str,
    script_hash: str,
    sidecar_hash: str,
) -> None:
    print("PHASE B FINAL EVALUATION PROTOCOL FREEZE")
    print()
    print(f"Status: {status}")
    print()
    print("Phase B outer-test glucose loaded:")
    print(PHASE_B_OUTER_TEST_GLUCOSE_LOADED)
    print()
    print("Phase B performance calculated:")
    print(PHASE_B_PERFORMANCE_CALCULATED)
    print()
    print("Validation Optimism Gap calculated:")
    print(VALIDATION_OPTIMISM_GAP_CALCULATED)
    print()
    print("Bootstrap unit:")
    print(BOOTSTRAP_UNIT)
    print()
    print("Bootstrap replicates:")
    print(BOOTSTRAP_REPLICATES)
    print()
    print("Bootstrap seed:")
    print(BOOTSTRAP_SEED)
    print()
    print("Paired Phase A/Phase B draws:")
    print(PAIRED_DRAWS)
    print()
    print("Primary gap sign:")
    print(PRIMARY_GAP_SIGN)
    print()
    print("PB-RMSE definition:")
    print(PB_RMSE_DEFINITION)
    print()
    print("Protocol SHA-256:")
    print(protocol_hash)
    print()
    print("Freeze script SHA-256:")
    print(script_hash)
    print()
    print("Sidecar SHA-256:")
    print(sidecar_hash)
    print()
    print("STOP.")


def main() -> int:
    protocol_hash = "UNAVAILABLE"
    script_hash = "UNAVAILABLE"
    sidecar_hash = "NOT_CREATED"
    sidecar_created = False
    root: Path | None = None
    sidecar_path: Path | None = None
    try:
        root = locate_root()
        protocol_path = require_regular_file(root, PROTOCOL_RELATIVE)
        script_path = require_regular_file(root, SCRIPT_RELATIVE)
        sidecar_path = root / SIDECAR_RELATIVE
        if sidecar_path.exists() or sidecar_path.is_symlink():
            raise FreezeError(
                f"Refusing to overwrite existing sidecar: {sidecar_path}"
            )

        before = protected_snapshot(root)
        validate_governed_inputs(root)
        protocol_hash = sha256(protocol_path)
        if protocol_hash != EXPECTED_PROTOCOL_SHA256:
            raise FreezeError("Protocol byte hash does not match the reviewed text.")
        protocol_text = normalized_text(protocol_path)
        script_text = normalized_text(script_path)
        validate_protocol(protocol_text)
        validate_script_safety(script_text)
        if protected_snapshot(root) != before:
            raise FreezeError("A protected artifact changed during validation.")

        protocol_hash = sha256(protocol_path)
        script_hash = sha256(script_path)
        sidecar_bytes = canonical_sidecar(protocol_hash, script_hash)
        publish_exclusive(sidecar_path, sidecar_bytes)
        sidecar_created = True
        validate_sidecar(root, sidecar_path, sidecar_bytes)
        if protected_snapshot(root) != before:
            raise FreezeError("A protected artifact changed during publication.")
        final_sidecar_bytes = sidecar_path.read_bytes()
        if final_sidecar_bytes != sidecar_bytes:
            raise FreezeError("Sidecar changed after final immutability validation.")
        sidecar_hash = hashlib.sha256(final_sidecar_bytes).hexdigest()
        print_summary("PASS", protocol_hash, script_hash, sidecar_hash)
        return 0
    except Exception as exc:
        if sidecar_created and sidecar_path is not None and sidecar_path.is_file():
            sidecar_path.unlink()
            sidecar_hash = "REMOVED_INVALID_SIDECAR"
        print(f"ERROR: {type(exc).__name__}: {exc}")
        print()
        print_summary("FAIL", protocol_hash, script_hash, sidecar_hash)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
