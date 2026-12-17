#!/usr/bin/env python3
"""Freeze the cross-phase comparison protocol without reading metric contents.

This utility hashes governed inputs as opaque bytes, validates only the new
protocol and this source file, and exclusively writes a deterministic two-member
SHA-256 sidecar. It does not parse a metric CSV/JSON, calculate a metric, run a
model, access predictions or glucose references, or create an evaluation script.
"""

from __future__ import annotations

import ast
import hashlib
import os
import re
import stat
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Mapping, Sequence

sys.dont_write_bytecode = True


EXPECTED_PROJECT_ROOT = Path(
    r"C:\Users\admin\Desktop\Study\Raman_Glucose_Project"
)
EXPECTED_PYTHON = Path(
    r"C:\Users\admin\AppData\Local\Programs\Python\Python310\python.exe"
)
PROTOCOL_REL = "02_audit/cross_phase_comparison_protocol.md"
SCRIPT_REL = "08_code/36_freeze_cross_phase_comparison_protocol.py"
SIDECAR_REL = "02_audit/cross_phase_comparison_protocol_hashes.sha256"

EXPECTED_PROTOCOL_SHA256 = (
    "124b8cd8f06b11686073e5f67bce5ee3466863ee3fa6c187fa3a4c9730b737bf"
)

EXPECTED_GOVERNED_INPUT_HASHES = {
    "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_patient_metrics.csv": (
        "5d2cfa4b0e687d97f95658fa5810bc4606aa5e8617fa9808a76e8f6780d1db48"
    ),
    "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_headline_metrics.json": (
        "39c7c46dc8c1f719aa4e71916a3b9577b2a3b61a5f6bc578d450944c26d8e227"
    ),
    "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/phase_b_patient_metrics.csv": (
        "e9f3b628eca6c55270fa021706df25298279542fa529e016c9f03ce6af450abc"
    ),
    "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/phase_b_final_metrics_and_validation_optimism_gap.json": (
        "22900786ab10d963f3ed8d92cf5333a1041803a3b89db1a53a8bfda0838628b8"
    ),
    "05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_patient_metrics.csv": (
        "e43e4732638ac3f2e2398f9989084e03fd68cb9f2dc4bfdac57397f753401617"
    ),
    "05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_final_metrics.json": (
        "7e1c44727c3b4271188965229264abf87f181d7cd2011c4e4c47ab5e730fb32c"
    ),
    "05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_final_evaluation_lock.sha256": (
        "acfb84fdedda92263f20ede095348687d5322b2a0435a3984dc79b034bae1476"
    ),
    "08_code/35_run_phase_c_final_evaluation.py": (
        "4bc5f6a5290d1d4b6101c2956683de3be4cdf286b13ce761cffc2df4ed4cceab"
    ),
}

REQUIRED_PROTOCOL_LITERALS = (
    "Phase A primary cohort: exactly 35 patients.",
    "Phase B primary cohort: exactly 35 patients.",
    "Phase C cohort: exactly 33 patients.",
    "The Phase C and common-33 cohort excludes Patients 18 and 29.",
    "PB-MAE = mean(MAE_p)",
    "PB-RMSE = sqrt(mean(MSE_p))",
    "mean patient bias = mean(Bias_p)",
    "The common-33 analysis is DESCRIPTIVE SENSITIVITY ANALYSIS ONLY.",
    "No new common-33 confidence interval or p-value is authorized.",
    "No new A-C or B-C inferential test is authorized.",
    (
        "The existing frozen Phase A-minus-Phase B Validation Optimism Gap "
        "inference, including its published point estimates and paired 95% "
        "confidence intervals, is preserved and must not be redefined or recomputed."
    ),
    (
        "Intentional random spectrum-level subject-leakage stress test. Not a "
        "valid estimate of unseen-patient generalization."
    ),
    (
        "Approximate original-style patient-specific temporal benchmark; not an "
        "exact reproduction and not an unseen-patient evaluation."
    ),
    (
        "Phase A and Phase B full-cohort results remain governed 35-patient "
        "results; Phase C remains its governed 33-patient result; side-by-side "
        "display is not a direct paired three-way statistical comparison."
    ),
    (
        "The common-33 analysis may access only the frozen Phase A and Phase B "
        "patient-metric files and the frozen Phase C headline output. Original "
        "predictions and glucose references are forbidden."
    ),
    'Do not call an A-C or B-C difference an "optimism gap."',
    (
        "Lower Phase C error must not be interpreted as evidence of unseen-patient "
        "superiority because Phase C is patient-specific and calibration-dependent."
    ),
)

MACHINE_START = "<!-- CROSS_PHASE_MACHINE_CONTRACT_START -->"
MACHINE_END = "<!-- CROSS_PHASE_MACHINE_CONTRACT_END -->"
MACHINE_LINES = (
    "PHASE_A_PRIMARY_COHORT=35_PATIENTS",
    "PHASE_B_PRIMARY_COHORT=35_PATIENTS",
    "PHASE_C_COHORT=33_PATIENTS",
    "COMMON_33_EXCLUDED_PATIENTS=18,29",
    (
        "COMMON_33_PATIENT_IDS=1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,"
        "19,20,21,22,23,24,25,26,27,28,30,31,32,33,34,35"
    ),
    "COMMON_33_PB_MAE=mean(MAE_p)",
    "COMMON_33_PB_RMSE=sqrt(mean(MSE_p))",
    "COMMON_33_MEAN_PATIENT_BIAS=mean(Bias_p)",
    "COMMON_33_ANALYSIS=DESCRIPTIVE_SENSITIVITY_ANALYSIS_ONLY",
    "COMMON_33_NEW_CI_OR_P_VALUE_AUTHORIZED=False",
    "NEW_A_C_OR_B_C_INFERENTIAL_TEST_AUTHORIZED=False",
    (
        "EXISTING_A_MINUS_B_OPTIMISM_GAP_INFERENCE="
        "PRESERVED_NOT_REDEFINED_NOT_RECOMPUTED"
    ),
    (
        "PHASE_B_MANDATORY_LABEL=Intentional random spectrum-level subject-leakage "
        "stress test. Not a valid estimate of unseen-patient generalization."
    ),
    (
        "PHASE_C_MANDATORY_LABEL=Approximate original-style patient-specific "
        "temporal benchmark; not an exact reproduction and not an unseen-patient "
        "evaluation."
    ),
    "ORIGINAL_PREDICTION_ACCESS_AUTHORIZED=False",
    "GLUCOSE_REFERENCE_ACCESS_AUTHORIZED=False",
    (
        "COMMON_33_PROHIBITED=PVALUE|HYPOTHESIS_TEST|BOOTSTRAP_CI|PERMUTATION_TEST|"
        "CORRELATION|R2|MARD|BLAND_ALTMAN|ERROR_GRID|GLUCOSE_RANGE|"
        "POOLED_MEAN_BIAS|ANY_NEW_METRIC"
    ),
    "A_C_OR_B_C_DIFFERENCE_NAME_OPTIMISM_GAP_AUTHORIZED=False",
    "NEW_CROSS_PHASE_METRICS_CALCULATED_DURING_FREEZE=0",
)
EXPECTED_MACHINE_BLOCK = (
    MACHINE_START + "\n" + "\n".join(MACHINE_LINES) + "\n" + MACHINE_END
)

NEW_CROSS_PHASE_METRICS_CALCULATED = 0


class FreezeError(RuntimeError):
    """A fail-closed cross-phase protocol-freeze error."""


@dataclass(frozen=True)
class TreeSnapshot:
    directories: tuple[str, ...]
    files: tuple[tuple[str, int, str], ...]
    canonical_sha256: str


@dataclass(frozen=True)
class PublishedSidecar:
    identity: tuple[int, int]
    expected_bytes: bytes
    sha256: str


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def is_link_or_reparse(path: Path) -> bool:
    try:
        details = path.lstat()
    except OSError as exc:
        raise FreezeError(f"Cannot stat governed path: {path}") from exc
    attributes = int(getattr(details, "st_file_attributes", 0))
    reparse_flag = int(getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))
    return stat.S_ISLNK(details.st_mode) or bool(attributes & reparse_flag)


def validate_relative_path(relative: str) -> PurePosixPath:
    if "\\" in relative:
        raise FreezeError(f"Backslash is forbidden in governed path: {relative}")
    pure = PurePosixPath(relative)
    if pure.is_absolute() or not pure.parts or "." in pure.parts or ".." in pure.parts:
        raise FreezeError(f"Unsafe governed project-relative path: {relative}")
    return pure


def require_safe_directory(path: Path, name: str) -> Path:
    if not path.exists() or is_link_or_reparse(path) or not path.is_dir():
        raise FreezeError(f"Missing or unsafe governed directory: {name}")
    return path


def require_regular_file(root: Path, relative: str) -> Path:
    pure = validate_relative_path(relative)
    current = root
    for part in pure.parts:
        current = current / part
        if not current.exists() or is_link_or_reparse(current):
            raise FreezeError(f"Missing or unsafe governed file: {relative}")
    if not current.is_file():
        raise FreezeError(f"Governed path is not a regular file: {relative}")
    try:
        current.resolve().relative_to(root.resolve())
    except ValueError as exc:
        raise FreezeError(f"Governed file escapes the project root: {relative}") from exc
    return current


def output_path(root: Path) -> Path:
    pure = validate_relative_path(SIDECAR_REL)
    parent = root
    for part in pure.parts[:-1]:
        parent = parent / part
        require_safe_directory(parent, parent.as_posix())
    candidate = parent / pure.name
    try:
        candidate.parent.resolve().relative_to(root.resolve())
    except ValueError as exc:
        raise FreezeError("Sidecar parent escapes the project root.") from exc
    return candidate


def path_lexists(path: Path) -> bool:
    return os.path.lexists(str(path))


def require_output_absent(path: Path) -> None:
    if path_lexists(path):
        raise FreezeError(f"Refusing to overwrite existing sidecar: {path}")


def verify_environment() -> Path:
    invoked_script = Path(os.path.abspath(__file__))
    if path_lexists(invoked_script) and is_link_or_reparse(invoked_script):
        raise FreezeError("Script 36 may not be invoked through a link or reparse point.")
    derived_root = invoked_script.parents[1]
    if os.path.normcase(str(derived_root)) != os.path.normcase(
        str(EXPECTED_PROJECT_ROOT)
    ):
        raise FreezeError("Script 36 is outside the exact governed project root.")
    require_safe_directory(derived_root, "project root")
    expected_script = derived_root / Path(*PurePosixPath(SCRIPT_REL).parts)
    if os.path.normcase(str(invoked_script)) != os.path.normcase(str(expected_script)):
        raise FreezeError("Script 36 is not at its exact governed path.")
    if os.path.normcase(str(Path(sys.executable).resolve())) != os.path.normcase(
        str(EXPECTED_PYTHON.resolve())
    ):
        raise FreezeError("Script 36 is running under the wrong Python interpreter.")
    if sys.version_info[:2] != (3, 10):
        raise FreezeError("Script 36 requires Python 3.10.")
    return derived_root


def snapshot_project(root: Path) -> TreeSnapshot:
    sidecar_relative = SIDECAR_REL
    directories: list[str] = []
    files: list[tuple[str, int, str]] = []
    for current_text, directory_names, file_names in os.walk(
        root, topdown=True, followlinks=False
    ):
        current = Path(current_text)
        if is_link_or_reparse(current):
            raise FreezeError(f"Project snapshot contains unsafe directory: {current}")
        directory_names.sort()
        file_names.sort()
        kept_directories: list[str] = []
        for name in directory_names:
            child = current / name
            if name == ".git" and current == root:
                continue
            if is_link_or_reparse(child) or not child.is_dir():
                raise FreezeError(f"Project snapshot contains unsafe directory: {child}")
            kept_directories.append(name)
            directories.append(child.relative_to(root).as_posix())
        directory_names[:] = kept_directories
        for name in file_names:
            child = current / name
            relative = child.relative_to(root).as_posix()
            if relative == sidecar_relative:
                continue
            if is_link_or_reparse(child) or not child.is_file():
                raise FreezeError(f"Project snapshot contains unsafe file: {child}")
            details = child.stat()
            files.append((relative, int(details.st_size), sha256_file(child)))
    directories_tuple = tuple(sorted(directories))
    files_tuple = tuple(sorted(files))
    digest = hashlib.sha256()
    for relative in directories_tuple:
        digest.update(f"D\0{relative}\n".encode("utf-8"))
    for relative, size, member_hash in files_tuple:
        digest.update(f"F\0{relative}\0{size}\0{member_hash}\n".encode("utf-8"))
    return TreeSnapshot(
        directories=directories_tuple,
        files=files_tuple,
        canonical_sha256=digest.hexdigest(),
    )


def governed_snapshot(root: Path) -> tuple[tuple[str, int, str], ...]:
    relatives = tuple(EXPECTED_GOVERNED_INPUT_HASHES) + (PROTOCOL_REL, SCRIPT_REL)
    if len(relatives) != len(set(relatives)):
        raise FreezeError("Governed snapshot inventory contains duplicates.")
    entries: list[tuple[str, int, str]] = []
    for relative in sorted(relatives):
        path = require_regular_file(root, relative)
        entries.append((relative, int(path.stat().st_size), sha256_file(path)))
    return tuple(entries)


def verify_governed_input_hashes(root: Path) -> None:
    observed = {
        relative: sha256_file(require_regular_file(root, relative))
        for relative in EXPECTED_GOVERNED_INPUT_HASHES
    }
    if observed != EXPECTED_GOVERNED_INPUT_HASHES:
        raise FreezeError("One or more frozen cross-phase input hashes changed.")


def validate_protocol(protocol_path: Path) -> str:
    raw = protocol_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXPECTED_PROTOCOL_SHA256:
        raise FreezeError("Cross-phase protocol raw-byte hash is not the reviewed hash.")
    if not raw.endswith(b"\n") or b"\r" in raw or raw.startswith(b"\xef\xbb\xbf"):
        raise FreezeError("Cross-phase protocol must be canonical UTF-8 with LF endings.")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise FreezeError("Cross-phase protocol is not valid UTF-8.") from exc
    missing = [literal for literal in REQUIRED_PROTOCOL_LITERALS if literal not in text]
    if missing:
        raise FreezeError(f"Cross-phase protocol is missing required literals: {missing}")
    if text.count(MACHINE_START) != 1 or text.count(MACHINE_END) != 1:
        raise FreezeError("Cross-phase protocol machine delimiters are not unique.")
    start = text.index(MACHINE_START)
    end = text.index(MACHINE_END, start) + len(MACHINE_END)
    if text[start:end] != EXPECTED_MACHINE_BLOCK:
        raise FreezeError("Cross-phase machine contract is not exact.")
    return text


def validate_script_source(script_path: Path) -> str:
    raw = script_path.read_bytes()
    try:
        tree = ast.parse(raw, filename=str(script_path))
    except SyntaxError as exc:
        raise FreezeError("Script 36 source does not parse.") from exc
    forbidden_import_roots = {
        "csv",
        "json",
        "numpy",
        "pandas",
        "scipy",
        "sklearn",
        "statistics",
        "subprocess",
        "importlib",
        "pickle",
        "joblib",
    }
    forbidden_call_names = {
        "read_csv",
        "read_json",
        "load",
        "loads",
        "fit",
        "fit_transform",
        "predict",
        "transform",
        "choice",
        "quantile",
        "mean",
        "median",
        "corr",
        "corrcoef",
        "r2_score",
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".", 1)[0] in forbidden_import_roots:
                    raise FreezeError(f"Forbidden freeze import: {alias.name}")
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".", 1)[0] in forbidden_import_roots:
                raise FreezeError(f"Forbidden freeze import: {node.module}")
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Attribute):
                call_name = node.func.attr
            elif isinstance(node.func, ast.Name):
                call_name = node.func.id
            else:
                call_name = ""
            if call_name in forbidden_call_names:
                raise FreezeError(f"Forbidden freeze operation call: {call_name}")
    if NEW_CROSS_PHASE_METRICS_CALCULATED != 0:
        raise FreezeError("Cross-phase metric activity counter is not zero.")
    return hashlib.sha256(raw).hexdigest()


def canonical_sidecar(protocol_hash: str, script_hash: str) -> bytes:
    members = {PROTOCOL_REL: protocol_hash, SCRIPT_REL: script_hash}
    lines = [f"{members[relative]}  {relative}" for relative in sorted(members)]
    return ("\n".join(lines) + "\n").encode("ascii")


def parse_sidecar(raw: bytes) -> dict[str, str]:
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise FreezeError("Cross-phase sidecar is not ASCII.") from exc
    if not text.endswith("\n") or "\r" in text:
        raise FreezeError("Cross-phase sidecar line endings are invalid.")
    entries: dict[str, str] = {}
    previous: str | None = None
    for line in text.splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_.\-/]+)", line)
        if match is None:
            raise FreezeError(f"Malformed cross-phase sidecar line: {line!r}")
        digest, relative = match.groups()
        validate_relative_path(relative)
        if relative in entries or previous is not None and relative <= previous:
            raise FreezeError("Cross-phase sidecar is duplicate or unsorted.")
        entries[relative] = digest
        previous = relative
    if tuple(entries) != tuple(sorted((PROTOCOL_REL, SCRIPT_REL))):
        raise FreezeError("Cross-phase sidecar member set is not exact.")
    return entries


def file_identity(path: Path) -> tuple[int, int]:
    details = path.lstat()
    return int(details.st_dev), int(details.st_ino)


def owned_sidecar_matches(path: Path, artifact: PublishedSidecar) -> bool:
    try:
        return (
            path_lexists(path)
            and not is_link_or_reparse(path)
            and path.is_file()
            and file_identity(path) == artifact.identity
            and path.read_bytes() == artifact.expected_bytes
            and sha256_file(path) == artifact.sha256
        )
    except (OSError, FreezeError):
        return False


def rollback_owned_sidecar(path: Path, artifact: PublishedSidecar) -> None:
    if not path_lexists(path):
        return
    if not owned_sidecar_matches(path, artifact):
        raise FreezeError("Refused to remove an unproven cross-phase sidecar.")
    path.unlink()


def publish_exclusive(path: Path, content: bytes) -> PublishedSidecar:
    require_output_absent(path)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".cross_phase_comparison_protocol.",
        suffix=".tmp",
        dir=path.parent,
    )
    temporary = Path(temporary_name)
    temporary_identity: tuple[int, int] | None = None
    final_linked = False
    try:
        details = os.fstat(descriptor)
        temporary_identity = int(details.st_dev), int(details.st_ino)
        view = memoryview(content)
        written = 0
        while written < len(content):
            count = os.write(descriptor, view[written:])
            if count <= 0:
                raise FreezeError("Exclusive sidecar write did not make progress.")
            written += count
        os.fsync(descriptor)
        os.close(descriptor)
        descriptor = -1
        staged = PublishedSidecar(
            identity=temporary_identity,
            expected_bytes=content,
            sha256=hashlib.sha256(content).hexdigest(),
        )
        if not owned_sidecar_matches(temporary, staged):
            raise FreezeError("Staged sidecar failed ownership/byte validation.")
        if parse_sidecar(temporary.read_bytes()) != {
            PROTOCOL_REL: hashlib.sha256(
                require_regular_file(EXPECTED_PROJECT_ROOT, PROTOCOL_REL).read_bytes()
            ).hexdigest(),
            SCRIPT_REL: hashlib.sha256(
                require_regular_file(EXPECTED_PROJECT_ROOT, SCRIPT_REL).read_bytes()
            ).hexdigest(),
        }:
            raise FreezeError("Staged sidecar member validation failed.")
        require_output_absent(path)
        try:
            os.link(temporary, path)
        except FileExistsError as exc:
            raise FreezeError(f"Refusing to overwrite existing sidecar: {path}") from exc
        final_linked = True
        artifact = PublishedSidecar(
            identity=file_identity(path),
            expected_bytes=content,
            sha256=staged.sha256,
        )
        if artifact.identity != temporary_identity or not owned_sidecar_matches(
            path, artifact
        ):
            raise FreezeError("Atomic sidecar link failed identity/byte validation.")
        if not owned_sidecar_matches(temporary, staged):
            raise FreezeError("Staged sidecar changed after atomic link.")
        temporary.unlink()
        if path_lexists(temporary):
            raise FreezeError("Staged sidecar link was not removed.")
        return artifact
    except BaseException:
        if descriptor >= 0:
            if temporary_identity is None:
                try:
                    details = os.fstat(descriptor)
                    temporary_identity = int(details.st_dev), int(details.st_ino)
                except OSError:
                    pass
            try:
                os.close(descriptor)
            except OSError:
                pass
        cleanup_errors: list[str] = []
        if final_linked and path_lexists(path):
            if temporary_identity is None:
                cleanup_errors.append("final sidecar identity is unavailable")
            else:
                final_artifact = PublishedSidecar(
                    identity=temporary_identity,
                    expected_bytes=content,
                    sha256=hashlib.sha256(content).hexdigest(),
                )
                if owned_sidecar_matches(path, final_artifact):
                    try:
                        path.unlink()
                    except OSError as cleanup_error:
                        cleanup_errors.append(f"final unlink failed: {cleanup_error}")
                else:
                    cleanup_errors.append("final sidecar ownership could not be proven")
        if path_lexists(temporary):
            try:
                if (
                    temporary_identity is not None
                    and not is_link_or_reparse(temporary)
                    and temporary.is_file()
                    and file_identity(temporary) == temporary_identity
                ):
                    temporary.unlink()
                else:
                    cleanup_errors.append("staged sidecar ownership could not be proven")
            except (OSError, FreezeError) as cleanup_error:
                cleanup_errors.append(f"staged unlink failed: {cleanup_error}")
        if cleanup_errors:
            raise FreezeError(
                "Sidecar publication failed and owned cleanup was incomplete: "
                + "; ".join(cleanup_errors)
            )
        raise


def validate_published_sidecar(
    root: Path,
    sidecar_path: Path,
    expected_bytes: bytes,
    artifact: PublishedSidecar,
) -> str:
    if not owned_sidecar_matches(sidecar_path, artifact):
        raise FreezeError("Published sidecar ownership or bytes changed.")
    raw = sidecar_path.read_bytes()
    if raw != expected_bytes:
        raise FreezeError("Published sidecar is not canonical.")
    entries = parse_sidecar(raw)
    observed = {
        PROTOCOL_REL: sha256_file(require_regular_file(root, PROTOCOL_REL)),
        SCRIPT_REL: sha256_file(require_regular_file(root, SCRIPT_REL)),
    }
    if entries != observed:
        raise FreezeError("Published sidecar member hashes are invalid.")
    return hashlib.sha256(raw).hexdigest()


def print_summary(
    status: str,
    protocol_hash: str,
    script_hash: str,
    sidecar_hash: str,
    reason: str | None = None,
) -> None:
    print("CROSS-PHASE COMPARISON PROTOCOL FREEZE")
    print(f"Status: {status}")
    if reason is not None:
        print(f"Reason: {reason}")
    print(f"Protocol SHA-256: {protocol_hash}")
    print(f"Script 36 SHA-256: {script_hash}")
    print(f"Sidecar SHA-256: {sidecar_hash}")
    print(
        "New cross-phase metrics calculated: "
        f"{NEW_CROSS_PHASE_METRICS_CALCULATED}"
    )
    print("STOP")


def main() -> int:
    protocol_hash = "UNAVAILABLE"
    script_hash = "UNAVAILABLE"
    sidecar_hash = "NOT_CREATED"
    sidecar_path: Path | None = None
    published: PublishedSidecar | None = None
    try:
        root = verify_environment()
        protocol_path = require_regular_file(root, PROTOCOL_REL)
        script_path = require_regular_file(root, SCRIPT_REL)
        sidecar_path = output_path(root)
        require_output_absent(sidecar_path)

        project_before = snapshot_project(root)
        governed_before = governed_snapshot(root)
        verify_governed_input_hashes(root)
        validate_protocol(protocol_path)
        script_hash = validate_script_source(script_path)
        protocol_hash = sha256_file(protocol_path)
        if protocol_hash != EXPECTED_PROTOCOL_SHA256:
            raise FreezeError("Protocol hash changed after semantic validation.")
        if snapshot_project(root) != project_before:
            raise FreezeError("A project artifact changed during freeze validation.")
        if governed_snapshot(root) != governed_before:
            raise FreezeError("A governed file changed during freeze validation.")

        expected_sidecar = canonical_sidecar(protocol_hash, script_hash)
        if parse_sidecar(expected_sidecar) != {
            PROTOCOL_REL: protocol_hash,
            SCRIPT_REL: script_hash,
        }:
            raise FreezeError("Canonical sidecar construction is invalid.")
        verify_governed_input_hashes(root)
        if sha256_file(protocol_path) != protocol_hash or sha256_file(script_path) != script_hash:
            raise FreezeError("Protocol or Script 36 changed before publication.")
        require_output_absent(sidecar_path)
        if snapshot_project(root) != project_before or governed_snapshot(root) != governed_before:
            raise FreezeError("A governed artifact changed before sidecar publication.")

        published = publish_exclusive(sidecar_path, expected_sidecar)
        sidecar_hash = validate_published_sidecar(
            root, sidecar_path, expected_sidecar, published
        )
        if snapshot_project(root) != project_before:
            raise FreezeError("An existing project artifact changed during publication.")
        if governed_snapshot(root) != governed_before:
            raise FreezeError("A governed file changed during publication.")
        verify_governed_input_hashes(root)
        if sha256_file(protocol_path) != protocol_hash or sha256_file(script_path) != script_hash:
            raise FreezeError("Protocol or Script 36 changed after publication.")
        if validate_published_sidecar(
            root, sidecar_path, expected_sidecar, published
        ) != sidecar_hash:
            raise FreezeError("Published sidecar changed after final validation.")
        print_summary("PASS", protocol_hash, script_hash, sidecar_hash)
        return 0
    except BaseException as exc:
        if published is not None and sidecar_path is not None and path_lexists(sidecar_path):
            try:
                rollback_owned_sidecar(sidecar_path, published)
                sidecar_hash = "REMOVED_INVALID_SIDECAR"
            except Exception as cleanup_error:
                sidecar_hash = "UNSAFE_SIDECAR_RETAINED"
                exc = FreezeError(f"{exc}; rollback failure: {cleanup_error}")
        print_summary(
            "FAIL",
            protocol_hash,
            script_hash,
            sidecar_hash,
            f"{type(exc).__name__}: {exc}",
        )
        if not isinstance(exc, Exception):
            raise
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
