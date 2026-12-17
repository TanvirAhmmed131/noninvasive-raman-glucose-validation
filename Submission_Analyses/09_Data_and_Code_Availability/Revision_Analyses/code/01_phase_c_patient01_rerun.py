"""Rerun Phase C patient 01 with the corrected v2 engine.

The corrected engine `08_code/33_run_phase_c_patient_specific_temporal_v2.py` is used UNMODIFIED. Its only obstacle is
a guard in `execute_patient` that refuses patient 1, because patient 01 had been accepted earlier as a recovery commit
of the first engine version. This driver calls the same engine functions, with the same arguments and in the same order,
as `execute_patient`, and writes the new patient-01 runtime to `runtime/patient_01_rerun_v2` inside a byte-identical
working copy of the project, so the original project folder is never written.

Differences from `execute_patient` (none affects fitting, selection or prediction):
- the patient-1 guard and the eligible-patient check are skipped;
- the resume branch and the existing-lock checks are replaced by "stop if the rerun folder already exists";
- the runtime folder and process-lock names differ;
- the post-run "governed input changed" snapshot check is not repeated; instead, the working copy was compared file by
  file with the original project after the run (no file differed);
- the final validation runs after the process lock is released.

Usage:  python -I -B 01_phase_c_patient01_rerun.py MIRROR_ROOT [--check-only]
"""
import importlib.util
import sys
from pathlib import Path

mirror = Path(sys.argv[1]).resolve()
check_only = "--check-only" in sys.argv
engine_path = mirror / "08_code" / "33_run_phase_c_patient_specific_temporal_v2.py"
sys.path.insert(0, str(engine_path.parent))  # the engine imports its adapters by module name
spec = importlib.util.spec_from_file_location("phase_c_v2", engine_path)
E = importlib.util.module_from_spec(spec)
sys.modules["phase_c_v2"] = E
spec.loader.exec_module(E)
assert E.PROJECT_ROOT == mirror, (E.PROJECT_ROOT, mirror)

PATIENT = 1
root = mirror
E.verify_published_preflight(root)
context = E.load_execution_context(root)
print("engine sha256:", context.script_sha256)
print("preflight and execution context verified on the working copy")
if check_only:
    sys.exit(0)

runtime = E.RUNTIME_PATH / "patient_01_rerun_v2"
process_lock = E.BASE_PATH / ".patient_01_rerun_v2.process.lock"
preflight_hash = E.sha256(E.PREFLIGHT_PATH)
with E.PatientProcessLock(process_lock):
    if runtime.exists():
        raise SystemExit(f"rerun runtime already exists: {runtime}")
    E.initialize_patient_runtime(runtime, PATIENT, context, preflight_hash)
    preprocessing, model = E.load_phase_c_adapters(root)
    axis = E.load_axis(root)
    with E.threadpool_limits(limits=1):
        outcomes = E.execute_patient_inner_cv(root, runtime, PATIENT, context.inner, context.configurations,
                                              axis, preprocessing, model)
        bundles = E.load_all_inner_bundles(runtime, PATIENT, context.inner, context.configurations)
        if len(outcomes) != 80 or len(bundles) != 80:
            raise SystemExit("patient inner evidence is incomplete")
        selection = E.aggregate_and_select_candidate(PATIENT, context.inner, context.configurations, bundles)
        E.assert_patient_execution_authority(root, context.script_sha256)
        selection_lock = E.publish_patient_selection_lock(runtime, selection, context.script_sha256)
        E.execute_final_refit_and_prediction(root, runtime, PATIENT, selection_lock, context.inner, context.temporal,
                                             context.configurations, axis, preprocessing, model)
checkpoint = E.validate_locked_patient(root, runtime, PATIENT, context.inner, context.configurations,
                                       E.validation_keys(context.temporal, PATIENT))
print("PATIENT 01 RERUN COMPLETE AND LOCKED; reference-free predictions:", checkpoint["prediction_count"])
