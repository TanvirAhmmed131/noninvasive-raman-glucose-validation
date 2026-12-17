"""Frozen, label-contained Raman regression model factory; it never reads project files."""
from __future__ import annotations

import hashlib
import json
import warnings

import numpy as np
from sklearn.cross_decomposition import PLSRegression
from sklearn.dummy import DummyRegressor
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import ElasticNet, Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR

N_FEATURES = 940
FIT_COUNTS = {"INNER_TRAIN": 21, "OUTER_DEVELOPMENT_REFIT": 28}
SCALER_PARAMETERS = {"copy": True, "with_mean": False, "with_std": True}

def _canonical_configurations() -> dict[str, dict]:
    records = {"DUMMY_MEAN": {"model_family":"MEAN_ONLY","estimator_module":"sklearn.dummy","estimator_class":"DummyRegressor","parameter_json":{"strategy":"mean"},"uses_model_specific_scaler":False,"scaler_parameter_json":None}}
    for n in (2,4,6,8,10,12,15,20): records[f"PLS_N{n:02d}"]={"model_family":"PLSR","estimator_module":"sklearn.cross_decomposition","estimator_class":"PLSRegression","parameter_json":{"copy":True,"max_iter":500,"n_components":n,"scale":False,"tol":1e-6},"uses_model_specific_scaler":False,"scaler_parameter_json":None}
    for label,alpha in zip(("0001","0010","0100","1000","10000","100000"),(0.01,0.1,1.0,10.0,100.0,1000.0)): records[f"RIDGE_A{label}"]={"model_family":"RIDGE","estimator_module":"sklearn.linear_model","estimator_class":"Ridge","parameter_json":{"alpha":alpha,"copy_X":True,"fit_intercept":True,"max_iter":10000,"positive":False,"solver":"lsqr","tol":1e-6},"uses_model_specific_scaler":True,"scaler_parameter_json":SCALER_PARAMETERS}
    for ai,alpha in enumerate((0.001,0.01,0.1,1.0),1):
        for li,l1 in enumerate((0.1,0.5,0.9),1): records[f"ENET_A{ai:02d}_L{li:02d}"]={"model_family":"ELASTIC_NET","estimator_module":"sklearn.linear_model","estimator_class":"ElasticNet","parameter_json":{"alpha":alpha,"copy_X":True,"fit_intercept":True,"l1_ratio":l1,"max_iter":50000,"positive":False,"precompute":False,"random_state":None,"selection":"cyclic","tol":1e-6,"warm_start":False},"uses_model_specific_scaler":True,"scaler_parameter_json":SCALER_PARAMETERS}
    for ci,c in enumerate((1.0,10.0,100.0),1):
        for ei,e in enumerate((0.1,0.5),1): records[f"SVR_C{ci:02d}_E{ei:02d}"]={"model_family":"RBF_SVR","estimator_module":"sklearn.svm","estimator_class":"SVR","parameter_json":{"C":c,"cache_size":2048,"epsilon":e,"gamma":"scale","kernel":"rbf","max_iter":-1,"shrinking":True,"tol":1e-3,"verbose":False},"uses_model_specific_scaler":True,"scaler_parameter_json":SCALER_PARAMETERS}
    return records
CANONICAL_CONFIGURATIONS = _canonical_configurations()

class ModelContractError(ValueError):
    def __init__(self, message: str, code: str = "MODEL_CONTRACT_ERROR"):
        super().__init__(message); self.code = code
class ModelNumericalError(RuntimeError):
    def __init__(self, message: str, code: str = "MODEL_NUMERICAL_ERROR"):
        super().__init__(message); self.code = code
class ModelConvergenceError(RuntimeError):
    def __init__(self, message: str, code: str = "MODEL_CONVERGENCE_WARNING"):
        super().__init__(message); self.code = code
class ModelNotFittedError(RuntimeError):
    def __init__(self): super().__init__("FrozenRamanRegressor must be fitted before predict."); self.code = "MODEL_NOT_FITTED"

def _array_hash(value: np.ndarray) -> str:
    value = np.ascontiguousarray(np.asarray(value))
    h = hashlib.sha256(); h.update(value.dtype.str.encode()); h.update(json.dumps(list(value.shape)).encode()); h.update(value.tobytes(order="C")); return h.hexdigest()
def _strings_hash(values: np.ndarray) -> str: return hashlib.sha256("\n".join(map(str, np.asarray(values).reshape(-1))).encode()).hexdigest()
def _value_hash(value: object) -> str:
    if isinstance(value, np.ndarray): return _array_hash(value)
    if isinstance(value, (np.integer, np.floating)): value = value.item()
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str, separators=(",", ":")).encode()).hexdigest()
def _finite(value: object) -> bool:
    if value is None: return True
    if isinstance(value, (str, bytes)): return True
    try: return bool(np.isfinite(np.asarray(value, dtype=float)).all())
    except (TypeError, ValueError): return True

class FrozenRamanRegressor:
    """Frozen estimator and optional scaler fitted only on its declared training data."""
    def __init__(self, model_configuration: dict, fit_stage: str, outer_fold: int, inner_fold: int | None = None):
        if not isinstance(model_configuration, dict): raise ModelContractError("model_configuration must be a frozen registry dictionary.", "INVALID_CONFIGURATION")
        required = {"model_config_id", "model_family", "estimator_module", "estimator_class", "parameter_json", "uses_model_specific_scaler"}
        if not required.issubset(model_configuration): raise ModelContractError("Incomplete frozen model configuration.", "INVALID_CONFIGURATION")
        config_id = str(model_configuration["model_config_id"])
        scaler_raw = model_configuration.get("scaler_parameter_json")
        scaler_blank = scaler_raw is None or scaler_raw == "" or (isinstance(scaler_raw, float) and np.isnan(scaler_raw))
        received = {"model_family":str(model_configuration["model_family"]),"estimator_module":str(model_configuration["estimator_module"]),"estimator_class":str(model_configuration["estimator_class"]),"parameter_json":json.loads(model_configuration["parameter_json"]) if isinstance(model_configuration["parameter_json"],str) else dict(model_configuration["parameter_json"]),"uses_model_specific_scaler":bool(model_configuration["uses_model_specific_scaler"]),"scaler_parameter_json":None if scaler_blank else (json.loads(scaler_raw) if isinstance(scaler_raw,str) else dict(scaler_raw))}
        if config_id not in CANONICAL_CONFIGURATIONS or received != CANONICAL_CONFIGURATIONS[config_id]: raise ModelContractError("Model configuration does not exactly match the frozen registry definition.", "MODEL_CONFIGURATION_MISMATCH")
        if fit_stage not in FIT_COUNTS: raise ModelContractError("Invalid fit_stage.", "INVALID_FIT_STAGE")
        if fit_stage == "INNER_TRAIN" and inner_fold not in {1, 2, 3, 4}: raise ModelContractError("INNER_TRAIN requires inner_fold 1..4.", "INVALID_INNER_FOLD")
        if fit_stage == "OUTER_DEVELOPMENT_REFIT" and inner_fold is not None: raise ModelContractError("OUTER_DEVELOPMENT_REFIT requires inner_fold=None.", "INVALID_INNER_FOLD")
        self.configuration = dict(model_configuration); self.fit_stage = fit_stage; self.outer_fold = int(outer_fold); self.inner_fold = inner_fold
        self.model_config_id = config_id; self.model_family = str(model_configuration["model_family"])
        self.parameters = json.loads(model_configuration["parameter_json"]) if isinstance(model_configuration["parameter_json"], str) else dict(model_configuration["parameter_json"])
        self.uses_scaler = bool(model_configuration["uses_model_specific_scaler"]); self.parameter_hash = _value_hash({"id": self.model_config_id, "family": self.model_family, "parameters": self.parameters, "uses_scaler": self.uses_scaler})
        self.is_fitted = False

    @staticmethod
    def _X(X: np.ndarray) -> np.ndarray:
        X = np.asarray(X, dtype=np.float64)
        if X.ndim != 2 or X.shape[1] != N_FEATURES: raise ModelContractError("X must have exactly 940 Raman variables.", "INVALID_X_DIMENSIONS")
        if not np.isfinite(X).all(): raise ModelNumericalError("X contains NaN or Inf.", "NONFINITE_X")
        return np.array(X, dtype=np.float64, copy=True, order="C")
    @staticmethod
    def _patient_ids(ids: np.ndarray, n: int) -> np.ndarray:
        ids = np.asarray(ids).reshape(-1)
        if len(ids) != n: raise ModelContractError("patient_ids length mismatch.", "PATIENT_ID_LENGTH")
        try: numeric = np.asarray(ids, dtype=np.float64)
        except (TypeError, ValueError) as exc: raise ModelContractError("patient_ids must be integer-compatible.", "INVALID_PATIENT_IDS") from exc
        if not np.isfinite(numeric).all() or not np.all(numeric == np.floor(numeric)): raise ModelContractError("patient_ids must be finite integer-compatible.", "INVALID_PATIENT_IDS")
        return numeric.astype(np.int64)
    @staticmethod
    def _spectrum_ids(ids: np.ndarray, n: int) -> np.ndarray:
        ids = np.asarray(ids).reshape(-1).astype(str)
        if len(ids) != n: raise ModelContractError("spectrum_ids length mismatch.", "SPECTRUM_ID_LENGTH")
        if len(np.unique(ids)) != n: raise ModelContractError("Duplicate spectrum_ids are prohibited.", "DUPLICATE_SPECTRUM_IDS")
        return ids
    def _estimator(self):
        p = self.parameters
        if self.model_family == "MEAN_ONLY": return DummyRegressor(**p)
        if self.model_family == "PLSR": return PLSRegression(**p)
        if self.model_family == "RIDGE": return Ridge(**p)
        if self.model_family == "ELASTIC_NET": return ElasticNet(**p)
        if self.model_family == "RBF_SVR": return SVR(**p)
        raise ModelContractError("Unknown frozen model family.", "INVALID_MODEL_FAMILY")
    @staticmethod
    def _fit_with_warning_capture(estimator, X: np.ndarray, y: np.ndarray) -> list[warnings.WarningMessage]:
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter("always"); estimator.fit(X, y)
        for warning in captured:
            category = warning.category; text = str(warning.message).lower()
            if issubclass(category, ConvergenceWarning): raise ModelConvergenceError(str(warning.message))
            if any(token in text for token in ("invalid", "divide by zero", "overflow", "non-finite")): raise ModelNumericalError(str(warning.message), "FIT_NUMERICAL_WARNING")
        return captured
    def _state_attributes(self) -> list[str]:
        return {"MEAN_ONLY": ["constant_"], "PLSR": ["coef_", "intercept_", "x_weights_", "x_loadings_", "y_weights_", "y_loadings_", "x_scores_", "n_iter_"], "RIDGE": ["coef_", "intercept_", "n_iter_"], "ELASTIC_NET": ["coef_", "intercept_", "n_iter_", "dual_gap_"], "RBF_SVR": ["support_", "support_vectors_", "dual_coef_", "intercept_", "n_support_", "fit_status_"]}[self.model_family]
    def _validate_estimator_state(self) -> None:
        extracted = {}
        for attr in self._state_attributes():
            if hasattr(self.estimator, attr):
                value = getattr(self.estimator, attr); extracted[attr] = _value_hash(value)
                if not _finite(value): raise ModelNumericalError(f"Non-finite estimator attribute {attr}.", "NONFINITE_ESTIMATOR_STATE")
        if self.model_family == "RBF_SVR" and int(self.estimator.fit_status_) != 0: raise ModelNumericalError("SVR fit_status_ is not zero.", "INVALID_SVR_FIT_STATUS")
        self.estimator_state_hash = _value_hash(extracted); self.estimator_state_is_finite = True
        self.estimator_iteration_diagnostic = getattr(self.estimator, "n_iter_", "")
        self.svr_fit_status = getattr(self.estimator, "fit_status_", "")
    def fit(self, X_train: np.ndarray, y_train: np.ndarray, spectrum_ids: np.ndarray, patient_ids: np.ndarray) -> "FrozenRamanRegressor":
        X = self._X(X_train); y_array = np.asarray(y_train)
        if y_array.ndim != 1: raise ModelContractError("y_train must be one-dimensional.", "INVALID_Y_DIMENSION")
        y = np.asarray(y_array, dtype=np.float64)
        if len(y) != len(X) or not np.isfinite(y).all(): raise ModelContractError("y_train must be finite and match X rows.", "INVALID_Y")
        ids = self._spectrum_ids(spectrum_ids, len(X)); patients = self._patient_ids(patient_ids, len(X)); unique = np.unique(patients)
        if len(unique) != FIT_COUNTS[self.fit_stage]: raise ModelContractError("Training patient count violates fit-stage contract.", "INVALID_TRAINING_PATIENT_COUNT")
        if len(unique) == 35 or len(X) == 4341: raise ModelContractError("Global fitting is prohibited.", "GLOBAL_FIT_PROHIBITED")
        order = np.argsort(ids, kind="mergesort"); X, y, ids, patients = X[order], y[order], ids[order], patients[order]
        self.training_spectrum_id_hash = _strings_hash(ids); self.training_patient_id_hash = _array_hash(np.sort(unique)); self.training_spectrum_count = len(X); self.training_patient_count = len(unique)
        self.scaler = StandardScaler(**SCALER_PARAMETERS) if self.uses_scaler else None
        if self.scaler is not None:
            X_fit = self.scaler.fit_transform(X)
            state = {name: _value_hash(getattr(self.scaler, name)) for name in ("mean_", "var_", "scale_", "n_features_in_", "n_samples_seen_") if hasattr(self.scaler, name)}
            if not all(_finite(getattr(self.scaler, name)) for name in ("mean_", "var_", "scale_") if hasattr(self.scaler, name)): raise ModelNumericalError("Non-finite scaler state.", "NONFINITE_SCALER_STATE")
            self.scaler_state_hash = _value_hash(state); self.scaler_parameter_hash = _value_hash(SCALER_PARAMETERS); self.zero_variance_feature_count = int(np.count_nonzero(self.scaler.var_ == 0)); self.scaler_state_is_finite = True
        else:
            X_fit = X; self.scaler_state_hash = ""; self.scaler_parameter_hash = ""; self.zero_variance_feature_count = 0; self.scaler_state_is_finite = True
        self.estimator = self._estimator(); self.warning_messages = self._fit_with_warning_capture(self.estimator, X_fit, y); self._validate_estimator_state()
        self.complete_model_state_hash = _value_hash({"configuration": self.parameter_hash, "training_spectrum": self.training_spectrum_id_hash, "training_patients": self.training_patient_id_hash, "scaler": self.scaler_state_hash, "estimator": self.estimator_state_hash, "fit_stage": self.fit_stage, "outer": self.outer_fold, "inner": self.inner_fold})
        self.is_fitted = True; return self
    def predict(self, X: np.ndarray) -> np.ndarray:
        if not self.is_fitted: raise ModelNotFittedError()
        X = self._X(X); state = self.complete_model_state_hash; X = self.scaler.transform(X) if self.scaler is not None else X
        prediction = np.asarray(self.estimator.predict(X), dtype=np.float64).reshape(-1)
        if len(prediction) != len(X) or not np.isfinite(prediction).all(): raise ModelNumericalError("Invalid prediction shape or non-finite prediction.", "INVALID_PREDICTION")
        if state != self.complete_model_state_hash: raise ModelContractError("Prediction modified fitted state.", "FITTED_STATE_MUTATED")
        return prediction
