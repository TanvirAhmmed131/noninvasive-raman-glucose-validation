#!/usr/bin/env python3
"""Governed renderer for the frozen OSF V32D4 Wrist publication Table 4.

The module is inert unless --render is supplied. A render invocation also
requires an externally supplied, independently audited SHA-256 for this source.
No scientific value is calculated, converted, rounded, aggregated, inferred,
or derived by this renderer.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
from pathlib import Path
from typing import Final


PROJECT_ROOT: Final = Path(r"C:\Users\admin\Desktop\Study\Raman_Glucose_Project")
SOURCE: Final = Path(__file__).resolve()
OUTPUT: Final = (
    PROJECT_ROOT
    / "07_publication"
    / "tables"
    / "table_4_external_replication_validation_design.md"
)

PROTOCOL: Final = (
    PROJECT_ROOT
    / "02_audit"
    / "external_replication_publication_integration_protocol.md"
)
PLAN: Final = (
    PROJECT_ROOT
    / "07_publication"
    / "external_replication_publication_integration_plan.md"
)
HEADLINE_METRICS: Final = (
    PROJECT_ROOT
    / "08_external_replication"
    / "OSF_V32D4_wrist_replication_v1"
    / "headline_metrics.json"
)
RESULTS_LOCK: Final = (
    PROJECT_ROOT
    / "08_external_replication"
    / "OSF_V32D4_wrist_replication_v1"
    / "results_lock.sha256"
)
HARMONIZATION: Final = (
    PROJECT_ROOT
    / "07_publication"
    / "external_replication_osf_v32d4_wrist_publication_harmonization.json"
)

AUTHORITY_HASHES: Final = (
    (
        PROTOCOL,
        "ec9a3fa6f196c9cb7c45ecbf41252cffa344d86c339501ba16729ab88269b065",
    ),
    (
        PLAN,
        "cda32701d1328e0efcb16042dfdbb1729a219a1b41bdbb0dad25aaa913a92e21",
    ),
    (
        HEADLINE_METRICS,
        "4013ba8419703da6a692f8f6e259ad694d6eefcf76e73c3e3fe78c65275aeac6",
    ),
    (
        RESULTS_LOCK,
        "6fd653b61a74cec60ec1cd37bf5ff1e7e660c33df085902383802fce2b693c06",
    ),
    (
        HARMONIZATION,
        "2fc272594eb34abf8be73ea26abd11b18b96f835003a98e05ea9c40126d44929",
    ),
)

TABLE_TITLE: Final = (
    "Independent external replication of validation-design sensitivity in "
    "OSF V32D4 wrist spectra"
)
UNIT_KEY: Final = "mmol/L (mg/dL)"
TABLE_MARKDOWN: Final = """| Analysis set | Participants | Retained spectra | EXT-PD PB-MAE | EXT-PD PB-RMSE | EXT-SL PB-MAE | EXT-SL PB-RMSE | D_MAE | D_RMSE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Primary full-training | 45 | 353 | 3.004 (54.075502573771196) | 3.934 (70.80447449651439) | 2.080 (37.4457683370608) | 2.832 (50.98312976712395) | 0.924 (16.629734236710398); conditional 95% interval 0.568–1.283 (10.217286144479983–23.101120630292307) | 1.101 (19.82134472939044); conditional 95% interval 0.612–1.518 (11.015518362377797–27.321928069699915) |
| Matched-training-count sensitivity | 45 | 353 | 3.065 (55.16526036428765) | 4.000 (71.99205987196531) | 2.107 (37.91880344292732) | 2.867 (51.61059140988355) | 0.958 (17.246456921360327) | 1.132 (20.381468462081763) |
| Provenance-exclusion sensitivity | 37 | 290 | 3.201 (57.62020879037933) | 4.223 (76.01022017731934) | 1.922 (34.59747261910994) | 2.567 (46.21387222016227) | 1.279 (23.022736171269386) | 1.655 (29.796347957157067) |
"""
TABLE_NOTE: Final = (
    "EXT-PD is participant-disjoint unseen-participant evaluation. EXT-SL is "
    "an intentional participant-stratified spectrum-level same-participant "
    "leakage stress test and is not a valid estimate of unseen-participant "
    "generalization. D_MAE and D_RMSE compare complete evaluation procedures, "
    "including tuning, and are not causal estimates of patient overlap alone. "
    "These are conditional participant-bootstrap uncertainty intervals based "
    "on the frozen repeated-CV predictions. They do not capture the full "
    "variability from training, tuning, or recruitment of a new cohort, and "
    "nominal population coverage is not established. mmol/L values are "
    "publication-only deterministic harmonizations obtained by division of "
    "canonical mg/dL values by 18.0; machine-readable scientific authority "
    "remains in mg/dL. No cross-dataset pooling or inference is authorized."
)

OPERATION_COUNTERS: Final = (
    ("metric_calculations", 0),
    ("conversions", 0),
    ("model_operations", 0),
    ("predictions", 0),
    ("bootstrap", 0),
    ("inference", 0),
    ("cross_dataset_calculations", 0),
)

SHA256_RE: Final = re.compile(r"[0-9a-f]{64}\Z")


class RenderError(RuntimeError):
    """Fail-closed governed-render error."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def require_audited_source_digest(value: str | None) -> str:
    if value is None or SHA256_RE.fullmatch(value) is None:
        raise RenderError(
            "--render requires --authorized-source-sha256 with exactly 64 "
            "lowercase hexadecimal characters"
        )
    return value


def authenticate_source(authorized_digest: str) -> str:
    actual = sha256_file(SOURCE)
    if actual != authorized_digest:
        raise RenderError(
            f"Executing source SHA-256 mismatch: expected {authorized_digest}, "
            f"observed {actual}"
        )
    return actual


def authenticate_authorities() -> dict[Path, str]:
    authenticated: dict[Path, str] = {}
    for path, expected in AUTHORITY_HASHES:
        if not path.is_file():
            raise RenderError(f"Missing governed authority: {path}")
        actual = sha256_file(path)
        if actual != expected:
            raise RenderError(
                f"Governed authority SHA-256 mismatch for {path}: "
                f"expected {expected}, observed {actual}"
            )
        authenticated[path] = actual
    return authenticated


def require_canonical_text(path: Path) -> str:
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raise RenderError(f"UTF-8 BOM is forbidden in governed text: {path}")
    if b"\r" in raw or not raw.endswith(b"\n"):
        raise RenderError(f"Governed text is not canonical LF with terminal LF: {path}")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise RenderError(f"Governed text is not valid UTF-8: {path}") from exc


def validate_protocol_table_contract(protocol_text: str) -> None:
    exact_title = f"### 4.1 Title\n\n**{TABLE_TITLE}**"
    exact_unit_rule = "must state exactly: **mmol/L (mg/dL)**"
    exact_note = f"> {TABLE_NOTE}"
    required_fragments = (
        exact_title,
        TABLE_MARKDOWN,
        exact_unit_rule,
        exact_note,
        "No new external figure is authorized.",
        "No supplementary Table S2 is authorized.",
        "the COMPLETE_AND_LOCKED Predicted-vs-Reference figure",
        "every other already frozen publication artifact.",
    )
    missing = [fragment for fragment in required_fragments if fragment not in protocol_text]
    if missing:
        raise RenderError(
            "Authenticated protocol does not contain the exact frozen Table 4 "
            f"contract; missing fragment count: {len(missing)}"
        )


def validate_output_boundary() -> None:
    expected = (
        PROJECT_ROOT
        / "07_publication"
        / "tables"
        / "table_4_external_replication_validation_design.md"
    )
    if OUTPUT != expected:
        raise RenderError("Internal output-path contract differs from the frozen path")
    if not OUTPUT.parent.is_dir():
        raise RenderError(f"Governed output directory is absent: {OUTPUT.parent}")
    if OUTPUT.parent.resolve() != expected.parent.resolve():
        raise RenderError("Governed output parent resolves outside the frozen directory")
    if os.path.lexists(OUTPUT):
        raise RenderError(f"Refusing to overwrite existing output: {OUTPUT}")


def provenance_comment(authorized_source_sha256: str) -> str:
    authority_lines = "\n".join(
        f"authority_sha256: {digest}  {path.relative_to(PROJECT_ROOT).as_posix()}"
        for path, digest in AUTHORITY_HASHES
    )
    counter_lines = "\n".join(
        f"operation_counter_{name}: {value}" for name, value in OPERATION_COUNTERS
    )
    return (
        "<!--\n"
        "GOVERNED_TABLE4_PROVENANCE\n"
        f"authorized_renderer_source_sha256: {authorized_source_sha256}\n"
        f"{authority_lines}\n"
        f"{counter_lines}\n"
        "protected_publication_artifacts_modified: 0\n"
        "END_GOVERNED_TABLE4_PROVENANCE\n"
        "-->\n"
    )


def render_bytes(authorized_source_sha256: str) -> bytes:
    text = (
        f"# {TABLE_TITLE}\n\n"
        f"Unit convention: **{UNIT_KEY}**\n\n"
        f"{TABLE_MARKDOWN}\n"
        f"Note: {TABLE_NOTE}\n\n"
        f"{provenance_comment(authorized_source_sha256)}"
    )
    data = text.encode("utf-8")
    if data.startswith(b"\xef\xbb\xbf") or b"\r" in data or not data.endswith(b"\n"):
        raise RenderError("Internal output serialization violates UTF-8/LF contract")
    return data


def reauthenticate_before_write(
    authorized_source_sha256: str,
    initially_authenticated: dict[Path, str],
) -> None:
    if sha256_file(SOURCE) != authorized_source_sha256:
        raise RenderError("Executing source changed after initial authentication")
    for path, initial_digest in initially_authenticated.items():
        if sha256_file(path) != initial_digest:
            raise RenderError(f"Governed authority changed before publication: {path}")


def write_exclusive_binary(path: Path, data: bytes) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    descriptor = os.open(path, flags, 0o600)
    try:
        position = 0
        while position < len(data):
            written = os.write(descriptor, data[position:])
            if written <= 0:
                raise RenderError("Binary output write made no forward progress")
            position += written
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def execute_render(authorized_source_sha256: str) -> None:
    authenticated = authenticate_authorities()
    protocol_text = require_canonical_text(PROTOCOL)
    validate_protocol_table_contract(protocol_text)
    validate_output_boundary()
    data = render_bytes(authorized_source_sha256)
    reauthenticate_before_write(authorized_source_sha256, authenticated)
    validate_output_boundary()
    write_exclusive_binary(OUTPUT, data)
    observed = OUTPUT.read_bytes()
    if observed != data:
        raise RenderError("Published Table 4 bytes differ from the governed payload")
    if any(value != 0 for _, value in OPERATION_COUNTERS):
        raise RenderError("An operation counter violates the zero-operation contract")
    print("TABLE 4 GOVERNED RENDER")
    print("Status: PASS")
    print(f"Output: {OUTPUT}")
    print(f"Output SHA-256: {hashlib.sha256(observed).hexdigest()}")
    for name, value in OPERATION_COUNTERS:
        print(f"{name}: {value}")
    print("Protected frozen publication artifacts modified: 0")
    print("STOP.")


def parse_arguments(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Render the frozen external-replication publication Table 4."
    )
    parser.add_argument(
        "--render",
        action="store_true",
        help="Explicitly invoke the separately authorized governed render.",
    )
    parser.add_argument(
        "--authorized-source-sha256",
        help="Externally supplied SHA-256 of the independently audited source.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_arguments(sys.argv[1:] if argv is None else argv)
    if not args.render:
        return 0
    try:
        authorized_source_sha256 = require_audited_source_digest(
            args.authorized_source_sha256
        )
        authenticate_source(authorized_source_sha256)
        execute_render(authorized_source_sha256)
    except (OSError, RenderError) as exc:
        print(f"Status: FAIL\n{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
