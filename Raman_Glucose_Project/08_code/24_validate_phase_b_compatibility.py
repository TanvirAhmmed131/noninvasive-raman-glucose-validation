"""Validate Phase B implementation compatibility without running Phase B.

This script performs synthetic numerical-equivalence tests, exact frozen-
manifest membership tests, and target-boundary canaries. It does not fit any
real Phase B partition, load real outer-test glucose, calculate prediction
performance, or update the Phase B execution engine.
"""

from __future__ import annotations

import os


THREAD_VARIABLES = (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "BLIS_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "NUMEXPR_NUM_THREADS",
)
for _thread_variable in THREAD_VARIABLES:
    os.environ[_thread_variable] = "1"

import hashlib
import importlib.util
import inspect
import json
import platform
import tempfile
import warnings
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.exceptions import ConvergenceWarning
from threadpoolctl import threadpool_info, threadpool_limits


_COMPATIBILITY_SOURCE_RELATIVES = (
    "02_audit/phase_b_implementation_contract_amendment_01.md",
    "08_code/phase_b_preprocessing_adapter.py",
    "08_code/phase_b_model_adapter.py",
    "08_code/24_validate_phase_b_compatibility.py",
)
_INITIAL_PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _bootstrap_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


# Capture the bytes that this process is about to execute before importing either
# adapter. The same digests must remain current through testing and publication.
_INITIAL_COMPATIBILITY_ARTIFACT_HASHES = {
    relative: _bootstrap_sha256(_INITIAL_PROJECT_ROOT / relative)
    for relative in _COMPATIBILITY_SOURCE_RELATIVES
}


import phase_b_preprocessing_adapter as phase_b_preprocessing_adapter_module
import phase_b_model_adapter as phase_b_model_adapter_module
from phase_b_model_adapter import PhaseBCompatibleRamanRegressor
from phase_b_preprocessing_adapter import (
    ExactSpectrumMembership,
    PhaseBCompatibleRamanPreprocessor,
    PhaseBMembershipError,
    canonical_identity_hash,
)

frozen_preprocessing = phase_b_preprocessing_adapter_module.frozen_preprocessing
frozen_models = phase_b_model_adapter_module.frozen_models


REQUIRED_LABEL = (
    "Intentional random spectrum-level subject-leakage stress test. "
    "Not a valid estimate of unseen-patient generalization."
)
AUDIT_VERSION = "1.0"
ABSOLUTE_TOLERANCE = 1e-12
RELATIVE_TOLERANCE = 1e-12
PHASE_B_RELATIVE = Path("05_modeling") / "phase_b_random_spectrum_leakage"
AUDIT_RELATIVE = PHASE_B_RELATIVE / "phase_b_implementation_compatibility_audit.json"
SIDECAR_RELATIVE = Path("02_audit") / "phase_b_implementation_compatibility_hashes.sha256"

EXPECTED_HASHES = {
    "08_code/raman_preprocessing.py": "5590e2a409d4060b733688d241bd2380e7465a8a9b726de742fbf32a3cda5bd0",
    "08_code/raman_models.py": "211880e080b41b29989763729e7bcbd57f0ef0e51bc542541f848afd6ad6ddbb",
    "08_code/23_run_phase_b_random_spectrum_leakage.py": "f1eea62af9d8db6dbe2cd02a66e86ff43019ce3ce62dbb8368c12fecb677ce9e",
    "05_modeling/phase_b_random_spectrum_leakage/phase_b_execution_preflight.json": "b994f426b8567963f8fe1adb1009d1c24247eb0554b18b9a1fcf35796fe0db96",
    "05_modeling/phase_b_random_spectrum_leakage/phase_b_random_spectrum_validation_protocol.md": "10cc2968d35e0c87b7c609d1429633f387bd7eeed421f6d7cc4f6d494a9163f8",
    "05_modeling/phase_b_random_spectrum_leakage/outer_spectrum_fold_manifest.csv": "63d455b1ffa10805947b82fc5793d1ee63d4475142945e36a12b4d92cabcc4e0",
    "05_modeling/phase_b_random_spectrum_leakage/inner_spectrum_fold_manifest.csv": "a7b7ee17d530c01f3910ab6a32008013cb2e2f4c6c802ab2256a37c120a063e4",
    "05_modeling/phase_b_random_spectrum_leakage/split_balance_report.md": "94868578917ecd949e904fcd6be585cc7c23f48d95cd73adc0e84fac129e356e",
    "05_modeling/phase_b_random_spectrum_leakage/phase_b_split_audit.json": "33143279ee8e8fcb01c10a924c55752ce3aeb9810bcb3992e97da45e7961d407",
    "05_modeling/phase_b_random_spectrum_leakage/phase_b_split_hashes.sha256": "7cb0805028a01d65c7ba74bf451cf0df6c6c67683bc419b40197aee5f75b25b4",
    "02_audit/preprocessing_candidate_registry.csv": "6a4c02a3cee08417c9292db5d95b6b7d7984c4d27e0a8b0c57709d42621df4ba",
    "02_audit/model_candidate_registry.csv": "5bedabc6103021925fec8b09cf450b3c85cedffa0f6a0a7f7b6837f344bffe15",
    "02_audit/joint_preprocessing_model_registry.csv": "54e334268f3b9623d25af83ba2b6483de2cd7841fbe03c3f6ab2da210694b7fd",
    "02_audit/model_implementation_hashes.sha256": "777ae7e7d4a63fc27e4932f6e2166be2758016269c689565f6abc8e36431feb7",
    "02_audit/joint_candidate_smoke_audit.csv": "ad8c07b35f940ac1bcdc8412bd23ff9afba222a875b6c3663a4c1f7df62a0352",
    "02_audit/model_numerical_failure_log.csv": "408342cf8994bd7641fdeb8b9886ad2dd044a717a6089d67a3c9360beb80a881",
    "01_raw_extracted/spectra.npy": "eb3d7a1c831fecd36d46a9c826abb8a65be419553ea3acbac9adbcd369fc5e3d",
    "01_raw_extracted/raman_axis.npy": "883498f3e48a314ca68564378d931ec3dd768bf2c761e6cd455bdbc7135ab86c",
}

SIDECAR_MEMBERS = (
    *_COMPATIBILITY_SOURCE_RELATIVES,
    "05_modeling/phase_b_random_spectrum_leakage/phase_b_implementation_compatibility_audit.json",
)

EXPECTED_OUTER_COUNTS_AND_HASHES = {
    1: (3472, "31d734dbffcf253575b513fe88757d6ac9bbc9c1f83550669766cf40f73d9ed2"),
    2: (3473, "7b6f5f7187ed7a961ca8c5bbc9a31d61f0ed07067e69e8614ea82a5ce29ee917"),
    3: (3473, "213ebaa85e18a0573e8584628d1af876783d63940f5fc3ccc8b7debbd28882ba"),
    4: (3473, "627befa562d1318db12304212c5db50f58885ae9bd2351a7c79f09dede466d88"),
    5: (3473, "afe9214c1ca086ad70ce0b0da12eb7db147739cc2b12c3bfebde0d1fb23709b2"),
}

EXPECTED_INNER_COUNTS_AND_HASHES = {
    (1, 1): (2604, "b49f605d08d3cd62988ec2a38a78cc4064978c3876bf0f61bf730c3214380d52"),
    (1, 2): (2604, "d7d25c1c2326ce824ea36af51571dcbbbd301219bc2b5a1f0053ea4606bc1d83"),
    (1, 3): (2604, "18506773a0c9898b4c37b7e398f579457fa3ab79a19d5e4567cc180c09a8c4c8"),
    (1, 4): (2604, "97ff6eef47db2b831c9fc0bf9f19b90523d550d41263ddbee9a21aeecc7c2a8c"),
    (2, 1): (2604, "d720cde9da45a2aa0e8cef3c83861f41d5d6e558fd51716ccc1e1298057f55c2"),
    (2, 2): (2605, "db349036948ed5c02de156e8ee9dbd8117c43604f399e8f081baf0da5b6b216e"),
    (2, 3): (2605, "9aafe6928bfa051c6c0e1f5fd04ab7d9d63b6707d8c6914c55d2ddfb6b3bc242"),
    (2, 4): (2605, "77b15a685a316f63bb108e56c6d5ff3121e5b9f51a2dee5d209a6ff6d6fb2357"),
    (3, 1): (2604, "accb705cdb4c36dcb66794abec00ac59f5492aebd7c5b368eab206cd87ebd58a"),
    (3, 2): (2605, "2b37bd27f560dc25f16c5989cfcde21e92a281f8199f6659d8829d7c20fc070d"),
    (3, 3): (2605, "944f64e893cecc303056d44fecdc5f880ddfecc60a4c460c8c9725edf6867f60"),
    (3, 4): (2605, "7307d6e08ca20ac29aa85581e7c414e669e8c103f0ee595c1388bb77a9364dd9"),
    (4, 1): (2604, "8cd714a7be5e9353a9375a1db1ee0aee6ab1a6badb54fac811a86cde9bcc5b38"),
    (4, 2): (2605, "0a9fd85ec6561d91eab124635ab64536dcdea354254c52e82f8c07688c993f5e"),
    (4, 3): (2605, "80298ccb447b493816ff65100ac40fa9217b40b0b9da023e31c81de601355b1e"),
    (4, 4): (2605, "ce6b8584f187c4f8e412b4a7b8e4f96cbb7e51c6dd8e58f65643bdc4972246b9"),
    (5, 1): (2604, "6774ab3d06bbf4e097b28d72afd913abe352d6b0408a52cfcc9a1b6f1702a14c"),
    (5, 2): (2605, "798e2bc283b36b0c5c7c6c8663f0ef728c10a99a58b91225be70c80db6f685f9"),
    (5, 3): (2605, "af21c1a30be2a8852c97e5648df50e66bfb2ecd212db9ae0b88ea64fb8e44d9f"),
    (5, 4): (2605, "ab84cef9649aca45d7409dbe22517d19be062f29d50d43a129c18f6a4dd8a490"),
}


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace(
        "+00:00", "Z"
    )


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def locate_root() -> Path:
    root = Path(__file__).resolve().parents[1]
    if not (root / "08_code" / "raman_preprocessing.py").exists():
        raise FileNotFoundError(f"Project root could not be resolved from {__file__}")
    return root


def json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [json_safe(item) for item in value]
    if isinstance(value, Path):
        return value.as_posix()
    if isinstance(value, (np.integer, np.floating, np.bool_)):
        value = value.item()
    if isinstance(value, float) and not np.isfinite(value):
        raise ValueError("Non-finite value cannot be serialized to the audit.")
    return value


def atomic_write_text(path: Path, text: str) -> None:
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        newline="\n",
        prefix=path.name + ".",
        suffix=".tmp",
        dir=path.parent,
        delete=False,
    ) as handle:
        temporary = Path(handle.name)
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())
    try:
        if temporary.read_text(encoding="utf-8") != text:
            raise RuntimeError(f"Staged output verification failed: {path}")
        os.replace(temporary, path)
        if path.read_text(encoding="utf-8") != text:
            raise RuntimeError(f"Published output verification failed: {path}")
    finally:
        if temporary.exists():
            temporary.unlink()


def atomic_write_json(path: Path, document: dict[str, Any]) -> None:
    safe = json_safe(document)
    text = json.dumps(safe, indent=2, sort_keys=True, allow_nan=False) + "\n"
    atomic_write_text(path, text)
    reloaded = json.loads(path.read_text(encoding="utf-8"))
    if reloaded != safe:
        path.unlink()
        raise RuntimeError(f"Reloaded JSON differs from memory: {path}")


class Recorder:
    def __init__(self) -> None:
        self.checks: list[dict[str, Any]] = []

    def add(
        self,
        category: str,
        check: str,
        expected: Any,
        observed: Any,
        passed: bool,
        details: str = "",
    ) -> None:
        self.checks.append(
            json_safe(
                {
                    "category": category,
                    "check": check,
                    "expected": expected,
                    "observed": observed,
                    "status": "PASS" if passed else "FAIL",
                    "details": details,
                }
            )
        )

    @property
    def passed(self) -> bool:
        return bool(self.checks) and all(row["status"] == "PASS" for row in self.checks)


def snapshot(root: Path, relative_paths: Iterable[str]) -> dict[str, str]:
    return {path: sha256(root / path) for path in relative_paths}


def assert_expected_inputs(root: Path, recorder: Recorder) -> dict[str, str]:
    observed = snapshot(root, EXPECTED_HASHES)
    for path, expected in EXPECTED_HASHES.items():
        actual = observed[path]
        recorder.add(
            "frozen provenance",
            f"SHA-256 {path}",
            expected,
            actual,
            actual == expected,
        )
    return observed


def arrays_close(left: np.ndarray, right: np.ndarray) -> tuple[bool, float | None]:
    left_array = np.asarray(left, dtype=np.float64)
    right_array = np.asarray(right, dtype=np.float64)
    if left_array.shape != right_array.shape:
        return False, None
    difference = float(np.max(np.abs(left_array - right_array))) if left_array.size else 0.0
    return bool(
        np.allclose(
            left_array,
            right_array,
            rtol=RELATIVE_TOLERANCE,
            atol=ABSOLUTE_TOLERANCE,
            equal_nan=False,
        )
    ), difference


def records_to_arrays(
    records: Sequence[tuple[str, int, int]],
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    return (
        np.asarray([record[0] for record in records], dtype=str),
        np.asarray([record[1] for record in records], dtype=np.int64),
        np.asarray([record[2] for record in records], dtype=np.int64),
    )


def expect_membership_rejection(
    membership: ExactSpectrumMembership,
    records: Sequence[tuple[str, int, int]],
) -> str:
    spectrum_ids, source_rows, patient_ids = records_to_arrays(records)
    try:
        membership.validate_received(
            spectrum_ids, source_rows, patient_ids, len(records)
        )
    except PhaseBMembershipError as exc:
        return exc.code
    raise AssertionError("Unauthorized membership was accepted.")


def find_same_patient_key(
    keys: Iterable[tuple[str, int, int]], patient_id: int
) -> tuple[str, int, int]:
    for key in sorted(keys):
        if key[2] == patient_id:
            return key
    raise AssertionError(f"No prohibited key found for patient {patient_id}.")


def exercise_membership_contract(
    membership: ExactSpectrumMembership,
    preprocessor: PhaseBCompatibleRamanPreprocessor,
    model: PhaseBCompatibleRamanRegressor,
    *,
    include_outer_test_negative: bool,
) -> dict[str, Any]:
    authorized = sorted(membership.authorized_keys)
    prohibited_primary = sorted(
        membership.inner_validation_keys
        if membership.fit_stage == "INNER_TRAIN"
        else membership.outer_test_keys
    )
    if not prohibited_primary:
        raise AssertionError("A prohibited comparison set is required.")

    validators = {
        "membership_contract": membership.validate_received,
        "preprocessing_adapter": preprocessor.validate_fit_membership,
        "model_adapter": model.validate_fit_membership,
    }

    def validate_acceptance(records: Sequence[tuple[str, int, int]]) -> bool:
        arrays = records_to_arrays(records)
        for validator in validators.values():
            validator(*arrays, len(records))
        return True

    def validate_rejection(
        records: Sequence[tuple[str, int, int]], expected_code: str
    ) -> dict[str, Any]:
        arrays = records_to_arrays(records)
        observed: dict[str, str] = {}
        for name, validator in validators.items():
            try:
                validator(*arrays, len(records))
            except PhaseBMembershipError as exc:
                observed[name] = exc.code
            else:
                observed[name] = "ACCEPTED"
        return {
            "expected_code": expected_code,
            "observed_codes": observed,
            "status": (
                "PASS"
                if all(code == expected_code for code in observed.values())
                else "FAIL"
            ),
        }

    validate_acceptance(authorized)
    reversed_records = list(reversed(authorized))
    validate_acceptance(reversed_records)

    first_authorized = authorized[0]
    first_prohibited = prohibited_primary[0]
    same_patient_prohibited = find_same_patient_key(
        prohibited_primary, first_authorized[2]
    )
    cases: dict[str, tuple[list[tuple[str, int, int]], str]] = {
        "missing": (authorized[1:], "PHASE_B_MEMBERSHIP_MISMATCH"),
        "extra": (
            authorized + [first_prohibited],
            "PHASE_B_MEMBERSHIP_MISMATCH",
        ),
        "same_count_substitution": (
            authorized[1:] + [first_prohibited],
            "PHASE_B_MEMBERSHIP_MISMATCH",
        ),
        "same_patient_substitution": (
            authorized[1:] + [same_patient_prohibited],
            "PHASE_B_MEMBERSHIP_MISMATCH",
        ),
        "duplicate": (
            [authorized[0], authorized[0]] + authorized[2:],
            "DUPLICATE_SPECTRUM_IDENTITIES",
        ),
        "fake_patient": (
            [(first_authorized[0], first_authorized[1], 999999)] + authorized[1:],
            "PHASE_B_MEMBERSHIP_MISMATCH",
        ),
        "fake_source_row": (
            [(first_authorized[0], 999999, first_authorized[2])] + authorized[1:],
            "PHASE_B_MEMBERSHIP_MISMATCH",
        ),
    }
    if include_outer_test_negative:
        outer_test = sorted(membership.outer_test_keys)
        cases["outer_test_insertion"] = (
            authorized[1:] + [outer_test[0]],
            "PHASE_B_MEMBERSHIP_MISMATCH",
        )
    rejection_results = {
        name: validate_rejection(records, expected_code)
        for name, (records, expected_code) in cases.items()
    }

    one_record = authorized[:1]
    one_ids, one_rows, one_patients = records_to_arrays(one_record)
    try:
        preprocessor.fit(
            np.zeros((1, 940), dtype=np.float64),
            one_ids,
            one_rows,
            one_patients,
        )
    except PhaseBMembershipError as exc:
        preprocessing_fit_rejection = exc.code
    else:
        preprocessing_fit_rejection = "ACCEPTED"

    class _TargetMustNotBeConsumed:
        consumed = False

        def __array__(self, *args: Any, **kwargs: Any) -> np.ndarray:
            self.consumed = True
            raise AssertionError("Unauthorized model target was consumed.")

    target_sentinel = _TargetMustNotBeConsumed()
    try:
        model.fit(
            np.zeros((1, 940), dtype=np.float64),
            one_ids,
            one_rows,
            one_patients,
            None,
            target_sentinel,
        )
    except PhaseBMembershipError as exc:
        model_fit_rejection = exc.code
    else:
        model_fit_rejection = "ACCEPTED"

    all_passed = (
        all(row["status"] == "PASS" for row in rejection_results.values())
        and preprocessing_fit_rejection == "PHASE_B_MEMBERSHIP_MISMATCH"
        and model_fit_rejection == "PHASE_B_MEMBERSHIP_MISMATCH"
        and not target_sentinel.consumed
    )
    results = {
        "exact_set_accepted": True,
        "reversed_exact_set_accepted": True,
        "rejection_cases": rejection_results,
        "preprocessing_fit_path_rejection_code": preprocessing_fit_rejection,
        "model_fit_path_rejection_code": model_fit_rejection,
        "model_target_consumed_before_rejection": target_sentinel.consumed,
        "status": "PASS" if all_passed else "FAIL",
    }
    return results


def validate_phase_b_membership(
    root: Path,
    axis: np.ndarray,
    dummy_configuration: dict[str, Any],
    recorder: Recorder,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], bool]:
    outer_results: list[dict[str, Any]] = []
    inner_results: list[dict[str, Any]] = []
    all_rejections_passed = True

    for outer_fold in range(1, 6):
        preprocessor = PhaseBCompatibleRamanPreprocessor(
            "PP00_RAW_MC",
            axis,
            "OUTER_DEVELOPMENT_REFIT",
            outer_fold,
            None,
            root,
        )
        model = PhaseBCompatibleRamanRegressor(
            dummy_configuration,
            "OUTER_DEVELOPMENT_REFIT",
            outer_fold,
            None,
            root,
        )
        membership = preprocessor.membership
        if model.membership_identity_hash != membership.authorized_identity_hash:
            raise AssertionError("Preprocessing/model membership derivations differ.")
        expected_count, expected_hash = EXPECTED_OUTER_COUNTS_AND_HASHES[outer_fold]
        contract_tests = exercise_membership_contract(
            membership,
            preprocessor,
            model,
            include_outer_test_negative=False,
        )
        if outer_fold == 1:
            raw_spectra = np.load(
                root / "01_raw_extracted" / "spectra.npy",
                mmap_mode="r",
                allow_pickle=False,
            )
            identity = sorted(membership.authorized_keys)[0]
            raw_row = np.asarray(raw_spectra[[identity[1]]], dtype=np.float64)
            preprocessor._verify_raw_spectrum_rows(
                raw_row, np.asarray([identity[1]], dtype=np.int64)
            )
            try:
                preprocessor._verify_raw_spectrum_rows(
                    raw_row + 1e-9, np.asarray([identity[1]], dtype=np.int64)
                )
            except PhaseBMembershipError as exc:
                raw_substitution_code = exc.code
            else:
                raw_substitution_code = "ACCEPTED"
            contract_tests["raw_source_row_identity_match_accepted"] = True
            contract_tests["raw_feature_substitution_rejection_code"] = (
                raw_substitution_code
            )
            if raw_substitution_code != "FEATURE_IDENTITY_MISMATCH":
                contract_tests["status"] = "FAIL"
        contract_passed = (
            membership.authorized_count == expected_count
            and membership.authorized_identity_hash == expected_hash
            and membership.authorized_patient_count == 35
            and contract_tests["status"] == "PASS"
        )
        all_rejections_passed = all_rejections_passed and contract_passed
        outer_results.append(
            {
                "outer_fold": outer_fold,
                "authorized_spectra": membership.authorized_count,
                "authorized_patients": membership.authorized_patient_count,
                "authorized_identity_hash": membership.authorized_identity_hash,
                "contract_origin": membership.contract_origin,
                "preprocessor_context_accepted": True,
                "model_context_accepted": True,
                "tests": contract_tests,
                "status": "PASS" if contract_passed else "FAIL",
            }
        )

    for outer_fold in range(1, 6):
        for inner_fold in range(1, 5):
            preprocessor = PhaseBCompatibleRamanPreprocessor(
                "PP00_RAW_MC",
                axis,
                "INNER_TRAIN",
                outer_fold,
                inner_fold,
                root,
            )
            model = PhaseBCompatibleRamanRegressor(
                dummy_configuration,
                "INNER_TRAIN",
                outer_fold,
                inner_fold,
                root,
            )
            membership = preprocessor.membership
            if model.membership_identity_hash != membership.authorized_identity_hash:
                raise AssertionError("Preprocessing/model membership derivations differ.")
            expected_count, expected_hash = EXPECTED_INNER_COUNTS_AND_HASHES[
                (outer_fold, inner_fold)
            ]
            contract_tests = exercise_membership_contract(
                membership,
                preprocessor,
                model,
                include_outer_test_negative=True,
            )
            contract_passed = (
                membership.authorized_count == expected_count
                and membership.authorized_identity_hash == expected_hash
                and membership.authorized_patient_count == 35
                and contract_tests["status"] == "PASS"
            )
            all_rejections_passed = all_rejections_passed and contract_passed
            inner_results.append(
                {
                    "outer_fold": outer_fold,
                    "inner_fold": inner_fold,
                    "authorized_spectra": membership.authorized_count,
                    "authorized_patients": membership.authorized_patient_count,
                    "authorized_identity_hash": membership.authorized_identity_hash,
                    "contract_origin": membership.contract_origin,
                    "preprocessor_context_accepted": True,
                    "model_context_accepted": True,
                    "tests": contract_tests,
                    "status": "PASS" if contract_passed else "FAIL",
                }
            )

    recorder.add(
        "membership",
        "outer-development contracts checked",
        5,
        len(outer_results),
        len(outer_results) == 5 and all(row["status"] == "PASS" for row in outer_results),
    )
    recorder.add(
        "membership",
        "inner-training contracts checked",
        20,
        len(inner_results),
        len(inner_results) == 20 and all(row["status"] == "PASS" for row in inner_results),
    )
    recorder.add(
        "membership",
        "unauthorized spectrum and identity remapping rejected",
        True,
        all_rejections_passed,
        all_rejections_passed,
        "Includes missing, extra, same-count substitution, same-patient substitution, duplicate, fake patient, fake source row, inner-validation, and outer-test cases.",
    )
    return outer_results, inner_results, all_rejections_passed


def _observed_exception_code(function: Callable[[], Any]) -> str:
    try:
        function()
    except Exception as exc:
        return str(getattr(exc, "code", type(exc).__name__))
    return "ACCEPTED"


def validate_axis_feature_and_target_bindings(
    root: Path,
    axis: np.ndarray,
    dummy_configuration: dict[str, Any],
    recorder: Recorder,
) -> dict[str, Any]:
    """Exercise production provenance validators without fitting real spectra."""

    wrong_axis = axis.copy()
    wrong_axis[0] = np.nextafter(wrong_axis[0], wrong_axis[1])
    wrong_axis_code = _observed_exception_code(
        lambda: PhaseBCompatibleRamanPreprocessor(
            "PP00_RAW_MC", wrong_axis, "INNER_TRAIN", 1, 1, root
        )
    )

    model = PhaseBCompatibleRamanRegressor(
        dummy_configuration, "INNER_TRAIN", 1, 1, root
    )
    records = sorted(model.membership.authorized_keys)
    ids, source_rows, patient_ids = records_to_arrays(records)
    X = np.zeros((len(records), 940), dtype=np.float64)
    X[:, 0] = np.arange(len(records), dtype=np.float64)
    feature_state_hash = "a" * 64

    def make_feature_binding(
        *,
        fit_stage: str = "INNER_TRAIN",
        outer_fold: int = 1,
        inner_fold: int | None = 1,
        membership_hash: str | None = None,
        feature_matrix: np.ndarray = X,
        state_hash: str = feature_state_hash,
        token: object | None = None,
    ) -> Any:
        membership_value = membership_hash or model.membership_identity_hash
        feature_hash = phase_b_preprocessing_adapter_module._feature_matrix_hash(
            feature_matrix, ids
        )
        seal = phase_b_preprocessing_adapter_module._feature_binding_seal(
            fit_stage=fit_stage,
            outer_fold=outer_fold,
            inner_fold=inner_fold,
            membership_identity_hash=membership_value,
            preprocessing_bound_state_hash=state_hash,
            feature_matrix_hash=feature_hash,
        )
        return phase_b_preprocessing_adapter_module._PhaseBTrainingFeatureBinding(
            fit_stage=fit_stage,
            outer_fold=outer_fold,
            inner_fold=inner_fold,
            membership_identity_hash=membership_value,
            preprocessing_bound_state_hash=state_hash,
            feature_matrix_hash=feature_hash,
            binding_seal_hash=seal,
            _construction_token=(
                phase_b_preprocessing_adapter_module._FEATURE_BINDING_TOKEN
                if token is None
                else token
            ),
        )

    valid_feature_binding = make_feature_binding()
    model.validate_feature_binding(X, ids, valid_feature_binding)
    X[0, 1] = 1.0
    changed_feature_code = _observed_exception_code(
        lambda: model.validate_feature_binding(X, ids, valid_feature_binding)
    )
    X[0, 1] = 0.0
    mispaired_feature_code = _observed_exception_code(
        lambda: model.validate_feature_binding(X[::-1], ids, valid_feature_binding)
    )
    wrong_context_feature_code = _observed_exception_code(
        lambda: model.validate_feature_binding(
            X, ids, make_feature_binding(outer_fold=2)
        )
    )
    wrong_membership_feature_code = _observed_exception_code(
        lambda: model.validate_feature_binding(
            X, ids, make_feature_binding(membership_hash="b" * 64)
        )
    )
    nonminted_feature_code = _observed_exception_code(
        lambda: make_feature_binding(token=object())
    )
    corrupted_feature_binding = make_feature_binding()
    object.__setattr__(
        corrupted_feature_binding, "preprocessing_bound_state_hash", "c" * 64
    )
    corrupted_feature_code = _observed_exception_code(
        lambda: model.validate_feature_binding(X, ids, corrupted_feature_binding)
    )

    target_values = {
        key: 4.0 + (int(key[1]) % 1000) / 1000.0
        for key in model.membership.authorized_keys
    }
    target_source_hashes = tuple(
        sorted(
            {
                "23_run_phase_b_random_spectrum_leakage.py": phase_b_model_adapter_module.EXPECTED_PHASE_B_TARGET_LOADER_SHA256,
                "metadata.csv": phase_b_model_adapter_module.EXPECTED_METADATA_SHA256,
                "outer_spectrum_fold_manifest.csv": phase_b_model_adapter_module.EXPECTED_OUTER_MANIFEST_SHA256,
            }.items()
        )
    )

    def make_target_binding(
        values: dict[tuple[str, int, int], float] = target_values,
        *,
        fit_stage: str = "INNER_TRAIN",
        outer_fold: int = 1,
        inner_fold: int | None = 1,
        membership_hash: str | None = None,
        origin: str = "FROZEN_PHASE_B_DEVELOPMENT_TARGET_LOADER",
        source_hashes: tuple[tuple[str, str], ...] = target_source_hashes,
    ) -> Any:
        return phase_b_model_adapter_module._mint_development_target_binding(
            fit_stage=fit_stage,
            outer_fold=outer_fold,
            inner_fold=inner_fold,
            membership_identity_hash=(
                membership_hash or model.membership_identity_hash
            ),
            target_values=values,
            contract_origin=origin,
            source_hashes=source_hashes,
        )

    valid_target_binding = make_target_binding()
    y_bound = model.validate_target_binding(
        ids, source_rows, patient_ids, valid_target_binding
    )
    expected_y = np.asarray(
        [target_values[key] for key in records], dtype=np.float64
    )
    valid_targets_equal = bool(np.array_equal(y_bound, expected_y))
    reversed_targets = model.validate_target_binding(
        ids[::-1], source_rows[::-1], patient_ids[::-1], valid_target_binding
    )
    reverse_order_preserved = bool(np.array_equal(reversed_targets, expected_y[::-1]))

    corrupted_target_binding = make_target_binding()
    corrupted_records = list(corrupted_target_binding.target_records)
    first_value = corrupted_records[0][3]
    second_value = corrupted_records[1][3]
    corrupted_records[0] = (*corrupted_records[0][:3], second_value)
    corrupted_records[1] = (*corrupted_records[1][:3], first_value)
    object.__setattr__(
        corrupted_target_binding, "target_records", tuple(corrupted_records)
    )
    reordered_target_code = _observed_exception_code(
        lambda: model.validate_target_binding(
            ids, source_rows, patient_ids, corrupted_target_binding
        )
    )

    injected_values = dict(target_values)
    injected_values.pop(records[0])
    outer_test_key = sorted(model.membership.outer_test_keys)[0]
    injected_values[outer_test_key] = 999.0
    injected_outer_test_code = _observed_exception_code(
        lambda: model.validate_target_binding(
            ids,
            source_rows,
            patient_ids,
            make_target_binding(injected_values),
        )
    )
    wrong_context_target_code = _observed_exception_code(
        lambda: model.validate_target_binding(
            ids,
            source_rows,
            patient_ids,
            make_target_binding(outer_fold=2),
        )
    )
    wrong_membership_target_code = _observed_exception_code(
        lambda: model.validate_target_binding(
            ids,
            source_rows,
            patient_ids,
            make_target_binding(membership_hash="d" * 64),
        )
    )
    wrong_origin_target_code = _observed_exception_code(
        lambda: model.validate_target_binding(
            ids,
            source_rows,
            patient_ids,
            make_target_binding(origin="SYNTHETIC_UNGOVERNED_SOURCE"),
        )
    )
    wrong_source_target_code = _observed_exception_code(
        lambda: model.validate_target_binding(
            ids,
            source_rows,
            patient_ids,
            make_target_binding(source_hashes=(("metadata.csv", "0" * 64),)),
        )
    )
    nonminted_target_code = _observed_exception_code(
        lambda: phase_b_model_adapter_module._PhaseBDevelopmentTargetBinding(
            fit_stage="INNER_TRAIN",
            outer_fold=1,
            inner_fold=1,
            membership_identity_hash=model.membership_identity_hash,
            target_records=valid_target_binding.target_records,
            target_identity_value_hash=valid_target_binding.target_identity_value_hash,
            contract_origin="FROZEN_PHASE_B_DEVELOPMENT_TARGET_LOADER",
            source_hashes=target_source_hashes,
            binding_seal_hash=valid_target_binding.binding_seal_hash,
            _construction_token=object(),
        )
    )

    production_fit_parameters = list(
        inspect.signature(PhaseBCompatibleRamanRegressor.fit).parameters
    )
    results = {
        "wrong_raman_axis_rejection_code": wrong_axis_code,
        "feature_binding": {
            "valid_binding_accepted": True,
            "changed_feature_rejection_code": changed_feature_code,
            "mispaired_feature_rejection_code": mispaired_feature_code,
            "wrong_context_rejection_code": wrong_context_feature_code,
            "wrong_membership_rejection_code": wrong_membership_feature_code,
            "corrupted_state_rejection_code": corrupted_feature_code,
            "nonminted_binding_rejection_code": nonminted_feature_code,
        },
        "target_binding": {
            "valid_binding_accepted": valid_targets_equal,
            "received_order_preserved": reverse_order_preserved,
            "reordered_value_identity_rejection_code": reordered_target_code,
            "outer_test_injection_rejection_code": injected_outer_test_code,
            "wrong_context_rejection_code": wrong_context_target_code,
            "wrong_membership_rejection_code": wrong_membership_target_code,
            "wrong_origin_rejection_code": wrong_origin_target_code,
            "wrong_source_hash_rejection_code": wrong_source_target_code,
            "nonminted_binding_rejection_code": nonminted_target_code,
        },
        "production_fit_parameters": production_fit_parameters,
        "free_standing_y_parameter_present": "y_train" in production_fit_parameters,
        "real_targets_loaded": False,
        "numerical_fit_performed": False,
    }
    passed = bool(
        wrong_axis_code == "RAMAN_AXIS_IDENTITY_MISMATCH"
        and changed_feature_code == "FEATURE_BINDING_MISMATCH"
        and mispaired_feature_code == "FEATURE_BINDING_MISMATCH"
        and wrong_context_feature_code == "FEATURE_BINDING_MISMATCH"
        and wrong_membership_feature_code == "FEATURE_BINDING_MISMATCH"
        and corrupted_feature_code == "FEATURE_BINDING_INTEGRITY_MISMATCH"
        and nonminted_feature_code == "UNGOVERNED_FEATURE_BINDING"
        and valid_targets_equal
        and reverse_order_preserved
        and reordered_target_code == "TARGET_BINDING_INTEGRITY_MISMATCH"
        and injected_outer_test_code == "TARGET_BINDING_MISMATCH"
        and wrong_context_target_code == "TARGET_BINDING_MISMATCH"
        and wrong_membership_target_code == "TARGET_BINDING_MISMATCH"
        and wrong_origin_target_code == "TARGET_BINDING_MISMATCH"
        and wrong_source_target_code == "TARGET_BINDING_MISMATCH"
        and nonminted_target_code == "UNGOVERNED_TARGET_BINDING"
        and "y_train" not in production_fit_parameters
    )
    results["status"] = "PASS" if passed else "FAIL"
    recorder.add(
        "fit provenance bindings",
        "frozen axis, transformed features, and development targets are functionally sealed",
        True,
        results,
        passed,
        "All canaries are synthetic; no production fit or real target load occurs.",
    )
    return results


def make_synthetic_spectra(
    n_spectra: int, axis: np.ndarray, seed: int
) -> np.ndarray:
    rng = np.random.default_rng(seed)
    t = 2.0 * (axis - axis.min()) / (axis.max() - axis.min()) - 1.0
    reference = (
        2.4
        + 0.18 * np.sin(7.0 * t)
        + 0.11 * np.cos(13.0 * t)
        + 0.35 * np.exp(-((t + 0.32) / 0.09) ** 2)
        + 0.24 * np.exp(-((t - 0.41) / 0.07) ** 2)
    )
    rows = []
    for index in range(n_spectra):
        multiplicative = 0.82 + 0.36 * (index + 1) / (n_spectra + 1)
        baseline = (
            0.03 * ((index % 5) - 2)
            + 0.015 * ((index % 7) - 3) * t
            + 0.008 * ((index % 3) - 1) * t**2
        )
        noise = rng.normal(0.0, 2.0e-4, size=len(axis))
        rows.append(multiplicative * reference + baseline + noise)
    return np.ascontiguousarray(rows, dtype=np.float64)


def fixture_records(
    stage: str, n_patients: int, repeats: int, prefix: str
) -> tuple[list[tuple[str, int, int]], np.ndarray]:
    records: list[tuple[str, int, int]] = []
    for patient in range(1, n_patients + 1):
        for repeat in range(repeats):
            source_row = len(records)
            records.append(
                (f"{prefix}{source_row + 1:06d}", source_row, patient)
            )
    permutation = np.random.default_rng(20260804 + len(stage)).permutation(len(records))
    shuffled = [records[int(index)] for index in permutation]
    return shuffled, permutation


class _PreprocessingNumericalEquivalenceHarness(
    frozen_preprocessing.RamanPreprocessor
):
    """Validator-only harness for the adapter's exact numerical fit helper."""

    def __init__(self, *args: Any, membership: ExactSpectrumMembership, **kwargs: Any):
        super().__init__(*args, **kwargs)
        if membership.contract_origin != "PHASE_A_NUMERICAL_EQUIVALENCE_FIXTURE":
            raise RuntimeError("Equivalence harness requires a sealed Phase A fixture.")
        self.membership = membership

    def fit(
        self,
        X_train: np.ndarray,
        spectrum_ids: np.ndarray,
        source_rows: np.ndarray,
        patient_ids: np.ndarray,
    ) -> "_PreprocessingNumericalEquivalenceHarness":
        X = self._validate_matrix(X_train)
        ids = self._validate_spectrum_ids(spectrum_ids, X.shape[0])
        patients = self._validate_patient_ids(patient_ids, X.shape[0])
        self.membership.validate_received(ids, source_rows, patients, X.shape[0])
        expected_patients = frozen_preprocessing.FIT_STAGES[self.fit_stage]
        if len(np.unique(patients)) != expected_patients:
            raise RuntimeError("Equivalence fixture violates the frozen Phase A count.")
        phase_b_preprocessing_adapter_module._fit_preprocessing_numerical_state(
            self, X, ids, patients
        )
        return self


class _ModelNumericalEquivalenceHarness(frozen_models.FrozenRamanRegressor):
    """Validator-only harness for the adapter's exact numerical model helper."""

    def __init__(self, *args: Any, membership: ExactSpectrumMembership, **kwargs: Any):
        super().__init__(*args, **kwargs)
        if membership.contract_origin != "PHASE_A_NUMERICAL_EQUIVALENCE_FIXTURE":
            raise RuntimeError("Equivalence harness requires a sealed Phase A fixture.")
        self.membership = membership

    def fit(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray,
        spectrum_ids: np.ndarray,
        source_rows: np.ndarray,
        patient_ids: np.ndarray,
    ) -> "_ModelNumericalEquivalenceHarness":
        X = self._X(X_train)
        ids = self._spectrum_ids(spectrum_ids, len(X))
        patients = self._patient_ids(patient_ids, len(X))
        self.membership.validate_received(ids, source_rows, patients, len(X))
        expected_patients = frozen_models.FIT_COUNTS[self.fit_stage]
        if len(np.unique(patients)) != expected_patients:
            raise RuntimeError("Equivalence fixture violates the frozen Phase A count.")
        y_array = np.asarray(y_train)
        if y_array.ndim != 1:
            raise frozen_models.ModelContractError(
                "y_train must be one-dimensional.", "INVALID_Y_DIMENSION"
            )
        y = np.asarray(y_array, dtype=np.float64)
        if len(y) != len(X) or not np.isfinite(y).all():
            raise frozen_models.ModelContractError(
                "y_train must be finite and match X rows.", "INVALID_Y"
            )
        phase_b_model_adapter_module._fit_model_numerical_state(
            self, X, y, ids, patients
        )
        return self


def validate_preprocessing_equivalence(
    axis: np.ndarray, recorder: Recorder
) -> list[dict[str, Any]]:
    pipeline_ids = (
        "PP00_RAW_MC",
        "PP01_SG15P1_MC",
        "PP02_SG15P1_SNV_MC",
        "PP03_SG15P1_EMSC6_MC",
    )
    stages = (
        ("INNER_TRAIN", 21, 1),
        ("OUTER_DEVELOPMENT_REFIT", 28, None),
    )
    results: list[dict[str, Any]] = []
    all_passed = True

    recorder.add(
        "preprocessing equivalence",
        "transform implementation is inherited unchanged",
        True,
        PhaseBCompatibleRamanPreprocessor.transform
        is frozen_preprocessing.RamanPreprocessor.transform,
        PhaseBCompatibleRamanPreprocessor.transform
        is frozen_preprocessing.RamanPreprocessor.transform,
    )
    shared_helper = (
        "_fit_preprocessing_numerical_state"
        in inspect.getsource(PhaseBCompatibleRamanPreprocessor.fit)
        and "_fit_preprocessing_numerical_state"
        in inspect.getsource(_PreprocessingNumericalEquivalenceHarness.fit)
    )
    recorder.add(
        "preprocessing equivalence",
        "production adapter and validator harness use the same numerical fit helper",
        True,
        shared_helper,
        shared_helper,
    )

    for stage_index, (stage, patient_count, inner_fold) in enumerate(stages):
        records, _ = fixture_records(stage, patient_count, 2, f"EQP{stage_index}")
        ids, source_rows, patient_ids = records_to_arrays(records)
        X = make_synthetic_spectra(len(records), axis, 20260820 + stage_index)
        evaluation = make_synthetic_spectra(13, axis, 20260920 + stage_index)
        fixture = ExactSpectrumMembership._for_phase_a_equivalence_fixture(
            fit_stage=stage,
            outer_fold=1,
            inner_fold=inner_fold,
            records=records,
        )
        for pipeline_id in pipeline_ids:
            frozen = frozen_preprocessing.RamanPreprocessor(
                pipeline_id, axis, stage, 1, inner_fold
            ).fit(X, ids, patient_ids)
            adapter = _PreprocessingNumericalEquivalenceHarness(
                pipeline_id,
                axis,
                stage,
                1,
                inner_fold,
                membership=fixture,
            ).fit(X, ids, source_rows, patient_ids)
            frozen_output, frozen_diagnostics = frozen.transform(
                evaluation, return_diagnostics=True
            )
            state_before = {
                "shared_state_hash": adapter.shared_state_hash,
                "center_vector_hash": frozen_preprocessing._hash_array(
                    adapter.center_vector
                ),
                "emsc_reference_hash": (
                    frozen_preprocessing._hash_array(adapter.emsc_reference)
                    if adapter.emsc_reference is not None
                    else ""
                ),
            }
            adapter_output, adapter_diagnostics = adapter.transform(
                evaluation, return_diagnostics=True
            )
            state_after = {
                "shared_state_hash": adapter.shared_state_hash,
                "center_vector_hash": frozen_preprocessing._hash_array(
                    adapter.center_vector
                ),
                "emsc_reference_hash": (
                    frozen_preprocessing._hash_array(adapter.emsc_reference)
                    if adapter.emsc_reference is not None
                    else ""
                ),
            }
            center_equal, center_max_difference = arrays_close(
                frozen.center_vector, adapter.center_vector
            )
            output_equal, output_max_difference = arrays_close(
                frozen_output, adapter_output
            )
            reference_equal = True
            reference_max_difference = 0.0
            if pipeline_id == "PP03_SG15P1_EMSC6_MC":
                reference_equal, reference_max_difference = arrays_close(
                    frozen.emsc_reference, adapter.emsc_reference
                )

            reversed_records = list(reversed(records))
            reverse_ids, reverse_rows, reverse_patients = records_to_arrays(
                reversed_records
            )
            reverse_fixture = ExactSpectrumMembership._for_phase_a_equivalence_fixture(
                fit_stage=stage,
                outer_fold=1,
                inner_fold=inner_fold,
                records=reversed_records,
            )
            reverse_adapter = _PreprocessingNumericalEquivalenceHarness(
                pipeline_id,
                axis,
                stage,
                1,
                inner_fold,
                membership=reverse_fixture,
            ).fit(
                X[::-1], reverse_ids, reverse_rows, reverse_patients
            )
            reverse_center_equal, _ = arrays_close(
                adapter.center_vector, reverse_adapter.center_vector
            )
            reverse_reference_equal = True
            if pipeline_id == "PP03_SG15P1_EMSC6_MC":
                reverse_reference_equal, _ = arrays_close(
                    adapter.emsc_reference, reverse_adapter.emsc_reference
                )

            passed = (
                center_equal
                and output_equal
                and reference_equal
                and frozen.axis_hash == adapter.axis_hash
                and frozen.training_spectrum_id_hash
                == adapter.training_spectrum_id_hash
                and frozen.training_patient_id_hash == adapter.training_patient_id_hash
                and frozen.center_vector_hash == adapter.center_vector_hash
                and frozen.emsc_reference_hash == adapter.emsc_reference_hash
                and frozen.shared_state_hash == adapter.shared_state_hash
                and frozen.parameters == adapter.parameters
                and frozen_diagnostics == adapter_diagnostics
                and state_before == state_after
                and reverse_center_equal
                and reverse_reference_equal
                and adapter.shared_state_hash == reverse_adapter.shared_state_hash
            )
            all_passed = all_passed and passed
            results.append(
                {
                    "fit_stage": stage,
                    "pipeline_id": pipeline_id,
                    "training_spectra": len(records),
                    "training_patients": patient_count,
                    "center_vector_max_absolute_difference": center_max_difference,
                    "emsc_reference_max_absolute_difference": reference_max_difference,
                    "transformed_output_max_absolute_difference": output_max_difference,
                    "fitted_state_unchanged_by_transform": state_before == state_after,
                    "row_order_invariant": reverse_center_equal
                    and reverse_reference_equal
                    and adapter.shared_state_hash == reverse_adapter.shared_state_hash,
                    "status": "PASS" if passed else "FAIL",
                }
            )

    recorder.add(
        "preprocessing equivalence",
        "all four pipelines checked at both legal Phase A fit stages",
        {"pipelines": 4, "stages": 2, "comparisons": 8},
        {
            "pipelines": len({row["pipeline_id"] for row in results}),
            "stages": len({row["fit_stage"] for row in results}),
            "comparisons": len(results),
        },
        len(results) == 8
        and len({row["pipeline_id"] for row in results}) == 4
        and all_passed,
    )
    return results


def make_model_fixture() -> tuple[
    np.ndarray,
    np.ndarray,
    np.ndarray,
    list[tuple[str, int, int]],
]:
    rng = np.random.default_rng(20260831)
    n_rows = 42
    latent = rng.normal(size=(n_rows, 24))
    loadings = rng.normal(size=(24, 940)) / np.sqrt(24.0)
    X = latent @ loadings + rng.normal(0.0, 0.02, size=(n_rows, 940))
    y = 5.5 + latent[:, :6] @ np.asarray([0.45, -0.3, 0.2, 0.15, -0.1, 0.08])
    y = y + rng.normal(0.0, 0.01, size=n_rows)
    X_predict = rng.normal(size=(11, 24)) @ loadings
    records = [
        (f"EQM{row + 1:06d}", row, (row % 21) + 1) for row in range(n_rows)
    ]
    permutation = rng.permutation(n_rows)
    return (
        np.ascontiguousarray(X[permutation], dtype=np.float64),
        np.asarray(y[permutation], dtype=np.float64),
        np.ascontiguousarray(X_predict, dtype=np.float64),
        [records[int(index)] for index in permutation],
    )


def fit_model_outcome(
    model: Any,
    X: np.ndarray,
    y: np.ndarray,
    ids: np.ndarray,
    rows: np.ndarray,
    patients: np.ndarray,
    X_predict: np.ndarray,
    *,
    adapter: bool,
) -> dict[str, Any]:
    try:
        if adapter:
            model.fit(X, y, ids, rows, patients)
        else:
            model.fit(X, y, ids, patients)
        state_before = model.complete_model_state_hash
        prediction = model.predict(X_predict)
        state_after = model.complete_model_state_hash
        return {
            "outcome": "SUCCESS",
            "prediction": prediction,
            "state_unchanged": state_before == state_after,
            "training_spectrum_id_hash": model.training_spectrum_id_hash,
            "training_patient_id_hash": model.training_patient_id_hash,
            "parameter_hash": model.parameter_hash,
            "scaler_state_hash": model.scaler_state_hash,
            "scaler_parameter_hash": model.scaler_parameter_hash,
            "estimator_state_hash": model.estimator_state_hash,
            "complete_model_state_hash": model.complete_model_state_hash,
            "warning_count": len(model.warning_messages),
            "zero_variance_feature_count": model.zero_variance_feature_count,
            "svr_fit_status": model.svr_fit_status,
        }
    except Exception as exc:
        return {
            "outcome": "FAILURE",
            "exception_type": type(exc).__name__,
            "failure_code": getattr(exc, "code", ""),
            "failure_message": str(exc),
        }


def _numeric_state_close(left: Any, right: Any) -> tuple[bool, float | None]:
    if left is None or right is None:
        return left is right, 0.0 if left is right else None
    try:
        left_array = np.asarray(left, dtype=np.float64)
        right_array = np.asarray(right, dtype=np.float64)
    except (TypeError, ValueError):
        return left == right, 0.0 if left == right else None
    return arrays_close(left_array, right_array)


def model_fitted_state_equivalent(
    frozen: frozen_models.FrozenRamanRegressor,
    adapter: frozen_models.FrozenRamanRegressor,
) -> tuple[bool, float | None]:
    comparisons: list[tuple[bool, float | None]] = []
    if type(frozen.estimator) is not type(adapter.estimator):
        return False, None
    for attribute in frozen._state_attributes():
        if hasattr(frozen.estimator, attribute) != hasattr(adapter.estimator, attribute):
            return False, None
        if hasattr(frozen.estimator, attribute):
            comparisons.append(
                _numeric_state_close(
                    getattr(frozen.estimator, attribute),
                    getattr(adapter.estimator, attribute),
                )
            )
    if (frozen.scaler is None) != (adapter.scaler is None):
        return False, None
    if frozen.scaler is not None:
        for attribute in (
            "mean_",
            "var_",
            "scale_",
            "n_features_in_",
            "n_samples_seen_",
        ):
            if hasattr(frozen.scaler, attribute) != hasattr(adapter.scaler, attribute):
                return False, None
            if hasattr(frozen.scaler, attribute):
                comparisons.append(
                    _numeric_state_close(
                        getattr(frozen.scaler, attribute),
                        getattr(adapter.scaler, attribute),
                    )
                )
    finite_differences = [
        difference for _, difference in comparisons if difference is not None
    ]
    maximum = max(finite_differences, default=0.0)
    return all(passed for passed, _ in comparisons), maximum


class _ForcedConvergenceEstimator:
    def fit(self, X: np.ndarray, y: np.ndarray) -> "_ForcedConvergenceEstimator":
        warnings.warn("forced compatibility convergence warning", ConvergenceWarning)
        return self


def forced_convergence_outcome(function: Callable[..., Any]) -> tuple[str, str]:
    try:
        function(_ForcedConvergenceEstimator(), np.ones((2, 2)), np.ones(2))
    except Exception as exc:
        return type(exc).__name__, getattr(exc, "code", "")
    return "NO_FAILURE", ""


def validate_model_equivalence(
    root: Path,
    model_registry: pd.DataFrame,
    recorder: Recorder,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    X, y, X_predict, records = make_model_fixture()
    ids, source_rows, patient_ids = records_to_arrays(records)
    membership = ExactSpectrumMembership._for_phase_a_equivalence_fixture(
        fit_stage="INNER_TRAIN",
        outer_fold=1,
        inner_fold=1,
        records=records,
    )
    results: list[dict[str, Any]] = []
    all_parity = True

    inherited_methods = {
        name: getattr(PhaseBCompatibleRamanRegressor, name)
        is getattr(frozen_models.FrozenRamanRegressor, name)
        for name in (
            "_X",
            "_patient_ids",
            "_spectrum_ids",
            "_estimator",
            "_fit_with_warning_capture",
            "_state_attributes",
            "_validate_estimator_state",
            "predict",
        )
    }
    recorder.add(
        "model equivalence",
        "partition-independent model methods inherited unchanged",
        True,
        inherited_methods,
        all(inherited_methods.values()),
    )
    shared_helper = (
        "_fit_model_numerical_state"
        in inspect.getsource(PhaseBCompatibleRamanRegressor.fit)
        and "_fit_model_numerical_state"
        in inspect.getsource(_ModelNumericalEquivalenceHarness.fit)
    )
    recorder.add(
        "model equivalence",
        "production adapter and validator harness use the same numerical fit helper",
        True,
        shared_helper,
        shared_helper,
    )

    for row in model_registry.itertuples(index=False):
        configuration = row._asdict()
        frozen = frozen_models.FrozenRamanRegressor(
            configuration, "INNER_TRAIN", 1, 1
        )
        adapter = _ModelNumericalEquivalenceHarness(
            configuration,
            "INNER_TRAIN",
            1,
            1,
            membership=membership,
        )
        frozen_outcome = fit_model_outcome(
            frozen,
            X,
            y,
            ids,
            source_rows,
            patient_ids,
            X_predict,
            adapter=False,
        )
        adapter_outcome = fit_model_outcome(
            adapter,
            X,
            y,
            ids,
            source_rows,
            patient_ids,
            X_predict,
            adapter=True,
        )
        prediction_max_difference: float | None = None
        fitted_state_max_difference: float | None = None
        legacy_state_hashes_equal: bool | None = None
        if frozen_outcome["outcome"] == adapter_outcome["outcome"] == "SUCCESS":
            predictions_equal, prediction_max_difference = arrays_close(
                frozen_outcome.pop("prediction"), adapter_outcome.pop("prediction")
            )
            state_equal, fitted_state_max_difference = model_fitted_state_equivalent(
                frozen, adapter
            )
            legacy_state_hashes_equal = (
                frozen_outcome["estimator_state_hash"]
                == adapter_outcome["estimator_state_hash"]
                and frozen_outcome["complete_model_state_hash"]
                == adapter_outcome["complete_model_state_hash"]
            )
            provenance_keys = (
                "outcome",
                "state_unchanged",
                "training_spectrum_id_hash",
                "training_patient_id_hash",
                "parameter_hash",
                "scaler_state_hash",
                "scaler_parameter_hash",
                "warning_count",
                "zero_variance_feature_count",
                "svr_fit_status",
            )
            parity = (
                predictions_equal
                and state_equal
                and all(
                    frozen_outcome[key] == adapter_outcome[key]
                    for key in provenance_keys
                )
                and frozen_outcome["state_unchanged"]
                and adapter_outcome["state_unchanged"]
            )
        elif frozen_outcome["outcome"] == adapter_outcome["outcome"] == "FAILURE":
            parity = (
                frozen_outcome["exception_type"]
                == adapter_outcome["exception_type"]
                and frozen_outcome["failure_code"] == adapter_outcome["failure_code"]
                and frozen_outcome["failure_message"]
                == adapter_outcome["failure_message"]
            )
        else:
            parity = False
        all_parity = all_parity and parity
        results.append(
            {
                "model_config_id": str(configuration["model_config_id"]),
                "model_family": str(configuration["model_family"]),
                "frozen_outcome": frozen_outcome["outcome"],
                "adapter_outcome": adapter_outcome["outcome"],
                "failure_code": adapter_outcome.get("failure_code", ""),
                "prediction_max_absolute_difference": prediction_max_difference,
                "fitted_state_max_absolute_difference": fitted_state_max_difference,
                "legacy_state_hashes_equal": legacy_state_hashes_equal,
                "state_and_prediction_equivalent": parity,
                "status": "PASS" if parity else "FAIL",
            }
        )

    frozen_warning = forced_convergence_outcome(
        frozen_models.FrozenRamanRegressor._fit_with_warning_capture
    )
    adapter_warning = forced_convergence_outcome(
        PhaseBCompatibleRamanRegressor._fit_with_warning_capture
    )
    warning_policy_preserved = (
        frozen_warning
        == adapter_warning
        == ("ModelConvergenceError", "MODEL_CONVERGENCE_WARNING")
    )
    failure_log = pd.read_csv(
        root / "02_audit" / "model_numerical_failure_log.csv",
        usecols=("audit_scope", "pipeline_id", "model_config_id", "failure_code"),
    )
    known_smoke_failures = failure_log.loc[
        failure_log["audit_scope"].eq("JOINT_SMOKE")
    ]
    all_pipelines = {
        "PP00_RAW_MC",
        "PP01_SG15P1_MC",
        "PP02_SG15P1_SNV_MC",
        "PP03_SG15P1_EMSC6_MC",
    }
    expected_failure_pairs = {
        (pipeline_id, model_id)
        for model_id in (
            "ENET_A01_L01",
            "ENET_A01_L02",
            "ENET_A01_L03",
            "ENET_A02_L01",
            "ENET_A02_L02",
        )
        for pipeline_id in all_pipelines
    }
    expected_failure_pairs.update(
        {
            ("PP01_SG15P1_MC", "ENET_A02_L03"),
            ("PP02_SG15P1_SNV_MC", "ENET_A02_L03"),
            ("PP00_RAW_MC", "ENET_A03_L01"),
            ("PP01_SG15P1_MC", "ENET_A03_L01"),
        }
    )
    observed_failure_pairs = set(
        zip(
            known_smoke_failures["pipeline_id"].astype(str),
            known_smoke_failures["model_config_id"].astype(str),
            strict=True,
        )
    )
    known_failures_confirmed = (
        len(known_smoke_failures) == 24
        and set(known_smoke_failures["failure_code"].astype(str))
        == {"MODEL_CONVERGENCE_WARNING"}
        and observed_failure_pairs == expected_failure_pairs
    )
    warning_summary = {
        "frozen_forced_warning_outcome": frozen_warning,
        "adapter_forced_warning_outcome": adapter_warning,
        "inherited_warning_capture": inherited_methods["_fit_with_warning_capture"],
        "existing_joint_smoke_convergence_failures": int(len(known_smoke_failures)),
        "existing_joint_smoke_failure_identity_set_matches": observed_failure_pairs
        == expected_failure_pairs,
        "known_failures_preserved_by_unchanged_policy": warning_policy_preserved
        and known_failures_confirmed,
    }

    recorder.add(
        "model equivalence",
        "all 33 frozen configurations have outcome and numerical parity",
        33,
        len(results),
        len(results) == 33 and all_parity,
    )
    recorder.add(
        "model equivalence",
        "ConvergenceWarning failure policy preserved",
        True,
        warning_summary,
        warning_policy_preserved and known_failures_confirmed,
    )
    return results, warning_summary


def load_script_23(path: Path) -> Any:
    specification = importlib.util.spec_from_file_location(
        "phase_b_execution_preflight_for_compatibility", path
    )
    if specification is None or specification.loader is None:
        raise RuntimeError("Could not load the existing Phase B preflight module.")
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def expect_target_parser_rejection(
    module: Any,
    metadata_path: Path,
    allowed_keys: set[tuple[str, int, int]],
    allowed_rows: set[int],
) -> str:
    try:
        module._parse_authorized_development_targets(
            metadata_path, allowed_keys, allowed_rows
        )
    except Exception as exc:
        return type(exc).__name__
    raise AssertionError("Invalid target canary was accepted.")


def validate_target_provenance(root: Path, recorder: Recorder) -> dict[str, Any]:
    module = load_script_23(
        root / "08_code" / "23_run_phase_b_random_spectrum_leakage.py"
    )
    results: dict[str, Any] = {}
    with tempfile.TemporaryDirectory() as temporary_directory:
        temporary_root = Path(temporary_directory)

        def write_metadata(name: str, rows: Sequence[str]) -> Path:
            path = temporary_root / name
            path.write_text(
                ",".join(module.METADATA_HEADER) + "\n" + "\n".join(rows) + "\n",
                encoding="utf-8",
                newline="\n",
            )
            return path

        allowed = {("DEV0001", 0, 7)}
        nonnumeric = write_metadata(
            "same_patient_nonnumeric.csv",
            (
                "DEV0001,0,7,1,0,5.5,100,20",
                "TEST0001,1,7,1,0,PROHIBITED_OUTER_TEST_TARGET,100,20",
            ),
        )
        loaded, provenance = module._parse_authorized_development_targets(
            nonnumeric, allowed, {0}
        )
        results["same_patient_nonnumeric_outer_test_skipped"] = (
            set(loaded) == allowed
            and provenance["parser_level_disallowed_row_skip"]
            and not provenance["patient_only_authorization"]
        )

        numeric = write_metadata(
            "same_patient_numeric.csv",
            (
                "DEV0001,0,7,1,0,5.5,100,20",
                "TEST0001,1,7,1,0,99.9,100,20",
            ),
        )
        loaded_numeric, _ = module._parse_authorized_development_targets(
            numeric, allowed, {0}
        )
        results["same_patient_numeric_outer_test_skipped"] = set(
            loaded_numeric
        ) == allowed

        results["missing_authorized_target_rejected"] = bool(
            expect_target_parser_rejection(
                module, numeric, {("DEV0001", 0, 7), ("MISSING", 2, 7)}, {0, 2}
            )
        )
        duplicate = write_metadata(
            "duplicate.csv",
            (
                "DEV0001,0,7,1,0,5.5,100,20",
                "DEV0001,0,7,1,0,5.5,100,20",
            ),
        )
        results["duplicate_target_identity_rejected"] = bool(
            expect_target_parser_rejection(module, duplicate, allowed, {0, 1})
        )
        remapped = write_metadata(
            "remapped.csv",
            ("DEV0001,0,8,1,0,5.5,100,20",),
        )
        results["remapped_patient_rejected"] = bool(
            expect_target_parser_rejection(module, remapped, allowed, {0})
        )
        wrong_outer = temporary_root / "wrong_outer.csv"
        wrong_outer.write_text(
            ",".join(module.OUTER_HEADER)
            + "\nDEV0001,0,7,1,0,5.5,100,20,2,SPECTRUM,patient_id,20260804\n",
            encoding="utf-8",
            newline="\n",
        )
        try:
            module.load_frozen_development_targets(numeric, wrong_outer, 1)
        except Exception as exc:
            results["tampered_manifest_rejected_before_target_parsing"] = (
                "outer manifest hash mismatch" in str(exc).lower()
            )
        else:
            results["tampered_manifest_rejected_before_target_parsing"] = False

    model_source = inspect.getsource(PhaseBCompatibleRamanRegressor.fit)
    preprocessing_source = inspect.getsource(PhaseBCompatibleRamanPreprocessor.fit)
    preprocessing_adapter_source = (
        root / "08_code" / "phase_b_preprocessing_adapter.py"
    ).read_text(encoding="utf-8")
    model_adapter_source = (
        root / "08_code" / "phase_b_model_adapter.py"
    ).read_text(encoding="utf-8")
    adapter_source = preprocessing_adapter_source + model_adapter_source
    results["model_membership_checked_before_target_binding"] = (
        model_source.index("self.validate_fit_membership")
        < model_source.index("self.validate_target_binding")
    )
    results["target_binding_checked_before_estimator_construction"] = (
        model_source.index("self.validate_target_binding")
        < model_source.index("_fit_model_numerical_state")
    )
    results["model_membership_checked_before_estimator_construction"] = (
        model_source.index("self.validate_fit_membership")
        < model_source.index("_fit_model_numerical_state")
    )
    results["preprocessing_membership_checked_before_prior_operations"] = (
        preprocessing_source.index("self.validate_fit_membership")
        < preprocessing_source.index("_fit_preprocessing_numerical_state")
    )
    results["production_adapters_derive_membership_internally"] = (
        "from_frozen_phase_b_manifests" in inspect.getsource(
            PhaseBCompatibleRamanPreprocessor.__init__
        )
        and "from_frozen_phase_b_manifests" in inspect.getsource(
            PhaseBCompatibleRamanRegressor.__init__
        )
    )
    results["patient_only_authorization_api_absent"] = (
        "allowed_patient_ids" not in adapter_source
        and "patient_count_only" not in adapter_source
    )
    results["preprocessing_adapter_has_no_target_or_metadata_access"] = (
        "glucose_mmol_L" not in preprocessing_adapter_source
        and "metadata.csv" not in preprocessing_adapter_source
    )
    results["model_target_access_is_hash_gated_and_loader_bound"] = (
        "load_frozen_development_targets" in model_adapter_source
        and "EXPECTED_PHASE_B_TARGET_LOADER_SHA256" in model_adapter_source
        and "_PhaseBDevelopmentTargetBinding" in model_adapter_source
        and "TARGET_SOURCE_HASH_MISMATCH" in model_adapter_source
        and "y_train"
        not in inspect.signature(PhaseBCompatibleRamanRegressor.fit).parameters
    )
    results["prediction_api_requires_no_reference_target"] = list(
        inspect.signature(PhaseBCompatibleRamanRegressor.predict).parameters
    ) == ["self", "X"]
    results["real_outer_test_glucose_loaded"] = False
    results["real_metadata_glucose_materialized"] = False
    positive_results = {
        key: value
        for key, value in results.items()
        if key
        not in {"real_outer_test_glucose_loaded", "real_metadata_glucose_materialized"}
    }
    passed = (
        all(value is True for value in positive_results.values())
        and results["real_outer_test_glucose_loaded"] is False
        and results["real_metadata_glucose_materialized"] is False
    )
    recorder.add(
        "target provenance",
        "development-only target boundary and outer-test isolation",
        True,
        results,
        passed,
        "Only synthetic target canaries were parsed; real metadata glucose was not read.",
    )
    return results


def validate_preflight_preservation(root: Path, recorder: Recorder) -> dict[str, Any]:
    path = root / PHASE_B_RELATIVE / "phase_b_execution_preflight.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    blocker_codes = [str(row.get("code")) for row in document.get("blockers", [])]
    preserved = {
        "sha256": sha256(path),
        "status": document.get("status"),
        "readiness": document.get("readiness"),
        "blocker_codes": blocker_codes,
        "outer_test_glucose_loaded": document.get("target_provenance", {}).get(
            "outer_test_glucose_loaded"
        ),
    }
    passed = (
        preserved["sha256"]
        == EXPECTED_HASHES[
            "05_modeling/phase_b_random_spectrum_leakage/phase_b_execution_preflight.json"
        ]
        and preserved["status"] == "FAIL"
        and preserved["readiness"] == "REVIEW_REQUIRED"
        and blocker_codes == ["PHASE_B_IMPLEMENTATION_CONTRACT_INCOMPATIBLE"]
        and preserved["outer_test_glucose_loaded"] is False
    )
    recorder.add(
        "audit trail",
        "failed Phase B execution preflight preserved",
        True,
        preserved,
        passed,
    )
    return preserved


def build_audit(root: Path) -> tuple[dict[str, Any], dict[str, str]]:
    recorder = Recorder()
    before = assert_expected_inputs(root, recorder)
    if not recorder.passed:
        raise RuntimeError(
            "Frozen provenance hash gate failed; compatibility testing is prohibited."
        )
    preflight = validate_preflight_preservation(root, recorder)
    if not recorder.passed:
        raise RuntimeError(
            "The preserved failed preflight audit did not match its frozen contract."
        )

    amendment_path = root / SIDECAR_MEMBERS[0]
    preprocessing_adapter_path = root / SIDECAR_MEMBERS[1]
    model_adapter_path = root / SIDECAR_MEMBERS[2]
    validation_script_path = root / SIDECAR_MEMBERS[3]
    for path in (
        amendment_path,
        preprocessing_adapter_path,
        model_adapter_path,
        validation_script_path,
    ):
        if not path.exists() or path.stat().st_size == 0:
            raise FileNotFoundError(f"Required compatibility artifact is missing: {path}")
    if root != _INITIAL_PROJECT_ROOT:
        raise RuntimeError("Validator project root changed after startup.")
    artifact_hashes_initial = dict(_INITIAL_COMPATIBILITY_ARTIFACT_HASHES)
    artifact_hashes_before_tests = {
        relative: sha256(root / relative)
        for relative in _COMPATIBILITY_SOURCE_RELATIVES
    }
    if artifact_hashes_before_tests != artifact_hashes_initial:
        raise RuntimeError(
            "A compatibility source changed between startup and compatibility testing."
        )

    axis = np.load(root / "01_raw_extracted" / "raman_axis.npy", allow_pickle=False)
    if (
        axis.shape != (940,)
        or not np.isfinite(axis).all()
        or not np.all(np.diff(axis) > 0)
    ):
        raise ValueError("Frozen Raman axis is structurally invalid.")
    axis = np.asarray(axis, dtype=np.float64)

    preprocessing_registry = pd.read_csv(
        root / "02_audit" / "preprocessing_candidate_registry.csv"
    )
    model_registry = pd.read_csv(root / "02_audit" / "model_candidate_registry.csv")
    joint_registry = pd.read_csv(
        root / "02_audit" / "joint_preprocessing_model_registry.csv"
    )
    pipeline_ids = set(preprocessing_registry["pipeline_id"].astype(str))
    expected_pipeline_ids = {
        "PP00_RAW_MC",
        "PP01_SG15P1_MC",
        "PP02_SG15P1_SNV_MC",
        "PP03_SG15P1_EMSC6_MC",
    }
    registry_ok = (
        len(preprocessing_registry) == 4
        and pipeline_ids == expected_pipeline_ids
        and len(model_registry) == 33
        and model_registry["model_config_id"].is_unique
        and len(joint_registry) == 129
        and joint_registry["joint_candidate_id"].is_unique
    )
    recorder.add(
        "registries",
        "frozen candidate registries remain 4 pipelines, 33 models, and 129 joint candidates",
        {"pipelines": 4, "models": 33, "joint_candidates": 129},
        {
            "pipelines": len(preprocessing_registry),
            "models": len(model_registry),
            "joint_candidates": len(joint_registry),
        },
        registry_ok,
    )
    if not registry_ok:
        raise RuntimeError("Frozen candidate registry structure is invalid.")
    dummy_configuration = model_registry.loc[
        model_registry["model_config_id"].eq("DUMMY_MEAN")
    ].iloc[0].to_dict()

    outer_memberships, inner_memberships, unauthorized_rejection = (
        validate_phase_b_membership(root, axis, dummy_configuration, recorder)
    )
    binding_canaries = validate_axis_feature_and_target_bindings(
        root, axis, dummy_configuration, recorder
    )
    preprocessing_equivalence = validate_preprocessing_equivalence(axis, recorder)
    model_equivalence, warning_summary = validate_model_equivalence(
        root, model_registry, recorder
    )
    target_provenance = validate_target_provenance(root, recorder)
    target_provenance["sealed_target_binding_enforced"] = bool(
        binding_canaries["target_binding"]["valid_binding_accepted"]
        and binding_canaries["target_binding"][
            "outer_test_injection_rejection_code"
        ]
        == "TARGET_BINDING_MISMATCH"
        and not binding_canaries["free_standing_y_parameter_present"]
    )
    preprocessing_adapter_source = (
        root / "08_code" / "phase_b_preprocessing_adapter.py"
    ).read_text(encoding="utf-8")
    model_adapter_source = (
        root / "08_code" / "phase_b_model_adapter.py"
    ).read_text(encoding="utf-8")
    bound_state_provenance = {
        "preprocessing_membership_bound_state_present": (
            "phase_b_bound_shared_state_hash" in preprocessing_adapter_source
            and "membership_identity_hash" in preprocessing_adapter_source
            and "EXPECTED_SPECTRA_SHA256" in preprocessing_adapter_source
        ),
        "model_membership_bound_state_present": (
            "phase_b_bound_model_state_hash" in model_adapter_source
            and "membership_identity_hash" in model_adapter_source
            and "feature_matrix_hash" in model_adapter_source
        ),
        "raw_X_source_row_binding_required": (
            "_verify_raw_spectrum_rows" in preprocessing_adapter_source
            and "FEATURE_IDENTITY_MISMATCH" in preprocessing_adapter_source
        ),
        "preprocessing_feature_binding_required_by_model": (
            "_PhaseBTrainingFeatureBinding" in model_adapter_source
            and "MISSING_FEATURE_BINDING" in model_adapter_source
        ),
        "sealed_target_binding_required_by_model": (
            "_PhaseBDevelopmentTargetBinding" in model_adapter_source
            and "MISSING_TARGET_BINDING" in model_adapter_source
            and "y_train" not in inspect.signature(
                PhaseBCompatibleRamanRegressor.fit
            ).parameters
        ),
    }
    recorder.add(
        "state provenance",
        "exact membership and feature identity are sealed beside legacy numerical state",
        True,
        bound_state_provenance,
        all(bound_state_provenance.values()),
    )

    effective_pools = threadpool_info()
    thread_environment = {name: os.environ.get(name) for name in THREAD_VARIABLES}
    threading_ok = all(value == "1" for value in thread_environment.values()) and all(
        int(pool.get("num_threads", 1)) == 1 for pool in effective_pools
    )
    recorder.add(
        "execution controls",
        "numerical compatibility tests constrained to one thread",
        True,
        {
            "environment": thread_environment,
            "effective_threadpools": effective_pools,
        },
        threading_ok,
    )

    after = snapshot(root, EXPECTED_HASHES)
    immutable = before == after and all(
        after[path] == expected for path, expected in EXPECTED_HASHES.items()
    )
    phase_a_module_modified = {
        "preprocessing": not (
            before["08_code/raman_preprocessing.py"]
            == after["08_code/raman_preprocessing.py"]
            == EXPECTED_HASHES["08_code/raman_preprocessing.py"]
        ),
        "model": not (
            before["08_code/raman_models.py"]
            == after["08_code/raman_models.py"]
            == EXPECTED_HASHES["08_code/raman_models.py"]
        ),
    }
    recorder.add(
        "immutability",
        "Phase A modules and frozen Phase B artifacts unchanged",
        True,
        immutable,
        immutable,
    )

    artifact_hashes_after_tests = {
        relative: sha256(root / relative)
        for relative in _COMPATIBILITY_SOURCE_RELATIVES
    }
    artifact_sources_unchanged = (
        artifact_hashes_initial
        == artifact_hashes_before_tests
        == artifact_hashes_after_tests
    )
    recorder.add(
        "compatibility source provenance",
        "amendment, adapters, and validator unchanged from pre-import snapshot",
        True,
        {
            "initial": artifact_hashes_initial,
            "before_tests": artifact_hashes_before_tests,
            "after_tests": artifact_hashes_after_tests,
        },
        artifact_sources_unchanged,
    )
    artifact_hashes = dict(artifact_hashes_initial)
    status = "PASS" if recorder.passed else "FAIL"
    audit = {
        "audit_version": AUDIT_VERSION,
        "created_at_utc": utc_now(),
        "required_label": REQUIRED_LABEL,
        "status": status,
        "scope": {
            "purpose": "Resolve only the Phase A 21/28-patient implementation-contract incompatibility for Phase B through separately governed exact-spectrum adapters.",
            "phase_b_execution_engine_updated": False,
            "phase_b_outer_folds_run": False,
            "phase_b_candidate_selection_performed": False,
            "phase_b_performance_calculated": False,
            "outer_test_glucose_loaded": False,
            "validation_optimism_gap_calculated": False,
            "real_phase_b_spectra_fitted": False,
            "real_phase_b_raw_rows_read_for_identity_canary": 1,
            "real_phase_b_spectra_used_for_numerical_equivalence": False,
            "synthetic_model_fits_for_compatibility_only": True,
            "predictions_generated_only_for_synthetic_numerical_equivalence": True,
            "prediction_or_transformed_arrays_saved": False,
        },
        "compatibility_problem": {
            "blocker": "PHASE_B_IMPLEMENTATION_CONTRACT_INCOMPATIBLE",
            "frozen_phase_a_contract": {
                "INNER_TRAIN_unique_patients": 21,
                "OUTER_DEVELOPMENT_REFIT_unique_patients": 28,
            },
            "phase_b_structural_patient_count": 35,
            "change_authorized": "Replace only partition-membership validation with exact frozen spectrum membership.",
            "numerical_operations_changed": False,
        },
        "tolerances": {
            "absolute": ABSOLUTE_TOLERANCE,
            "relative": RELATIVE_TOLERANCE,
            "comparison": "numpy.allclose(equal_nan=False) for predictions and numerical fitted state, plus exact nonnumerical provenance and scaler-parameter hashes; legacy estimator-state hashes are recorded as informational diagnostics",
        },
        "frozen_provenance": {
            "before": before,
            "after": after,
            "unchanged": immutable,
            "phase_a_module_modified": phase_a_module_modified,
            "failed_execution_preflight": preflight,
        },
        "compatibility_artifact_hashes": artifact_hashes,
        "membership_contract": {
            "identity_key": ["spectrum_id", "source_row", "patient_id"],
            "authorization_rule": "Exact set equality; patient count is diagnostic only.",
            "identity_hash_convention": "SHA-256 of lexically sorted, newline-joined spectrum_id|source_row|patient_id records with no trailing newline.",
            "outer_development_contracts_checked": len(outer_memberships),
            "inner_training_contracts_checked": len(inner_memberships),
            "unauthorized_spectrum_rejection_passed": unauthorized_rejection,
            "outer_contracts": outer_memberships,
            "inner_contracts": inner_memberships,
        },
        "numerical_equivalence": {
            "preprocessing_pipelines_checked": len(
                {row["pipeline_id"] for row in preprocessing_equivalence}
            ),
            "preprocessing_stage_pipeline_comparisons": preprocessing_equivalence,
            "model_configurations_checked": len(model_equivalence),
            "model_configuration_results": model_equivalence,
            "known_model_failures_preserved": warning_summary[
                "known_failures_preserved_by_unchanged_policy"
            ],
            "convergence_warning_policy": warning_summary,
        },
        "target_provenance_tests": target_provenance,
        "fit_provenance_binding_tests": binding_canaries,
        "bound_state_provenance": bound_state_provenance,
        "thread_policy": {
            "environment": thread_environment,
            "effective_threadpools": effective_pools,
            "threadpool_limit": 1,
            "multiprocessing": False,
            "candidate_concurrency": False,
        },
        "software_versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": scipy.__version__,
            "scikit_learn": sklearn.__version__,
        },
        "sidecar": {
            "path": SIDECAR_RELATIVE.as_posix(),
            "path_convention": "Project-root-relative POSIX paths",
            "members": list(SIDECAR_MEMBERS),
            "audit_self_hash": "Recorded externally in the sidecar after final audit serialization.",
        },
        "checks": recorder.checks,
        "check_summary": {
            "total": len(recorder.checks),
            "passed": sum(row["status"] == "PASS" for row in recorder.checks),
            "failed": sum(row["status"] == "FAIL" for row in recorder.checks),
        },
    }
    return json_safe(audit), artifact_hashes


def publish_compatibility_outputs(
    root: Path, audit: dict[str, Any]
) -> dict[str, str]:
    """Stage, cross-validate, publish, and revalidate both governed outputs."""

    audit_path = root / AUDIT_RELATIVE
    sidecar_path = root / SIDECAR_RELATIVE
    if audit_path.exists() or sidecar_path.exists():
        raise FileExistsError("Compatibility outputs already exist; overwrite is prohibited.")
    audit_text = (
        json.dumps(json_safe(audit), indent=2, sort_keys=True, allow_nan=False) + "\n"
    )
    audit_digest = hashlib.sha256(audit_text.encode("utf-8")).hexdigest()
    hashes = {member: sha256(root / member) for member in SIDECAR_MEMBERS[:-1]}
    hashes[SIDECAR_MEMBERS[-1]] = audit_digest
    embedded_hashes = audit["compatibility_artifact_hashes"]
    if any(
        hashes[member] != embedded_hashes[member]
        for member in SIDECAR_MEMBERS[:-1]
    ):
        raise RuntimeError(
            "A compatibility source changed after its hash was embedded in the audit."
        )
    sidecar_text = "\n".join(
        f"{hashes[member]}  {member}" for member in SIDECAR_MEMBERS
    ) + "\n"

    audit_path.parent.mkdir(parents=True, exist_ok=True)
    sidecar_path.parent.mkdir(parents=True, exist_ok=True)
    staged_paths: list[Path] = []
    published_paths: list[Path] = []
    try:
        for target, content in (
            (audit_path, audit_text),
            (sidecar_path, sidecar_text),
        ):
            descriptor, name = tempfile.mkstemp(
                prefix=target.name + ".", suffix=".tmp", dir=target.parent
            )
            staged = Path(name)
            staged_paths.append(staged)
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            if staged.read_text(encoding="utf-8") != content:
                raise RuntimeError(f"Staged output differs from memory: {target}")

        staged_audit = json.loads(staged_paths[0].read_text(encoding="utf-8"))
        if staged_audit != json_safe(audit):
            raise RuntimeError("Staged audit JSON differs from the in-memory audit.")
        staged_sidecar: dict[str, str] = {}
        for line in staged_paths[1].read_text(encoding="utf-8").splitlines():
            digest, member = line.split("  ", 1)
            staged_sidecar[member] = digest
        if staged_sidecar != hashes:
            raise RuntimeError("Staged compatibility sidecar is invalid.")
        if any(
            sha256(root / path) != expected
            for path, expected in EXPECTED_HASHES.items()
        ):
            raise RuntimeError("A frozen input changed before output publication.")

        os.replace(staged_paths[0], audit_path)
        published_paths.append(audit_path)
        os.replace(staged_paths[1], sidecar_path)
        published_paths.append(sidecar_path)

        if json.loads(audit_path.read_text(encoding="utf-8")) != json_safe(audit):
            raise RuntimeError("Published compatibility audit failed reload validation.")
        parsed: dict[str, str] = {}
        for line in sidecar_path.read_text(encoding="utf-8").splitlines():
            digest, member = line.split("  ", 1)
            parsed[member] = digest
        if parsed != hashes:
            raise RuntimeError("Published compatibility sidecar failed reload validation.")
        if any(sha256(root / member) != digest for member, digest in parsed.items()):
            raise RuntimeError("Published sidecar hash does not match a governed member.")
        if any(
            sha256(root / path) != expected
            for path, expected in EXPECTED_HASHES.items()
        ):
            raise RuntimeError("A frozen input changed during output publication.")
        return hashes
    except Exception:
        for path in reversed(published_paths):
            if path.exists():
                path.unlink()
        raise
    finally:
        for path in staged_paths:
            if path.exists():
                path.unlink()


def print_summary(audit: dict[str, Any], hashes: dict[str, str]) -> None:
    print("PHASE B IMPLEMENTATION COMPATIBILITY")
    print()
    print(f"Status: {audit['status']}")
    print()
    print("Phase A preprocessing module modified:")
    print(audit["frozen_provenance"]["phase_a_module_modified"]["preprocessing"])
    print()
    print("Phase A model module modified:")
    print(audit["frozen_provenance"]["phase_a_module_modified"]["model"])
    print()
    print("Preprocessing pipelines checked:")
    print(audit["numerical_equivalence"]["preprocessing_pipelines_checked"])
    print()
    print("Model configurations checked:")
    print(audit["numerical_equivalence"]["model_configurations_checked"])
    print()
    print("Phase B inner membership contracts checked:")
    print(audit["membership_contract"]["inner_training_contracts_checked"])
    print()
    print("Phase B outer-development contracts checked:")
    print(audit["membership_contract"]["outer_development_contracts_checked"])
    print()
    print("Unauthorized spectrum rejection:")
    print(
        "PASS"
        if audit["membership_contract"]["unauthorized_spectrum_rejection_passed"]
        else "FAIL"
    )
    print()
    print("Outer-test target isolation:")
    target_results = audit["target_provenance_tests"]
    positive_target_results = {
        key: value
        for key, value in target_results.items()
        if key
        not in {"real_outer_test_glucose_loaded", "real_metadata_glucose_materialized"}
    }
    print(
        "PASS"
        if all(value is True for value in positive_target_results.values())
        and target_results["real_outer_test_glucose_loaded"] is False
        and target_results["real_metadata_glucose_materialized"] is False
        else "FAIL"
    )
    print()
    print("Phase B performance calculated:")
    print(audit["scope"]["phase_b_performance_calculated"])
    print()
    print("Validation Optimism Gap calculated:")
    print(audit["scope"]["validation_optimism_gap_calculated"])
    print()
    labels = (
        ("Amendment SHA-256", SIDECAR_MEMBERS[0]),
        ("Preprocessing adapter SHA-256", SIDECAR_MEMBERS[1]),
        ("Model adapter SHA-256", SIDECAR_MEMBERS[2]),
        ("Validation script SHA-256", SIDECAR_MEMBERS[3]),
        ("Compatibility audit SHA-256", SIDECAR_MEMBERS[4]),
    )
    for label, member in labels:
        print(f"{label}:")
        print(hashes[member])
        if member != SIDECAR_MEMBERS[-1]:
            print()


def main() -> int:
    root = locate_root()
    audit_path = root / AUDIT_RELATIVE
    sidecar_path = root / SIDECAR_RELATIVE
    if audit_path.exists() or sidecar_path.exists():
        existing = [str(path) for path in (audit_path, sidecar_path) if path.exists()]
        raise FileExistsError(
            "Refusing to overwrite existing compatibility output(s): "
            + ", ".join(existing)
        )
    with threadpool_limits(limits=1):
        audit, _ = build_audit(root)
    hashes = publish_compatibility_outputs(root, audit)
    print_summary(audit, hashes)
    return 0 if audit["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
