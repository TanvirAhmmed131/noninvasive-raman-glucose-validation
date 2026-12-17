"""Freeze Amendment 01 to the selected Phase A PLS interpretation protocol.

This source is inert unless --freeze is supplied. It performs no scientific
computation. A later authorized freeze authenticates the immutable original
protocol chain and publishes only the amendment and its two-member hash
sidecar, without overwriting any existing artifact.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import os
import stat
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path, PurePosixPath


PROJECT_ROOT = Path(r"C:\Users\admin\Desktop\Study\Raman_Glucose_Project")
SCRIPT_RELATIVE = (
    "08_code/39a_freeze_selected_pls_interpretation_amendment_01.py"
)
ORIGINAL_PROTOCOL_RELATIVE = (
    "02_audit/selected_pls_interpretation_protocol.md"
)
ORIGINAL_SIDECAR_RELATIVE = (
    "02_audit/selected_pls_interpretation_protocol_hashes.sha256"
)
SCRIPT_39_RELATIVE = (
    "08_code/39_freeze_selected_pls_interpretation_protocol.py"
)
AMENDMENT_RELATIVE = (
    "02_audit/selected_pls_interpretation_protocol_amendment_01.md"
)
AMENDMENT_SIDECAR_RELATIVE = (
    "02_audit/selected_pls_interpretation_protocol_amendment_01_hashes.sha256"
)

ORIGINAL_PROTOCOL_SHA256 = (
    "34f89d706adbe76ae0cab563d6a63b1ba85ea5883b70fa30df4a8084176b2e64"
)
ORIGINAL_SIDECAR_SHA256 = (
    "5865b7977afe8d65ea4d92e4192c034bb9019240f3507a9deb53ce3d3245a66d"
)
SCRIPT_39_SHA256 = (
    "7c731167dffc9ced65899881cf1f23d12c9ab898fdd39f8c9684c3cd1765faad"
)

ORIGINAL_SIDECAR_BYTES = (
    f"{ORIGINAL_PROTOCOL_SHA256}  {ORIGINAL_PROTOCOL_RELATIVE}\n"
    f"{SCRIPT_39_SHA256}  {SCRIPT_39_RELATIVE}\n"
).encode("ascii")

FOLD_4_PREPROCESSING_STATE_HASH = (
    "be4bbe61094b959e84d689778ef2cf699bad8397338d022cce428c30647bb7ae"
)
FOLD_4_MODEL_STATE_HASH = (
    "15e033cec658c9304947cdeb3dba26fb7490192afb071a42d99ce036b22ca843"
)
FOLD_5_PREPROCESSING_STATE_HASH = (
    "161ec782908a27165656372e1ccda992874d056d3f223a80ac7bb17efe218068"
)
FOLD_5_MODEL_STATE_HASH = (
    "2d31af03707b7d0e73939a8a03b6fac6b55cee0a05f44e15e36c36e7dbc9b05c"
)

OPERATION_COUNTERS = {
    "model_fits_or_refits": 0,
    "preprocessing_operations": 0,
    "prediction_calls": 0,
    "coefficient_calculations": 0,
    "statistical_calculations": 0,
    "performance_calculations": 0,
    "phase_b_c_d_access": 0,
    "latent_component_access": 0,
}

MACHINE_START = (
    "<!-- SELECTED_PLS_INTERPRETATION_AMENDMENT_01_MACHINE_CONTRACT_START -->"
)
MACHINE_END = (
    "<!-- SELECTED_PLS_INTERPRETATION_AMENDMENT_01_MACHINE_CONTRACT_END -->"
)
MACHINE_LINES = (
    "AMENDMENT=01",
    f"ORIGINAL_PROTOCOL_SHA256={ORIGINAL_PROTOCOL_SHA256}",
    f"ORIGINAL_PROTOCOL_SIDECAR_SHA256={ORIGINAL_SIDECAR_SHA256}",
    f"SCRIPT_39_SHA256={SCRIPT_39_SHA256}",
    "SCIKIT_LEARN_VERSION=1.7.2",
    "N_TARGETS=1",
    "N_FEATURES=940",
    "COEF_SHAPE=(1, 940)",
    "COEFFICIENT_EXTRACTION=coef_[0, :]",
    "COEFFICIENT_LENGTH=940",
    "COEFFICIENT_DTYPE=float64",
    "RAMAN_AXIS_MAPPING=coefficient[j]->raman_axis[j]",
    "ORIGINAL_PROTOCOL_IMMUTABLE=True",
    "STATE_HASH_GATES_UNCHANGED=True",
    "MODEL_CHANGE_AUTHORIZED=False",
    "PREPROCESSING_CHANGE_AUTHORIZED=False",
    "SELECTION_OR_TUNING_CHANGE_AUTHORIZED=False",
    "MODEL_PARAMETER_CHANGE_AUTHORIZED=False",
    "STATE_HASH_DEFINITION_CHANGE_AUTHORIZED=False",
    "PREDICTION_REGENERATION_AUTHORIZED=False",
    "PERFORMANCE_RECALCULATION_AUTHORIZED=False",
    "PHASE_B_C_D_ACCESS_AUTHORIZED=False",
    "LATENT_COMPONENT_ANALYSIS_AUTHORIZED=False",
    "SCIENTIFIC_INTERPRETATION_RESTRICTIONS_UNCHANGED=True",
)
EXPECTED_MACHINE_BLOCK = (
    MACHINE_START + "\n" + "\n".join(MACHINE_LINES) + "\n" + MACHINE_END
)

REQUIRED_AMENDMENT_SNIPPETS = (
    "# Selected Phase A PLS Reconstruction and Interpretation Protocol — Amendment 01",
    "Amendment 01 supplements but does not replace or modify the immutable original protocol.",
    "The original protocol incorrectly states that the single-target fitted coefficient shape is (940, 1)",
    "scikit-learn 1.7.2 defines PLSRegression.coef_ with shape (n_targets, n_features).",
    "the exact accepted fitted coefficient shape is (1, 940).",
    "The coefficient vector is selected exactly as coef_[0, :].",
    "No transpose, reshape, flattening, orientation guessing, or fallback is authorized.",
    "No Phase A model is changed.",
    "No preprocessing is changed.",
    "No candidate selection or tuning is changed.",
    "No model parameter is changed.",
    "No state-hash definition is changed.",
    "No prediction is regenerated.",
    "No performance metric is recalculated.",
    "No Phase B, Phase C, or Phase D artifact is accessed.",
    "No latent-component analysis is authorized.",
    "The original preprocessing_state_hash and model_state_hash gates remain mandatory and unchanged.",
    "The accepted coefficient vector remains exactly 940 finite float64 values.",
    "Raman axis mapping remains coefficient position j to governed Raman axis position j.",
    "All scientific interpretation restrictions in the original protocol remain unchanged.",
    "The original protocol remains immutable; Amendment 01 supplements it.",
    FOLD_4_PREPROCESSING_STATE_HASH,
    FOLD_4_MODEL_STATE_HASH,
    FOLD_5_PREPROCESSING_STATE_HASH,
    FOLD_5_MODEL_STATE_HASH,
)


class AmendmentFreezeError(RuntimeError):
    """A fail-closed amendment-freeze error."""


@dataclass(frozen=True)
class OwnedArtifact:
    identity: tuple[int, int]
    expected_bytes: bytes
    sha256: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Freeze Amendment 01 to the selected Phase A PLS interpretation "
            "protocol."
        )
    )
    parser.add_argument(
        "--freeze",
        action="store_true",
        help="Explicitly authorize publication of Amendment 01.",
    )
    return parser.parse_args()


def path_lexists(path: Path) -> bool:
    return os.path.lexists(os.fspath(path))


def same_path(left: Path, right: Path) -> bool:
    return os.path.normcase(os.path.abspath(left)) == os.path.normcase(
        os.path.abspath(right)
    )


def is_link_or_reparse(path: Path) -> bool:
    details = os.lstat(path)
    attributes = getattr(details, "st_file_attributes", 0)
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    return stat.S_ISLNK(details.st_mode) or bool(attributes & reparse_flag)


def validate_relative_path(relative: str) -> PurePosixPath:
    if "\\" in relative:
        raise AmendmentFreezeError(f"Non-canonical governed path: {relative}")
    path = PurePosixPath(relative)
    if (
        path.is_absolute()
        or not path.parts
        or any(part in {"", ".", ".."} for part in path.parts)
    ):
        raise AmendmentFreezeError(f"Unsafe governed path: {relative}")
    return path


def require_safe_directory(path: Path, expected_parent: Path | None = None) -> None:
    if not path.is_dir() or is_link_or_reparse(path):
        raise AmendmentFreezeError(f"Unsafe or missing directory: {path}")
    if expected_parent is not None and path.parent != expected_parent:
        raise AmendmentFreezeError(f"Unexpected directory parent: {path}")


def require_regular_file(root: Path, relative: str) -> Path:
    normalized = validate_relative_path(relative)
    path = root.joinpath(*normalized.parts)
    cursor = root
    for part in normalized.parts[:-1]:
        cursor = cursor / part
        if not cursor.is_dir() or is_link_or_reparse(cursor):
            raise AmendmentFreezeError(f"Unsafe governed parent: {cursor}")
    if not path.is_file() or is_link_or_reparse(path):
        raise AmendmentFreezeError(f"Missing or unsafe governed file: {relative}")
    details = os.stat(path, follow_symlinks=False)
    if not stat.S_ISREG(details.st_mode) or details.st_nlink != 1:
        raise AmendmentFreezeError(
            f"Governed file must be a singly linked regular file: {relative}"
        )
    if not same_path(path.resolve(strict=True), path):
        raise AmendmentFreezeError(f"Governed file resolved unexpectedly: {relative}")
    return path


def sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(1024 * 1024)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def require_outputs_absent(root: Path) -> None:
    for relative in (AMENDMENT_RELATIVE, AMENDMENT_SIDECAR_RELATIVE):
        path = root.joinpath(*validate_relative_path(relative).parts)
        if path_lexists(path):
            raise AmendmentFreezeError(f"Refusing to overwrite: {relative}")


def authenticate_original_authorities(root: Path) -> None:
    expected = {
        ORIGINAL_PROTOCOL_RELATIVE: ORIGINAL_PROTOCOL_SHA256,
        ORIGINAL_SIDECAR_RELATIVE: ORIGINAL_SIDECAR_SHA256,
        SCRIPT_39_RELATIVE: SCRIPT_39_SHA256,
    }
    for relative, digest in expected.items():
        path = require_regular_file(root, relative)
        if sha256_file(path) != digest:
            raise AmendmentFreezeError(
                f"Original governed authority hash mismatch: {relative}"
            )
    sidecar = require_regular_file(root, ORIGINAL_SIDECAR_RELATIVE).read_bytes()
    if sidecar != ORIGINAL_SIDECAR_BYTES:
        raise AmendmentFreezeError("Original protocol sidecar bytes changed.")
    protocol = require_regular_file(root, ORIGINAL_PROTOCOL_RELATIVE).read_bytes()
    if b"\r" in protocol or not protocol.endswith(b"\n"):
        raise AmendmentFreezeError("Original protocol serialization changed.")
    required_original_clauses = (
        b"Under the frozen scikit-learn 1.7.2 single-target contract",
        b"(940, 1)",
        b"select column zero",
        FOLD_4_PREPROCESSING_STATE_HASH.encode("ascii"),
        FOLD_4_MODEL_STATE_HASH.encode("ascii"),
        FOLD_5_PREPROCESSING_STATE_HASH.encode("ascii"),
        FOLD_5_MODEL_STATE_HASH.encode("ascii"),
    )
    if any(clause not in protocol for clause in required_original_clauses):
        raise AmendmentFreezeError("Original protocol clauses changed.")


def amendment_text() -> str:
    operation_lines = "\n".join(
        f"- {name}: {value}" for name, value in OPERATION_COUNTERS.items()
    )
    return f"""# Selected Phase A PLS Reconstruction and Interpretation Protocol — Amendment 01

Amendment status: frozen implementation-contract correction only
Amendment number: 01
Original protocol SHA-256: {ORIGINAL_PROTOCOL_SHA256}
Original protocol sidecar SHA-256: {ORIGINAL_SIDECAR_SHA256}
Original protocol freezer Script 39 SHA-256: {SCRIPT_39_SHA256}

## Authority and relationship to the original protocol

Amendment 01 supplements but does not replace or modify the immutable original protocol. The original protocol remains the scientific authority except for the single coefficient-orientation implementation contract corrected below. Every other cohort, model, preprocessing, state-hash, access, output, analysis, and interpretation boundary remains in force exactly as frozen.

## Reason for Amendment 01

The original protocol incorrectly states that the single-target fitted coefficient shape is (940, 1) and that its vector should be selected as coef_[:, 0].

scikit-learn 1.7.2 defines PLSRegression.coef_ with shape (n_targets, n_features). The governed Phase A PLS refits use one-dimensional y_train, exactly one target, and exactly 940 Raman features. Therefore the exact accepted fitted coefficient shape is (1, 940).

The coefficient vector is selected exactly as coef_[0, :].

No transpose, reshape, flattening, orientation guessing, or fallback is authorized. This amendment changes only the coefficient orientation and extraction indexing contract.

## Boundaries preserved without change

1. No Phase A model is changed.
2. No preprocessing is changed.
3. No candidate selection or tuning is changed.
4. No model parameter is changed.
5. No state-hash definition is changed.
6. No prediction is regenerated.
7. No performance metric is recalculated.
8. No Phase B, Phase C, or Phase D artifact is accessed.
9. No latent-component analysis is authorized.
10. The original preprocessing_state_hash and model_state_hash gates remain mandatory and unchanged.
11. The accepted coefficient vector remains exactly 940 finite float64 values.
12. Raman axis mapping remains coefficient position j to governed Raman axis position j.
13. All scientific interpretation restrictions in the original protocol remain unchanged.
14. The original protocol remains immutable; Amendment 01 supplements it.

The correction does not authorize coefficient calculation in the amendment-freeze stage. It does not authorize a model fit, preprocessing operation, prediction, metric, descriptive statistic, inference, latent-component access, biochemical assignment, spectral-band claim, or access to another validation phase.

## Unchanged selected-fold state-hash gates

| Outer fold | Original preprocessing_state_hash | Original model_state_hash |
|---:|---|---|
| 4 | {FOLD_4_PREPROCESSING_STATE_HASH} | {FOLD_4_MODEL_STATE_HASH} |
| 5 | {FOLD_5_PREPROCESSING_STATE_HASH} | {FOLD_5_MODEL_STATE_HASH} |

Both hashes for the relevant fold must still reproduce exactly before direct access to the fitted coef_ object is permitted. A mismatch remains an immediate STOP with no coefficient extraction or publication.

## Corrected coefficient acceptance contract

- Required fitted estimator object: PLSRegression.coef_
- Required fitted shape: exactly (1, 940)
- Required extraction: exactly coef_[0, :]
- Required extracted shape: exactly (940,)
- Required dtype: exactly float64
- Required values: all finite
- Required position mapping: coefficient[j] maps to governed raman_axis[j]
- Prohibited orientation handling: transpose, reshape, flatten, guessing, repair, fallback, or alternate slicing

The coefficient remains a fold-specific transformed-feature-space object. It is not a raw-spectrum causal effect. Fold-to-fold numerical exchangeability, five-fold stability, biochemical causality, glucose specificity, latent-component interpretation, and every other restriction in the original protocol remain unchanged.

## Amendment-freezer operation counters

{operation_lines}

{EXPECTED_MACHINE_BLOCK}
"""


def validate_zero_operations() -> None:
    if set(OPERATION_COUNTERS.values()) != {0}:
        raise AmendmentFreezeError("Amendment freezer performed scientific work.")


def validate_amendment(raw: bytes) -> None:
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise AmendmentFreezeError("Amendment is not valid UTF-8.") from exc
    if b"\r" in raw or not raw.endswith(b"\n"):
        raise AmendmentFreezeError("Amendment must be LF-only with a trailing LF.")
    if text.count(MACHINE_START) != 1 or text.count(MACHINE_END) != 1:
        raise AmendmentFreezeError("Amendment machine block multiplicity changed.")
    if EXPECTED_MACHINE_BLOCK not in text:
        raise AmendmentFreezeError("Amendment machine block changed.")
    for snippet in REQUIRED_AMENDMENT_SNIPPETS:
        if snippet not in text:
            raise AmendmentFreezeError(f"Required amendment clause missing: {snippet}")
    if text.count("coef_[0, :]") < 3:
        raise AmendmentFreezeError("Corrected coefficient extraction is under-specified.")
    if text.count("(1, 940)") < 3:
        raise AmendmentFreezeError("Corrected coefficient shape is under-specified.")
    if text.count("Amendment 01") < 4:
        raise AmendmentFreezeError("Amendment identity is under-specified.")


def validate_script_source(script_path: Path) -> str:
    raw = script_path.read_bytes()
    try:
        tree = ast.parse(raw, filename=str(script_path))
    except SyntaxError as exc:
        raise AmendmentFreezeError("Script 39a source is invalid.") from exc
    forbidden_import_roots = {
        "numpy",
        "pandas",
        "scipy",
        "sklearn",
        "threadpoolctl",
        "raman_models",
        "raman_preprocessing",
    }
    forbidden_calls = {
        "fit",
        "transform",
        "predict",
        "mean",
        "corrcoef",
        "pearsonr",
        "spearmanr",
        "percentile",
        "quantile",
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".", 1)[0] in forbidden_import_roots:
                    raise AmendmentFreezeError("Scientific import is prohibited.")
        if isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".", 1)[0] in forbidden_import_roots:
                raise AmendmentFreezeError("Scientific import is prohibited.")
        if isinstance(node, ast.Call):
            call_name = ""
            if isinstance(node.func, ast.Name):
                call_name = node.func.id
            elif isinstance(node.func, ast.Attribute):
                call_name = node.func.attr
            if call_name in forbidden_calls:
                raise AmendmentFreezeError(
                    f"Scientific call is prohibited in Script 39a: {call_name}"
                )
        if isinstance(node, ast.Attribute) and node.attr == "coef_":
            raise AmendmentFreezeError(
                "Script 39a must not access a fitted coefficient object."
            )
    source = raw.decode("utf-8")
    if "--freeze" not in source or "if not arguments.freeze:" not in source:
        raise AmendmentFreezeError("Explicit --freeze gate is missing.")
    validate_zero_operations()
    return sha256_bytes(raw)


def canonical_sidecar(amendment_hash: str, script_hash: str) -> bytes:
    members = {
        AMENDMENT_RELATIVE: amendment_hash,
        SCRIPT_RELATIVE: script_hash,
    }
    if set(members) != {AMENDMENT_RELATIVE, SCRIPT_RELATIVE}:
        raise AmendmentFreezeError("Amendment sidecar membership changed.")
    raw = (
        "\n".join(
            f"{members[relative]}  {relative}" for relative in sorted(members)
        )
        + "\n"
    ).encode("ascii")
    if b"\r" in raw:
        raise AmendmentFreezeError("Amendment sidecar must be LF-only.")
    return raw


def parse_canonical_sidecar(raw: bytes) -> dict[str, str]:
    if b"\r" in raw or not raw.endswith(b"\n"):
        raise AmendmentFreezeError("Amendment sidecar serialization changed.")
    lines = raw.decode("ascii").splitlines()
    if len(lines) != 2 or lines != sorted(lines, key=lambda line: line[66:]):
        raise AmendmentFreezeError("Amendment sidecar order changed.")
    parsed: dict[str, str] = {}
    for line in lines:
        if len(line) < 67 or line[64:66] != "  ":
            raise AmendmentFreezeError("Malformed amendment sidecar entry.")
        digest, relative = line[:64], line[66:]
        validate_relative_path(relative)
        if (
            digest != digest.lower()
            or len(digest) != 64
            or any(character not in "0123456789abcdef" for character in digest)
            or relative in parsed
        ):
            raise AmendmentFreezeError("Invalid amendment sidecar entry.")
        parsed[relative] = digest
    if set(parsed) != {AMENDMENT_RELATIVE, SCRIPT_RELATIVE}:
        raise AmendmentFreezeError("Amendment sidecar members changed.")
    return parsed


def file_identity(path: Path) -> tuple[int, int]:
    details = os.stat(path, follow_symlinks=False)
    return int(details.st_dev), int(details.st_ino)


def owned_artifact_matches(path: Path, artifact: OwnedArtifact) -> bool:
    try:
        details = os.stat(path, follow_symlinks=False)
        return (
            path.is_file()
            and not is_link_or_reparse(path)
            and stat.S_ISREG(details.st_mode)
            and file_identity(path) == artifact.identity
            and path.read_bytes() == artifact.expected_bytes
            and sha256_file(path) == artifact.sha256
        )
    except OSError:
        return False


def write_staged_file(path: Path, content: bytes) -> OwnedArtifact:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    descriptor: int | None = None
    identity: tuple[int, int] | None = None
    try:
        descriptor = os.open(path, flags, 0o600)
        details = os.fstat(descriptor)
        identity = (int(details.st_dev), int(details.st_ino))
        view = memoryview(content)
        written = 0
        while written < len(content):
            count = os.write(descriptor, view[written:])
            if count <= 0:
                raise AmendmentFreezeError("Staged write did not make progress.")
            written += count
        os.fsync(descriptor)
    except Exception:
        if descriptor is not None:
            os.close(descriptor)
            descriptor = None
        if identity is not None and path_lexists(path):
            try:
                if file_identity(path) == identity and not is_link_or_reparse(path):
                    os.unlink(path)
            except OSError:
                pass
        raise
    finally:
        if descriptor is not None:
            os.close(descriptor)
    if identity is None:
        raise AmendmentFreezeError("Staged file identity was not captured.")
    artifact = OwnedArtifact(identity, content, sha256_bytes(content))
    if not owned_artifact_matches(path, artifact):
        try:
            if path_lexists(path) and file_identity(path) == identity:
                os.unlink(path)
        finally:
            raise AmendmentFreezeError("Staged artifact validation failed.")
    return artifact


def publish_link(staged: Path, final: Path, artifact: OwnedArtifact) -> None:
    if path_lexists(final):
        raise AmendmentFreezeError(f"Refusing to overwrite: {final.name}")
    os.link(staged, final, follow_symlinks=False)
    if not owned_artifact_matches(final, artifact):
        try:
            if path_lexists(final) and file_identity(final) == artifact.identity:
                os.unlink(final)
        finally:
            raise AmendmentFreezeError(
                f"Published artifact validation failed: {final.name}"
            )


def remove_owned(path: Path, artifact: OwnedArtifact) -> None:
    if not path_lexists(path):
        return
    if not owned_artifact_matches(path, artifact):
        raise AmendmentFreezeError(f"Refusing to remove unproven artifact: {path}")
    os.unlink(path)


def freeze_outputs(
    root: Path,
    amendment_raw: bytes,
    sidecar_raw: bytes,
) -> None:
    audit_directory = root / "02_audit"
    require_safe_directory(audit_directory, root)
    amendment_path = root.joinpath(*PurePosixPath(AMENDMENT_RELATIVE).parts)
    sidecar_path = root.joinpath(*PurePosixPath(AMENDMENT_SIDECAR_RELATIVE).parts)
    require_outputs_absent(root)

    token = uuid.uuid4().hex
    staged_amendment_path = audit_directory / (
        f".stage-{token}-{amendment_path.name}"
    )
    staged_sidecar_path = audit_directory / f".stage-{token}-{sidecar_path.name}"
    staged: list[tuple[Path, OwnedArtifact]] = []
    published: list[tuple[Path, OwnedArtifact]] = []
    success = False
    try:
        amendment_artifact = write_staged_file(
            staged_amendment_path, amendment_raw
        )
        staged.append((staged_amendment_path, amendment_artifact))
        sidecar_artifact = write_staged_file(staged_sidecar_path, sidecar_raw)
        staged.append((staged_sidecar_path, sidecar_artifact))

        publish_link(staged_amendment_path, amendment_path, amendment_artifact)
        published.append((amendment_path, amendment_artifact))
        publish_link(staged_sidecar_path, sidecar_path, sidecar_artifact)
        published.append((sidecar_path, sidecar_artifact))

        remove_owned(staged_amendment_path, amendment_artifact)
        remove_owned(staged_sidecar_path, sidecar_artifact)
        if not owned_artifact_matches(
            amendment_path, amendment_artifact
        ) or not owned_artifact_matches(sidecar_path, sidecar_artifact):
            raise AmendmentFreezeError("Final amendment artifacts changed.")
        success = True
    finally:
        if not success:
            cleanup_errors: list[Exception] = []
            for path, artifact in reversed(published):
                try:
                    remove_owned(path, artifact)
                except Exception as exc:
                    cleanup_errors.append(exc)
            for path, artifact in reversed(staged):
                if path_lexists(path):
                    try:
                        remove_owned(path, artifact)
                    except Exception as exc:
                        cleanup_errors.append(exc)
            if cleanup_errors and sys.exc_info()[0] is None:
                raise AmendmentFreezeError("Transactional cleanup failed.")


def run_freeze() -> tuple[str, str, str]:
    root = PROJECT_ROOT
    require_safe_directory(root)
    if not same_path(root.resolve(strict=True), PROJECT_ROOT):
        raise AmendmentFreezeError("Project root resolved unexpectedly.")
    script_path = require_regular_file(root, SCRIPT_RELATIVE)
    if not same_path(Path(__file__).resolve(strict=True), script_path):
        raise AmendmentFreezeError("Script 39a execution path is not authoritative.")

    require_outputs_absent(root)
    authenticate_original_authorities(root)
    script_hash = validate_script_source(script_path)
    amendment_raw = amendment_text().encode("utf-8")
    validate_amendment(amendment_raw)
    amendment_hash = sha256_bytes(amendment_raw)
    sidecar_raw = canonical_sidecar(amendment_hash, script_hash)
    parsed_sidecar = parse_canonical_sidecar(sidecar_raw)
    if (
        parsed_sidecar.get(AMENDMENT_RELATIVE) != amendment_hash
        or parsed_sidecar.get(SCRIPT_RELATIVE) != script_hash
    ):
        raise AmendmentFreezeError("Amendment sidecar bindings changed.")
    validate_zero_operations()
    freeze_outputs(root, amendment_raw, sidecar_raw)
    return script_hash, amendment_hash, sha256_bytes(sidecar_raw)


def print_inert_summary() -> None:
    print("SELECTED PLS INTERPRETATION AMENDMENT 01 FREEZER")
    print("")
    print("Status: INERT")
    print("Explicit --freeze supplied: False")
    print("Models fitted/refitted: 0")
    print("Coefficients calculated: 0")
    print("Statistics calculated: 0")
    print("STOP.")


def print_success_summary(
    script_hash: str,
    amendment_hash: str,
    sidecar_hash: str,
) -> None:
    print("SELECTED PLS INTERPRETATION AMENDMENT 01 FREEZER")
    print("")
    print("Status: PASS")
    print(f"Script 39a SHA-256: {script_hash}")
    print(f"Amendment 01 SHA-256: {amendment_hash}")
    print(f"Amendment sidecar SHA-256: {sidecar_hash}")
    print("Models fitted/refitted: 0")
    print("Coefficients calculated: 0")
    print("Statistics calculated: 0")
    print("STOP.")


def main() -> int:
    arguments = parse_args()
    if not arguments.freeze:
        print_inert_summary()
        return 0
    try:
        script_hash, amendment_hash, sidecar_hash = run_freeze()
    except Exception as exc:
        print("SELECTED PLS INTERPRETATION AMENDMENT 01 FREEZER")
        print("")
        print("Status: FAIL")
        print(f"Reason: {type(exc).__name__}: {exc}")
        print("Models fitted/refitted: 0")
        print("Coefficients calculated: 0")
        print("Statistics calculated: 0")
        print("STOP.")
        return 1
    print_success_summary(script_hash, amendment_hash, sidecar_hash)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
