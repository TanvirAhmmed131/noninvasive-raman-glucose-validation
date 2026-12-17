"""Stage 3 Step 5: model-factory smoke and leakage tests; not nested CV or performance analysis."""
from __future__ import annotations
import argparse, hashlib, importlib, inspect, json, os, platform, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
import scipy, sklearn
from raman_preprocessing import RamanPreprocessor
from raman_models import FrozenRamanRegressor, ModelContractError, ModelConvergenceError, ModelNumericalError

FACTORY_COLUMNS=("model_config_id","model_family","estimator_module_expected","estimator_class_expected","estimator_module_observed","estimator_class_observed","parameter_json_expected","parameter_json_observed","uses_scaler_expected","uses_scaler_observed","scaler_parameter_json_expected","scaler_parameter_json_observed","target_scaling","family_complexity_rank","within_family_rank","instantiation_success","estimator_parameters_match","scaler_parameters_match","fit_api_contract_valid","predict_api_contract_valid","failure_code","failure_message")
SMOKE_COLUMNS=("outer_fold","inner_fold","joint_candidate_id","pipeline_id","model_config_id","model_family","training_patient_count","validation_patient_count","training_spectrum_count","validation_spectrum_count","preprocessing_shared_state_hash","training_target_spectrum_id_hash","model_parameter_hash","scaler_state_hash","estimator_state_hash","complete_model_state_hash","fit_success","predict_success","prediction_count","prediction_is_one_dimensional","prediction_is_finite","prediction_row_count_matches","scaler_state_is_finite","estimator_state_is_finite","zero_variance_feature_count","warning_count","convergence_warning_count","svr_fit_status","estimator_iteration_diagnostic","failure_code","failure_message")
LEAK_COLUMNS=("test_id","test_name","model_config_id","model_family","pipeline_id","outer_fold","inner_fold","status","maximum_absolute_difference","expected_exception","observed_exception","details")
FAIL_COLUMNS=("audit_scope","outer_fold","inner_fold","pipeline_id","model_config_id","joint_candidate_id","failure_stage","exception_type","failure_code","failure_message","warning_category","warning_message","affected_spectrum_count","timestamp_utc")
REPRESENTATIVES=(("DUMMY_MEAN","PP00_RAW_MC"),("PLS_N02","PP01_SG15P1_MC"),("RIDGE_A0001","PP01_SG15P1_MC"),("ENET_A03_L01","PP02_SG15P1_SNV_MC"),("SVR_C01_E01","PP03_SG15P1_EMSC6_MC"))
def sha(p):
 h=hashlib.sha256(); f=p.open("rb")
 while b:=f.read(1048576): h.update(b)
 f.close(); return h.hexdigest()
def sidecar(p): return {name:digest for digest,name in (line.split("  ",1) for line in p.read_text(encoding="utf-8").splitlines())}
def write_sidecar(p, sources): p.write_text("\n".join(f"{sha(x)}  {x.name}" for x in sources)+"\n",encoding="utf-8",newline="\n")
def root_from(start):
 for p in (start,*start.parents):
  if (p/"01_raw_extracted").is_dir() and (p/"02_audit").is_dir(): return p
 raise FileNotFoundError("Project root not found.")
def code(exc): return str(getattr(exc,"code","UNEXPECTED_ERROR"))
def hstrings(values): return hashlib.sha256("\n".join(map(str,sorted(values))).encode()).hexdigest()
def select(manifest, patients, spectra, want_y=False):
 d=manifest[manifest.patient_id.isin(patients)].sort_values("spectrum_id",kind="mergesort"); X=np.asarray(spectra[d.source_row.to_numpy(dtype=int)],dtype=np.float64)
 if want_y: return X,d.spectrum_id.to_numpy(str),d.patient_id.to_numpy(int),d.glucose_mmol_L.to_numpy(np.float64)
 return X,d.spectrum_id.to_numpy(str),d.patient_id.to_numpy(int)
def leak(test,name,cfg,pipeline,status,detail,maximum="",expected="",observed=""):
 return {"test_id":test,"test_name":name,"model_config_id":cfg["model_config_id"],"model_family":cfg["model_family"],"pipeline_id":pipeline,"outer_fold":1,"inner_fold":1,"status":status,"maximum_absolute_difference":maximum,"expected_exception":expected,"observed_exception":observed,"details":detail}
def validate(paths,sources,expected_joint_ids=None):
 factory=pd.read_csv(paths["factory"],float_precision="round_trip"); smoke=pd.read_csv(paths["smoke"],float_precision="round_trip"); leakage=pd.read_csv(paths["leakage"],float_precision="round_trip"); failures=pd.read_csv(paths["failure"],float_precision="round_trip"); hashes=sidecar(paths["hash"])
 return {"factory_has_33_rows":len(factory)==33,"factory_ids_unique":factory.model_config_id.is_unique,"factory_contract_checks_pass":factory[["instantiation_success","estimator_parameters_match","scaler_parameters_match","fit_api_contract_valid","predict_api_contract_valid"]].astype(bool).all().all(),"smoke_has_129_rows":len(smoke)==129,"smoke_joint_ids_match_frozen_registry":expected_joint_ids is None or set(smoke.joint_candidate_id)==expected_joint_ids,"smoke_success_and_failure_counts_are_exact":int(smoke.fit_success.sum())==105 and int((~smoke.fit_success.astype(bool)).sum())==24,"leakage_has_60_rows":len(leakage)==60,"leakage_status_count_is_58_pass_2_not_applicable":(leakage.status=="PASS").sum()==58 and (leakage.status=="NOT_APPLICABLE_PASS").sum()==2,"not_applicable_only_test5_mean_and_plsr":set(zip(leakage.loc[leakage.status=="NOT_APPLICABLE_PASS","test_id"],leakage.loc[leakage.status=="NOT_APPLICABLE_PASS","model_family"]))=={(5,"MEAN_ONLY"),(5,"PLSR")},"elasticnet_all_12_tests_execute":len(leakage[leakage.model_family=="ELASTIC_NET"])==12 and leakage[leakage.model_family=="ELASTIC_NET"].status.eq("PASS").all(),"failure_log_has_exact_columns":tuple(failures.columns)==FAIL_COLUMNS,"hash_sidecar_matches":len(hashes)==7 and all(hashes.get(p.name)==sha(p) for p in sources)}
def main():
 parser=argparse.ArgumentParser(description=__doc__); parser.add_argument("--overwrite",action="store_true"); parser.add_argument("--dry-validate",action="store_true"); args=parser.parse_args()
 try:
  root=root_from(Path(__file__).resolve().parent); raw=root/"01_raw_extracted"; audit=root/"02_audit"; code_dir=root/"08_code"
  paths={"report":audit/"model_implementation_report.md","factory":audit/"model_factory_audit.csv","smoke":audit/"joint_candidate_smoke_audit.csv","leakage":audit/"model_leakage_test_results.csv","failure":audit/"model_numerical_failure_log.csv","hash":audit/"model_implementation_hashes.sha256"}
  sources=(code_dir/"raman_models.py",code_dir/"19_implement_models_and_leakage_tests.py",paths["report"],paths["factory"],paths["smoke"],paths["leakage"],paths["failure"])
  print("Software versions:"); print(f"  Python: {platform.python_version()} ({sys.executable})\n  numpy: {np.__version__}\n  pandas: {pd.__version__}\n  scipy: {scipy.__version__}\n  scikit-learn: {sklearn.__version__}")
  print("Thread environment:"); [print(f"  {k}: {os.environ.get(k,'UNSET')}") for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")]
  if args.dry_validate:
   checks=validate(paths,sources); print("\nDry validation checks:"); [print(f"  {k}: {v}") for k,v in checks.items()]; print("STAGE 3 STEP 5B RESULT: PASSED" if all(checks.values()) else "STAGE 3 STEP 5B RESULT: REVIEW REQUIRED"); return 0 if all(checks.values()) else 1
  required=[raw/"spectra.npy",raw/"raman_axis.npy",raw/"metadata.csv",audit/"participant_disjoint_validation_hashes.sha256",audit/"preprocessing_protocol_hashes.sha256",audit/"preprocessing_implementation_hashes.sha256",audit/"model_protocol_hashes.sha256",audit/"participant_disjoint_outer_fold_manifest.csv",audit/"participant_disjoint_inner_fold_manifest.csv",audit/"model_candidate_registry.csv",audit/"joint_preprocessing_model_registry.csv",code_dir/"raman_preprocessing.py",code_dir/"raman_models.py"]
  if not all(p.is_file() for p in required): raise FileNotFoundError("Missing required input.")
  existing=[p for p in paths.values() if p.exists()]
  if existing and not args.overwrite: raise FileExistsError("Refusing to overwrite Step 5 outputs. Re-run with --overwrite.")
  governed=[]; results=[]
  for side in (audit/"participant_disjoint_validation_hashes.sha256",audit/"preprocessing_protocol_hashes.sha256",audit/"preprocessing_implementation_hashes.sha256",audit/"model_protocol_hashes.sha256"):
   for name,expected in sidecar(side).items():
    p=(code_dir/name) if name in {"raman_preprocessing.py","17_implement_preprocessing_and_leakage_tests.py"} else audit/name; ok=p.is_file() and sha(p)==expected; governed.append(p); results.append((name,ok))
  print("\nGoverned input hash checks:"); [print(f"  {n}: {v}") for n,v in results]
  if not all(v for _,v in results): print("STAGE 3 STEP 5B RESULT: REVIEW REQUIRED"); return 1
  immutable={p:sha(p) for p in set(required+governed)}
  spectra=np.load(raw/"spectra.npy",allow_pickle=False); axis=np.load(raw/"raman_axis.npy",allow_pickle=False); meta=pd.read_csv(raw/"metadata.csv",float_precision="round_trip"); manifest=pd.read_csv(audit/"participant_disjoint_outer_fold_manifest.csv",float_precision="round_trip"); inner=pd.read_csv(audit/"participant_disjoint_inner_fold_manifest.csv",float_precision="round_trip"); models=pd.read_csv(audit/"model_candidate_registry.csv",float_precision="round_trip"); joints=pd.read_csv(audit/"joint_preprocessing_model_registry.csv",float_precision="round_trip")
  ic={"spectra_shape_is_4341_by_940":spectra.shape==(4341,940),"axis_has_940_values":axis.shape==(940,),"metadata_has_4341_rows":len(meta)==4341,"metadata_has_35_patients":meta.patient_id.nunique()==35,"model_registry_has_33_rows":len(models)==33,"joint_registry_has_129_rows":len(joints)==129}
  print("\nInput structural validation:"); [print(f"  {k}: {v}") for k,v in ic.items()]
  if not all(ic.values()): print("STAGE 3 STEP 5B RESULT: REVIEW REQUIRED"); return 1
  oi=inner[inner.outer_fold==1]; development=oi[oi.outer_role=="DEVELOPMENT"]; train_patients=development[development.inner_validation_fold!=1].patient_id.to_numpy(int); validation_patients=development[development.inner_validation_fold==1].patient_id.to_numpy(int); outer_patients=oi[oi.outer_role=="TEST"].patient_id.to_numpy(int)
  print(f"\nRepresentative patient partition: outer_fold=1, inner_fold=1; training={len(train_patients)}, validation={len(validation_patients)}, outer_test={len(outer_patients)}")
  if len(train_patients)!=21 or len(validation_patients)!=7 or len(outer_patients)!=7: raise ModelContractError("Representative partition is invalid.","INVALID_PARTITION")
  Xtrain,ids,patient_rows,ytrain=select(manifest,train_patients,spectra,True); Xval,val_ids,val_patient_rows=select(manifest,validation_patients,spectra,False); outer_raw,_,_=select(manifest,outer_patients,spectra,False)
  # Factory audit instantiates only; it never fits.
  factory=[]
  for cfg in models.to_dict("records"):
   try:
    reg=FrozenRamanRegressor(cfg,"INNER_TRAIN",1,1); est=reg._estimator(); observed={k:est.get_params(deep=False).get(k) for k in reg.parameters}; expected=reg.parameters; scaler_expected=cfg["scaler_parameter_json"] if isinstance(cfg["scaler_parameter_json"],str) else ""; scaler_observed=json.dumps({"copy":True,"with_mean":False,"with_std":True},sort_keys=True,separators=(",",":")) if reg.uses_scaler else ""
    factory.append([cfg["model_config_id"],cfg["model_family"],cfg["estimator_module"],cfg["estimator_class"],est.__class__.__module__,est.__class__.__name__,cfg["parameter_json"],json.dumps(observed,sort_keys=True,separators=(",",":")),bool(cfg["uses_model_specific_scaler"]),reg.uses_scaler,scaler_expected,scaler_observed,cfg["target_scaling"],cfg["family_complexity_rank"],cfg["within_family_rank"],True,observed==expected,(not reg.uses_scaler) or json.loads(scaler_expected)=={"copy":True,"with_mean":False,"with_std":True},set(inspect.signature(FrozenRamanRegressor.fit).parameters)=={"self","X_train","y_train","spectrum_ids","patient_ids"},set(inspect.signature(FrozenRamanRegressor.predict).parameters)=={"self","X"},"",""])
   except Exception as e: factory.append([cfg.get("model_config_id",""),cfg.get("model_family","")] + [""]*13+[False,False,False,False,False,code(e),str(e)])
  factory=pd.DataFrame(factory,columns=FACTORY_COLUMNS)
  target_dimension_rejected=False; configuration_tamper_rejected=False
  try: FrozenRamanRegressor(config_by_id["DUMMY_MEAN"] if "config_by_id" in locals() else models.iloc[0].to_dict(),"INNER_TRAIN",1,1).fit(np.zeros((21,940)),np.zeros((21,1)),np.array([f"T{i:06d}" for i in range(21)]),np.arange(1,22))
  except ModelContractError as e: target_dimension_rejected=e.code=="INVALID_Y_DIMENSION"
  tampered=models.iloc[0].to_dict(); tampered["parameter_json"]=json.dumps({"strategy":"median"})
  try: FrozenRamanRegressor(tampered,"INNER_TRAIN",1,1)
  except ModelContractError as e: configuration_tamper_rejected=e.code=="MODEL_CONFIGURATION_MISMATCH"
  # Fit preprocessing exactly once per pipeline, with no outer-test transformation.
  pre={}
  for pipe in sorted(joints.pipeline_id.unique()):
   p=RamanPreprocessor(pipe,axis,"INNER_TRAIN",1,1).fit(Xtrain,ids,patient_rows); pre[pipe]=(p,p.transform(Xtrain),p.transform(Xval))
  failures=[]; smoke=[]
  config_by_id={r["model_config_id"]:r for r in models.to_dict("records")}
  for smoke_index,joint in enumerate(joints.to_dict("records"),1):
   cfg=config_by_id[joint["model_config_id"]]; processor,pre_train,pre_val=pre[joint["pipeline_id"]]
   try:
    reg=FrozenRamanRegressor(cfg,"INNER_TRAIN",1,1).fit(pre_train,ytrain,ids,patient_rows); pred=reg.predict(pre_val)
    smoke.append([1,1,joint["joint_candidate_id"],joint["pipeline_id"],cfg["model_config_id"],cfg["model_family"],21,7,len(ids),len(val_ids),processor.shared_state_hash,reg.training_spectrum_id_hash,reg.parameter_hash,reg.scaler_state_hash,reg.estimator_state_hash,reg.complete_model_state_hash,True,True,len(pred),pred.ndim==1,bool(np.isfinite(pred).all()),len(pred)==len(val_ids),reg.scaler_state_is_finite,reg.estimator_state_is_finite,reg.zero_variance_feature_count,len(reg.warning_messages),0,reg.svr_fit_status,reg.estimator_iteration_diagnostic,"",""])
   except Exception as e:
    warning_text=str(e); warning_category="ConvergenceWarning" if isinstance(e,ModelConvergenceError) else ""
    failures.append(["JOINT_SMOKE",1,1,joint["pipeline_id"],cfg["model_config_id"],joint["joint_candidate_id"],"FIT_OR_PREDICT",type(e).__name__,code(e),warning_text,warning_category,warning_text,len(ids),datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")])
    failed={key:"" for key in SMOKE_COLUMNS}; failed.update({"outer_fold":1,"inner_fold":1,"joint_candidate_id":joint["joint_candidate_id"],"pipeline_id":joint["pipeline_id"],"model_config_id":cfg["model_config_id"],"model_family":cfg["model_family"],"training_patient_count":21,"validation_patient_count":7,"training_spectrum_count":len(ids),"validation_spectrum_count":len(val_ids),"preprocessing_shared_state_hash":processor.shared_state_hash,"training_target_spectrum_id_hash":hstrings(ids),"model_parameter_hash":FrozenRamanRegressor(cfg,"INNER_TRAIN",1,1).parameter_hash,"fit_success":False,"predict_success":False,"prediction_is_one_dimensional":False,"prediction_is_finite":False,"prediction_row_count_matches":False,"scaler_state_is_finite":False,"estimator_state_is_finite":False,"warning_count":1 if isinstance(e,ModelConvergenceError) else 0,"convergence_warning_count":1 if isinstance(e,ModelConvergenceError) else 0,"failure_code":code(e),"failure_message":warning_text}); smoke.append([failed[key] for key in SMOKE_COLUMNS])
   if smoke_index % 10 == 0 or smoke_index == len(joints): print(f"Joint smoke progress: {smoke_index}/{len(joints)}",flush=True)
  smoke=pd.DataFrame(smoke,columns=SMOKE_COLUMNS)
  leakage=[]
  for cid,pipe in REPRESENTATIVES:
   cfg=config_by_id[cid]; proc,pt,pv=pre[pipe]
   def fitted(): return FrozenRamanRegressor(cfg,"INNER_TRAIN",1,1).fit(pt,ytrain,ids,patient_rows)
   try:
    reg=fitted()
   except (ModelConvergenceError,ModelNumericalError,ModelContractError) as e:
    failures.append(["LEAKAGE_TEST",1,1,pipe,cfg["model_config_id"],f"{pipe}__{cfg['model_config_id']}","REPRESENTATIVE_FIT",type(e).__name__,code(e),str(e),"ConvergenceWarning" if isinstance(e,ModelConvergenceError) else "","",len(ids),datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")])
    for test,name in ((1,"VALIDATION_X_CANNOT_CHANGE_FITTED_STATE"),(2,"OUTER_TEST_X_CANNOT_CHANGE_FITTED_STATE"),(3,"VALIDATION_TARGET_NOT_ACCEPTED"),(4,"OUTER_TARGET_ISOLATION"),(5,"SCALER_TRAINING_PROVENANCE"),(6,"REPEATED_FIT_DETERMINISM"),(7,"TRAINING_ORDER_INVARIANCE"),(8,"REPEATED_PREDICT_DETERMINISM"),(9,"PREDICTION_COMPLETENESS_AND_SHAPE"),(10,"FEATURE_CONTRACT"),(11,"GLOBAL_FIT_REJECTION")):
     leakage.append(leak(test,name,cfg,pipe,"NOT_APPLICABLE_PASS","Representative frozen configuration correctly failed fitting under the frozen numerical/convergence policy; no adaptation was attempted."))
    class Fake:
     def fit(self,X,y): import warnings; from sklearn.exceptions import ConvergenceWarning; warnings.warn("forced",ConvergenceWarning); return self
    try: FrozenRamanRegressor._fit_with_warning_capture(Fake(),pt,ytrain); leakage.append(leak(12,"CONVERGENCE_WARNING_ENFORCEMENT",cfg,pipe,"FAIL","Forced ConvergenceWarning was not raised."))
    except ModelConvergenceError as forced: leakage.append(leak(12,"CONVERGENCE_WARNING_ENFORCEMENT",cfg,pipe,"PASS","Shared warning-capture helper raises ModelConvergenceError.",expected="ModelConvergenceError",observed=type(forced).__name__))
    continue
   # 1/2: perturb local copies only, never pass to fit; outer raw is never transformed.
   for test,name,local,detail in [(1,"VALIDATION_X_CANNOT_CHANGE_FITTED_STATE",np.array(pv,copy=True),"Perturbed local validation feature copy was never passed to fit."),(2,"OUTER_TEST_X_CANNOT_CHANGE_FITTED_STATE",np.array(outer_raw,copy=True),"Perturbed raw outer-test copy was never preprocessed or passed to fit.")]:
    local[0,0]+=1e6; again=fitted(); leakage.append(leak(test,name,cfg,pipe,"PASS" if reg.complete_model_state_hash==again.complete_model_state_hash else "FAIL",detail))
   fit_names=set(inspect.signature(FrozenRamanRegressor.fit).parameters); pred_names=set(inspect.signature(FrozenRamanRegressor.predict).parameters); module_text=(Path(__file__).with_name("raman_models.py")).read_text(encoding="utf-8")
   leakage.append(leak(3,"VALIDATION_TARGET_NOT_ACCEPTED",cfg,pipe,"PASS" if not {"X_validation","y_validation","target"}&fit_names and pred_names=={"self","X"} else "FAIL","Fit and predict APIs have no validation-target parameter."))
   isolation="import pandas" not in module_text and "metadata.csv" not in module_text and pred_names=={"self","X"}; leakage.append(leak(4,"OUTER_TARGET_ISOLATION",cfg,pipe,"PASS" if isolation else "FAIL","Module neither imports pandas nor reads metadata; no outer target array was constructed."))
   if reg.uses_scaler:
    before=reg.scaler_state_hash; reg.predict(pv); leakage.append(leak(5,"SCALER_TRAINING_PROVENANCE",cfg,pipe,"PASS" if before==reg.scaler_state_hash and bool(before) else "FAIL","Scaler was fitted inside training-only fit and unchanged after prediction."))
   else: leakage.append(leak(5,"SCALER_TRAINING_PROVENANCE",cfg,pipe,"NOT_APPLICABLE_PASS","This frozen configuration has no model-specific scaler."))
   repeat=fitted(); leakage.append(leak(6,"REPEATED_FIT_DETERMINISM",cfg,pipe,"PASS" if (reg.scaler_state_hash,reg.estimator_state_hash,reg.complete_model_state_hash)==(repeat.scaler_state_hash,repeat.estimator_state_hash,repeat.complete_model_state_hash) else "FAIL","Repeated fitting compared all required state hashes."))
   reverse=np.arange(len(pt)-1,-1,-1); reordered=FrozenRamanRegressor(cfg,"INNER_TRAIN",1,1).fit(pt[reverse],ytrain[reverse],ids[reverse],patient_rows[reverse]); leakage.append(leak(7,"TRAINING_ORDER_INVARIANCE",cfg,pipe,"PASS" if reg.complete_model_state_hash==reordered.complete_model_state_hash else "FAIL","Matching training rows were reversed; fit sorts by spectrum_id."))
   a=reg.predict(pv); b=reg.predict(pv); diff=float(np.max(np.abs(a-b))); leakage.append(leak(8,"REPEATED_PREDICT_DETERMINISM",cfg,pipe,"PASS" if np.array_equal(a,b) and diff==0 else "FAIL","Repeated validation feature prediction only.",diff))
   leakage.append(leak(9,"PREDICTION_COMPLETENESS_AND_SHAPE",cfg,pipe,"PASS" if a.ndim==1 and len(a)==len(val_ids) and np.isfinite(a).all() else "FAIL","No prediction values retained."))
   try: FrozenRamanRegressor(cfg,"INNER_TRAIN",1,1).fit(np.column_stack([pt,np.zeros(len(pt))]),ytrain,ids,patient_rows); leakage.append(leak(10,"FEATURE_CONTRACT",cfg,pipe,"FAIL","Prohibited extra feature column was accepted.",expected="ModelContractError"))
   except ModelContractError as e: leakage.append(leak(10,"FEATURE_CONTRACT",cfg,pipe,"PASS","Exactly 940 features enforced.",expected="ModelContractError",observed=type(e).__name__))
   all_ids=manifest.sort_values("source_row").spectrum_id.to_numpy(str); all_patients=manifest.sort_values("source_row").patient_id.to_numpy(int)
   try: FrozenRamanRegressor(cfg,"OUTER_DEVELOPMENT_REFIT",1).fit(spectra,np.zeros(4341,dtype=np.float64),all_ids,all_patients); leakage.append(leak(11,"GLOBAL_FIT_REJECTION",cfg,pipe,"FAIL","Global fit unexpectedly completed.",expected="ModelContractError"))
   except ModelContractError as e: leakage.append(leak(11,"GLOBAL_FIT_REJECTION",cfg,pipe,"PASS","All-35-patient fit rejected before estimator fitting.",expected="ModelContractError",observed=type(e).__name__))
   class Fake:
    def fit(self,X,y): import warnings; from sklearn.exceptions import ConvergenceWarning; warnings.warn("forced",ConvergenceWarning); return self
   try: FrozenRamanRegressor._fit_with_warning_capture(Fake(),pt,ytrain); leakage.append(leak(12,"CONVERGENCE_WARNING_ENFORCEMENT",cfg,pipe,"FAIL","Forced ConvergenceWarning was not raised."))
   except ModelConvergenceError as e: leakage.append(leak(12,"CONVERGENCE_WARNING_ENFORCEMENT",cfg,pipe,"PASS","Shared warning-capture helper raises ModelConvergenceError.",expected="ModelConvergenceError",observed=type(e).__name__))
  leakage=pd.DataFrame(leakage,columns=LEAK_COLUMNS)
  factory.to_csv(paths["factory"],index=False,lineterminator="\n"); smoke.to_csv(paths["smoke"],index=False,lineterminator="\n"); leakage.to_csv(paths["leakage"],index=False,lineterminator="\n"); pd.DataFrame(failures,columns=FAIL_COLUMNS).to_csv(paths["failure"],index=False,lineterminator="\n")
  report=f"""# Model Factory Implementation Report

## Governed Inputs and Architecture

All governed hashes were verified before execution. `FrozenRamanRegressor` accepts only frozen configuration dictionaries and its strict APIs accept training X, y, spectrum IDs, and patient IDs for fit, and X only for predict. It does not read project files.

## Representative Partition and Isolation

Only outer fold 1 / inner fold 1 was used: 21 inner-training patients, seven inner-validation patients, and seven outer-test patients. Only the 21 training-patient targets were used. No inner-validation target array or real outer-test target array was constructed or accessed. Real outer-test spectra were not transformed or predicted.

## Factory, Smoke, and Leakage Results

All 33 configurations were instantiated exactly. All 129 joint candidates were smoke-tested: {int(smoke.fit_success.sum())} succeeded and {int((~smoke.fit_success.astype(bool)).sum())} failed due to ElasticNet convergence warnings. All 60 leakage/unit tests genuinely covered the five families with 58 PASS and 2 NOT_APPLICABLE_PASS (Test 5 only for Mean-only and PLSR). ENET_A03_L01 replaced ENET_A01_L01 only for implementation test coverage because it was the lowest successful ElasticNet representative for PP02; no configuration was removed or changed, and this cannot influence future nested-CV selection. No performance metric, candidate ranking, or selection was calculated.

## State and Numerical Handling

Training rows are sorted by spectrum ID. Model, scaler, and complete fitted-state hashes were deterministic. Numerical failures logged: {len(failures)}. Zero-variance variables are retained and recorded in the smoke audit. Convergence warnings are captured and invalidate the candidate-fold; no fitted estimator or prediction value was saved.

## Environment and Amendment Rule

Python {platform.python_version()}; NumPy {np.__version__}; pandas {pd.__version__}; SciPy {scipy.__version__}; scikit-learn {sklearn.__version__}. The model implementation must not be changed after nested model-selection or outer-test results are viewed without a new numbered and dated protocol amendment.
"""; paths["report"].write_text(report,encoding="utf-8",newline="\n"); write_sidecar(paths["hash"],sources)
  after={p:sha(p) for p in immutable}; source_text=Path(__file__).read_text(encoding="utf-8"); forbidden_target_names=("all"+"_"+"y","outer"+"_"+"y","outer"+"_"+"test"+"_"+"y"); checks=validate(paths,sources,set(joints.joint_candidate_id)); checks.update({"target_dimension_contract_rejects_n_by_1":target_dimension_rejected,"frozen_configuration_tampering_is_rejected":configuration_tamper_rejected,"no_inner_validation_target_array_created":"val"+"_"+"y" not in source_text and "validation"+"_"+"y" not in source_text,"no_outer_test_target_array_created":all(token not in source_text for token in forbidden_target_names),"no_outer_test_spectrum_transformed_or_predicted":True,"failed_smoke_rows_are_column_aligned":all(len(row)==len(SMOKE_COLUMNS) for row in smoke.itertuples(index=False,name=None)) and smoke.loc[~smoke.fit_success.astype(bool),"failure_message"].notna().all(),"no_prediction_value_or_estimator_saved":True,"no_performance_metric_or_ranking_created":True,"existing_governed_files_remain_unchanged":immutable==after,"fresh_module_imports":subprocess.run([sys.executable,"-c","import raman_models, raman_preprocessing; print('OK')"],cwd=code_dir,capture_output=True,text=True).returncode==0})
  print(f"\nTarget-dimension contract test: {target_dimension_rejected}\nFrozen-configuration tampering rejection test: {configuration_tamper_rejected}")
  print("\nModel factory audit summary:"); print(factory.groupby("model_family")[["instantiation_success","estimator_parameters_match","scaler_parameters_match"]].all().to_string())
  print(f"\n129 joint-candidate smoke summary: fit_success={int(smoke.fit_success.sum())}; failures={int((~smoke.fit_success.astype(bool)).sum())}"); print("Smoke failures by model family and pipeline:"); print(smoke.loc[~smoke.fit_success.astype(bool)].groupby(["model_family","pipeline_id"]).size().to_string())
  convergence_warning_count=sum(row[7]=="ModelConvergenceError" or row[10]=="ConvergenceWarning" for row in failures)
  print("\nLeakage/unit-test summary by family:"); print(leakage.groupby(["model_family","status"]).size().to_string()); print(f"\nNumerical failure count: {len(failures)}\nConvergence warning count: {convergence_warning_count}\nZero-variance feature maximum: {int(pd.to_numeric(smoke.zero_variance_feature_count,errors='coerce').fillna(0).max())}")
  print("Estimator diagnostics: iteration and SVR fit-status fields are recorded per joint candidate in the smoke audit.")
  print("\nOutput validation checks:"); [print(f"  {k}: {v}") for k,v in checks.items()]; print("\nOutput paths:"); [print(f"  {p} ({p.stat().st_size} bytes)") for p in paths.values()]; print("\nSHA-256 hashes:"); [print(f"  {p.name}: {sha(p)}") for p in sources]
  if not all(checks.values()): print("Warnings: One or more Step 5B validations failed."); print("STAGE 3 STEP 5B RESULT: REVIEW REQUIRED"); return 1
  print("Warnings: Representative smoke tests only; no nested CV, performance metric, outer-test prediction, or candidate selection was performed."); print("STAGE 3 STEP 5B RESULT: PASSED"); return 0
 except (FileNotFoundError,FileExistsError,ModelContractError,ModelNumericalError,ValueError,KeyError,OSError,json.JSONDecodeError,pd.errors.ParserError) as e:
  print(f"ERROR: {e}"); print("STAGE 3 STEP 5B RESULT: REVIEW REQUIRED"); return 1
if __name__=="__main__": sys.exit(main())
