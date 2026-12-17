"""Governed publication-unit harmonizer for the frozen OSF V32D4 wrist results.

The source is inert unless --harmonize is explicitly supplied. The authorized
operation is a deterministic unit conversion of existing frozen publication
values from mg/dL to mmol/L by division by exactly 18.0. It does not calculate
metrics, contrasts, confidence intervals, pooled estimates, or inference.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import sys
import tempfile


ROOT = Path(r"C:\Users\admin\Desktop\Study\Raman_Glucose_Project")
SOURCE = ROOT / "03_scripts/external_replication_osf_v32d4_publication_harmonizer.py"
PART_B = ROOT / "02_audit/external_replication_osf_v32d4_wrist_protocol_part_b.md"
HEADLINE = ROOT / "08_external_replication/OSF_V32D4_wrist_replication_v1/headline_metrics.json"
RESULTS_LOCK = ROOT / "08_external_replication/OSF_V32D4_wrist_replication_v1/results_lock.sha256"
OUTPUT = ROOT / "07_publication/external_replication_osf_v32d4_wrist_publication_harmonization.json"

PART_B_SHA256 = "a69947190b374164696468cbb349b2359bc15c0ceaf44b1cf9881c35ef51a42c"
HEADLINE_SHA256 = "4013ba8419703da6a692f8f6e259ad694d6eefcf76e73c3e3fe78c65275aeac6"
RESULTS_LOCK_SHA256 = "6fd653b61a74cec60ec1cd37bf5ff1e7e660c33df085902383802fce2b693c06"
DIVISOR = 18.0
FORMULA = "mmol/L = mg/dL / 18.0"
DISPLAY_ROUNDING_RULE = "format converted value with .3f after conversion"
CI_QUALIFICATION = (
    "These are conditional participant-bootstrap uncertainty intervals based on "
    "the frozen repeated-CV predictions. They do not capture the full variability "
    "from training, tuning, or recruitment of a new cohort, and nominal population "
    "coverage is not established."
)
DESCRIPTIVE_RESTRICTION = (
    "Unit harmonization authorizes descriptive comparison only. It does not authorize "
    "new cross-dataset differences, pooled estimates, inferential comparisons, or "
    "modification of the original Raman Glucose study’s artifacts."
)

EXPECTED_LOCK_MEMBERS = {
    "02_audit/external_replication_osf_v32d4_wrist_protocol.md",
    "02_audit/external_replication_osf_v32d4_wrist_protocol_part_b.md",
    "03_scripts/external_replication_osf_v32d4_wrist_engine.py",
    "08_external_replication/OSF_V32D4_wrist_replication_v1/bootstrap_draws.csv",
    "08_external_replication/OSF_V32D4_wrist_replication_v1/bootstrap_results.csv",
    "08_external_replication/OSF_V32D4_wrist_replication_v1/environment_manifest.json",
    "08_external_replication/OSF_V32D4_wrist_replication_v1/evaluation_audit.json",
    "08_external_replication/OSF_V32D4_wrist_replication_v1/headline_metrics.json",
    "08_external_replication/OSF_V32D4_wrist_replication_v1/patient_metrics.csv",
    "08_external_replication/OSF_V32D4_wrist_replication_v1/prediction_lock.sha256",
    "08_external_replication/OSF_V32D4_wrist_replication_v1/replication_report.md",
    "08_external_replication/v32d4-osfstorage-archive.zip",
}
POINT_GROUPS = ("0:0:0", "0:0:1", "0:1:0", "0:1:1", "1:0:0", "1:0:1")
POINT_FIELDS = ("PB_MAE", "PB_RMSE", "mean_patient_bias", "pooled_MAE", "pooled_RMSE")
POINT_METADATA_FIELDS = ("budget", "cohort", "participants", "regime", "retained_spectra")
CONTRAST_GROUPS = ("0:0", "0:1", "1:0")
CONTRAST_FIELDS = ("D_MAE", "D_RMSE")
CI_FIELDS = (
    "D_MAE",
    "D_RMSE",
    "EXT_PD_PB_MAE",
    "EXT_PD_PB_RMSE",
    "EXT_SL_PB_MAE",
    "EXT_SL_PB_RMSE",
)
TOP_LEVEL_FIELDS = {
    "CI_qualification",
    "EXT_SL_label",
    "MSE_units",
    "external_evaluation_regime_contrasts",
    "main_full_training_conditional_intervals",
    "point_estimates",
    "prediction_lock_sha256",
    "publication_conversion_performed",
    "restrictions",
    "status",
    "units",
}
ITEM_FIELDS = {
    "source_field_identifier",
    "original_unrounded_value",
    "original_unit",
    "converted_unrounded_value",
    "converted_unit",
    "divisor",
    "conversion_formula",
    "source_filename",
    "source_sha256",
    "display_rounding_rule",
    "display_value_3dp",
}


class HarmonizationError(RuntimeError):
    """Fail-closed governance exception."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise HarmonizationError(message)


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def safe_project_file(path: Path) -> Path:
    resolved = path.resolve(strict=True)
    require(resolved.is_relative_to(ROOT.resolve(strict=True)), "Path outside project authority")
    require(resolved.is_file(), "Expected regular file")
    for member in (resolved, *resolved.parents):
        status = member.lstat()
        attributes = getattr(status, "st_file_attributes", 0)
        require(not member.is_symlink() and not (attributes & 0x400), "Symlink/reparse authority rejected")
        if member == ROOT.resolve(strict=True):
            break
    return resolved


def project_relative(path: Path) -> str:
    return path.resolve(strict=True).relative_to(ROOT.resolve(strict=True)).as_posix()


def authenticate_fixed_authorities() -> dict[str, str]:
    expected = {
        project_relative(PART_B): PART_B_SHA256,
        project_relative(HEADLINE): HEADLINE_SHA256,
        project_relative(RESULTS_LOCK): RESULTS_LOCK_SHA256,
    }
    for relative, digest in expected.items():
        require(sha256_file(safe_project_file(ROOT / relative)) == digest,
                "Frozen authority SHA-256 mismatch: " + relative)
    return expected


def parse_and_verify_results_lock() -> dict[str, str]:
    raw = safe_project_file(RESULTS_LOCK).read_bytes()
    require(sha256_bytes(raw) == RESULTS_LOCK_SHA256, "Results lock SHA-256 mismatch")
    require(raw.endswith(b"\n") and b"\r" not in raw and not raw.startswith(b"\xef\xbb\xbf"),
            "Results lock is not canonical UTF-8 LF")
    entries: dict[str, str] = {}
    for line in raw.decode("utf-8", errors="strict").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_./-]+)", line)
        require(match is not None, "Malformed results-lock line")
        digest, relative = match.groups()
        require(relative not in entries, "Duplicate results-lock member")
        pure = PurePosixPath(relative)
        require(not pure.is_absolute() and ".." not in pure.parts, "Unsafe results-lock member")
        entries[relative] = digest
    require(list(entries) == sorted(entries), "Results-lock members are not sorted")
    require(set(entries) == EXPECTED_LOCK_MEMBERS, "Results-lock membership differs")
    require(entries[project_relative(PART_B)] == PART_B_SHA256, "Part B lock binding differs")
    require(entries[project_relative(HEADLINE)] == HEADLINE_SHA256, "Headline lock binding differs")
    for relative, expected in entries.items():
        require(sha256_file(safe_project_file(ROOT / relative)) == expected,
                "Locked artifact changed: " + relative)
    return entries


def canonical_json_bytes(value: object) -> bytes:
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"
    return text.encode("utf-8")


def load_and_validate_headline() -> dict[str, object]:
    raw = safe_project_file(HEADLINE).read_bytes()
    require(sha256_bytes(raw) == HEADLINE_SHA256, "Headline SHA-256 mismatch")
    require(raw.endswith(b"\n") and b"\r" not in raw and not raw.startswith(b"\xef\xbb\xbf"),
            "Headline is not canonical UTF-8 LF")
    value = json.loads(raw.decode("utf-8", errors="strict"))
    require(isinstance(value, dict) and set(value) == TOP_LEVEL_FIELDS, "Headline top-level schema differs")
    require(raw == canonical_json_bytes(value), "Headline serialization is not canonical")
    require(value["status"] == "PASS", "Headline status differs")
    require(value["units"] == "mg/dL" and value["MSE_units"] == "(mg/dL)^2",
            "Canonical headline units differ")
    require(value["publication_conversion_performed"] is False,
            "Canonical artifact reports prior publication conversion")
    require(value["CI_qualification"] == CI_QUALIFICATION, "Mandatory CI qualification differs")

    points = value["point_estimates"]
    require(isinstance(points, dict) and tuple(sorted(points)) == POINT_GROUPS,
            "Point-estimate groups differ")
    for group in POINT_GROUPS:
        record = points[group]
        require(isinstance(record, dict) and set(record) == set(POINT_FIELDS + POINT_METADATA_FIELDS),
                "Point-estimate schema differs: " + group)
        cohort, budget, regime = (int(token) for token in group.split(":"))
        require(record["cohort"] == cohort and record["budget"] == budget and record["regime"] == regime,
                "Point-estimate identity metadata differs: " + group)
        require(type(record["participants"]) is int and type(record["retained_spectra"]) is int,
                "Point-estimate count type differs")
        for field in POINT_FIELDS:
            validate_source_number(record[field], f"point_estimates.{group}.{field}")

    contrasts = value["external_evaluation_regime_contrasts"]
    require(isinstance(contrasts, dict) and tuple(sorted(contrasts)) == CONTRAST_GROUPS,
            "Contrast groups differ")
    for group in CONTRAST_GROUPS:
        require(isinstance(contrasts[group], dict) and set(contrasts[group]) == set(CONTRAST_FIELDS),
                "Contrast schema differs: " + group)
        for field in CONTRAST_FIELDS:
            validate_source_number(contrasts[group][field],
                                   f"external_evaluation_regime_contrasts.{group}.{field}")

    intervals = value["main_full_training_conditional_intervals"]
    require(isinstance(intervals, dict) and tuple(sorted(intervals)) == tuple(sorted(CI_FIELDS)),
            "Conditional-interval fields differ")
    for field in CI_FIELDS:
        interval = intervals[field]
        require(isinstance(interval, dict) and set(interval) == {"lower", "upper"},
                "Conditional-interval endpoint schema differs: " + field)
        for endpoint in ("lower", "upper"):
            validate_source_number(interval[endpoint],
                                   f"main_full_training_conditional_intervals.{field}.{endpoint}")
    return value


def validate_source_number(value: object, identifier: str) -> None:
    require(type(value) is float and math.isfinite(value),
            "Authorized source value must be a finite JSON float: " + identifier)


def converted_item(identifier: str, original: float) -> dict[str, object]:
    validate_source_number(original, identifier)
    converted = original / DIVISOR
    require(math.isfinite(converted), "Nonfinite unit conversion: " + identifier)
    item = {
        "source_field_identifier": identifier,
        "original_unrounded_value": original,
        "original_unit": "mg/dL",
        "converted_unrounded_value": converted,
        "converted_unit": "mmol/L",
        "divisor": DIVISOR,
        "conversion_formula": FORMULA,
        "source_filename": project_relative(HEADLINE),
        "source_sha256": HEADLINE_SHA256,
        "display_rounding_rule": DISPLAY_ROUNDING_RULE,
        "display_value_3dp": format(converted, ".3f"),
    }
    require(set(item) == ITEM_FIELDS, "Converted-item schema differs")
    return item


def build_output(headline: dict[str, object], authorities: dict[str, str],
                 lock_entries: dict[str, str], source_sha256: str) -> dict[str, object]:
    items: list[dict[str, object]] = []
    points = headline["point_estimates"]
    for group in POINT_GROUPS:
        for field in POINT_FIELDS:
            identifier = f"point_estimates.{group}.{field}"
            items.append(converted_item(identifier, points[group][field]))
    contrasts = headline["external_evaluation_regime_contrasts"]
    for group in CONTRAST_GROUPS:
        for field in CONTRAST_FIELDS:
            identifier = f"external_evaluation_regime_contrasts.{group}.{field}"
            items.append(converted_item(identifier, contrasts[group][field]))
    intervals = headline["main_full_training_conditional_intervals"]
    for field in CI_FIELDS:
        for endpoint in ("lower", "upper"):
            identifier = f"main_full_training_conditional_intervals.{field}.{endpoint}"
            items.append(converted_item(identifier, intervals[field][endpoint]))
    require(len(items) == 48 and len({item["source_field_identifier"] for item in items}) == 48,
            "Authorized publication-value coverage differs")
    return {
        "status": "PASS",
        "artifact_type": "publication_unit_harmonization",
        "canonical_source_units": "mg/dL",
        "publication_units": "mmol/L",
        "divisor": DIVISOR,
        "conversion_formula": FORMULA,
        "display_rounding_rule": DISPLAY_ROUNDING_RULE,
        "converted_item_count": 48,
        "converted_items": items,
        "CI_qualification": CI_QUALIFICATION,
        "unit_harmonization_restriction": DESCRIPTIVE_RESTRICTION,
        "authority_sha256": authorities,
        "verified_results_lock_members": lock_entries,
        "executing_source": project_relative(SOURCE),
        "executing_source_sha256": source_sha256,
        "operation_counters": {
            "publication_unit_conversions": 48,
            "preprocessing_operations": 0,
            "split_operations": 0,
            "model_fits": 0,
            "predictions_generated": 0,
            "performance_metrics_calculated": 0,
            "contrasts_calculated": 0,
            "confidence_intervals_calculated": 0,
            "pooled_estimates_calculated": 0,
            "bootstrap_replicates": 0,
            "cross_dataset_differences_calculated": 0,
            "inferential_statistics_calculated": 0,
            "canonical_artifacts_modified": 0,
        },
    }


def write_exclusive(path: Path, raw: bytes) -> None:
    parent = path.parent.resolve(strict=True)
    output_parent = OUTPUT.parent.resolve(strict=True)
    is_private_staging = (parent.parent == output_parent and
                          path.parent.name.startswith(".osf_v32d4_harmonization_"))
    require(parent == output_parent or is_private_staging, "Output/staging parent differs")
    require(not path.exists(), "Refusing to overwrite publication harmonization output")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            descriptor = -1
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        if descriptor >= 0:
            os.close(descriptor)
    require(path.read_bytes() == raw, "Published output bytes differ")


def harmonize(authorized_source_sha256: str) -> None:
    require(re.fullmatch(r"[0-9a-f]{64}", authorized_source_sha256 or "") is not None,
            "An externally supplied audited source SHA-256 is required")
    require(SOURCE.resolve(strict=True) == Path(__file__).resolve(strict=True),
            "Noncanonical executing source")
    require(sha256_file(safe_project_file(SOURCE)) == authorized_source_sha256,
            "Executing source SHA-256 is not authorized")
    require(not OUTPUT.exists(), "Refusing to overwrite publication harmonization output")
    require(OUTPUT.parent.exists() and OUTPUT.parent.is_dir(), "Publication output parent is absent")

    authorities = authenticate_fixed_authorities()
    lock_entries = parse_and_verify_results_lock()
    headline = load_and_validate_headline()
    value = build_output(headline, authorities, lock_entries, authorized_source_sha256)
    raw = canonical_json_bytes(value)

    # Reauthenticate every authority and the executing source immediately before publication.
    require(authenticate_fixed_authorities() == authorities, "Fixed authority changed during conversion")
    require(parse_and_verify_results_lock() == lock_entries, "Results-lock authority changed during conversion")
    require(sha256_file(safe_project_file(SOURCE)) == authorized_source_sha256,
            "Executing source changed during conversion")
    require(sha256_file(safe_project_file(HEADLINE)) == HEADLINE_SHA256,
            "Canonical metric source changed during conversion")

    with tempfile.TemporaryDirectory(prefix=".osf_v32d4_harmonization_", dir=OUTPUT.parent) as temporary:
        staged = Path(temporary) / OUTPUT.name
        write_exclusive(staged, raw)
        require(sha256_bytes(staged.read_bytes()) == sha256_bytes(raw), "Staged output differs")
        require(authenticate_fixed_authorities() == authorities, "Authority changed before publication")
        require(parse_and_verify_results_lock() == lock_entries, "Lock changed before publication")
        require(sha256_file(safe_project_file(SOURCE)) == authorized_source_sha256,
                "Executing source changed before publication")
        write_exclusive(OUTPUT, staged.read_bytes())
    print(json.dumps({"status": "PASS", "output": str(OUTPUT),
                      "output_sha256": sha256_file(OUTPUT), "converted_items": 48,
                      "new_statistics_calculated": 0}, sort_keys=True, separators=(",", ":")))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--harmonize", action="store_true",
                        help="Perform the separately authorized publication-only unit conversion")
    parser.add_argument("--authorized-source-sha256",
                        help="Externally supplied independently audited source SHA-256")
    arguments = parser.parse_args(argv)
    if not arguments.harmonize:
        require(arguments.authorized_source_sha256 is None,
                "Source authorization is accepted only with --harmonize")
        print("INERT: --harmonize was not supplied; no inputs parsed and no output created.")
        return 0
    harmonize(arguments.authorized_source_sha256)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"FAIL CLOSED: {type(error).__name__}: {error}", file=sys.stderr)
        raise SystemExit(1)
