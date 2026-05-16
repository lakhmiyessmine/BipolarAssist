import os
import json
import warnings
import joblib
import numpy as np
import pandas as pd
from flask import Flask, request, jsonify, render_template
from flask_cors import CORS

# Suppress version mismatch warnings (model trained on sklearn 1.6.1)
warnings.filterwarnings("ignore", category=UserWarning)

# ---------------------------------------------------------------------------
# Compatibility shims: older sklearn models may have missing attributes
# that were removed/renamed in newer sklearn versions.
# ---------------------------------------------------------------------------
try:
    from sklearn.compose._column_transformer import _RemainderColsList
except ImportError:
    import sklearn.compose._column_transformer as _ct_module

    class _RemainderColsList(list):
        """Shim for models trained on sklearn 1.4-1.6."""
        def __init__(self, *args, **kwargs):
            super().__init__(*args)
            for k, v in kwargs.items():
                setattr(self, k, v)

    _ct_module._RemainderColsList = _RemainderColsList

# Patch SimpleImputer to handle missing _fill_dtype attribute
try:
    from sklearn.impute import SimpleImputer
    _original_init = SimpleImputer.__init__
    
    def _patched_init(self, *args, **kwargs):
        _original_init(self, *args, **kwargs)
        if not hasattr(self, '_fill_dtype'):
            self._fill_dtype = object
    
    SimpleImputer.__init__ = _patched_init
except Exception:
    pass

app = Flask(__name__, template_folder="templates", static_folder="static")
CORS(app)

# ---------------------------------------------------------------------------
# Load the trained model and patch missing attributes
# ---------------------------------------------------------------------------
def patch_model_instances(obj):
    """Recursively patch SimpleImputer instances with missing attributes."""
    from sklearn.impute import SimpleImputer
    
    if isinstance(obj, SimpleImputer):
        if not hasattr(obj, '_fill_dtype'):
            obj._fill_dtype = object
        return
    
    if isinstance(obj, dict):
        for v in obj.values():
            patch_model_instances(v)
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            patch_model_instances(item)
    elif hasattr(obj, '__dict__'):
        try:
            for k, v in obj.__dict__.items():
                if isinstance(v, SimpleImputer):
                    if not hasattr(v, '_fill_dtype'):
                        v._fill_dtype = object
                elif isinstance(v, (dict, list, tuple)) or hasattr(v, '__dict__'):
                    patch_model_instances(v)
        except Exception:
            pass


MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "best_bipolar_model.pkl")
model = joblib.load(MODEL_PATH)
patch_model_instances(model)
print(f"[INFO] Model loaded from {MODEL_PATH}")
print(f"[INFO] Expected features: {list(model.feature_names_in_)}")

# ---------------------------------------------------------------------------
# The model expects a DataFrame with these 16 columns:
#   age, gender, suicidal_thoughts, social_impact, racing_thoughts,
#   concentration, sadness, euphoria, fatigue, mood_swing, overthinking,
#   family_history_bipolar, suicide_attempt, hamilton_score, mdq_score,
#   beck_score
#
# Categorical columns (fed to OneHotEncoder with handle_unknown='ignore'):
#   age, gender, suicidal_thoughts, racing_thoughts, concentration,
#   sadness, euphoria, fatigue, mood_swing, overthinking
#
# Numeric columns (fed to StandardScaler):
#   social_impact, family_history_bipolar, suicide_attempt,
#   hamilton_score, mdq_score, beck_score
# ---------------------------------------------------------------------------

def map_exact_age(age_val):
    try:
        age_val = float(age_val)
    except ValueError:
        return "18-25"  # fallback
    
    if age_val < 18:
        return "Under 18"
    elif 18 <= age_val <= 25:
        return "18-25"
    elif 26 <= age_val <= 35:
        return "25 - 35"
    else:
        # Map to closest known older age string that the model learned
        known = [37.0, 38.0, 39.0, 41.0, 42.0, 44.0, 45.0, 46.0, 48.0, 49.0, 
                 52.0, 53.0, 54.0, 55.0, 57.0, 58.0, 60.0, 61.0, 62.0, 63.0, 69.0, 79.0]
        closest = min(known, key=lambda x: abs(x - age_val))
        return str(closest)

GENDER_MAP = {
    "male":   "Male",
    "female": "Female",
    "other":  "Male",  # closest available
}
SUICIDAL_THOUGHTS_MAP = {
    "no":      "NO",
    "passive": "YES",
    "yes":     "YES",
    "attempt": "YES",
}
SUICIDE_ATTEMPT_MAP = {
    "no":      0,
    "passive": 0,
    "yes":     0,
    "attempt": 1,
}
RACING_THOUGHTS_MAP = {
    "no":   "Normal speech",
    "mild": "Slow or reduced speech",
    "yes":  "Rapid speech",
}
CONCENTRATION_MAP = {
    "normal":   "1 From 10",
    "mild":     "3 From 10",
    "moderate": "5 From 10",
    "low":      "8 From 10",
}
SADNESS_MAP = {
    "seldom":    "Seldom",
    "sometimes": "Sometimes",
    "usually":   "Usually",
    "always":    "Most-Often",
}
EUPHORIA_MAP = {
    "no":   "Seldom",
    "low":  "Sometimes",
    "high": "Most-Often",
}
FATIGUE_MAP = {
    "no":        "Seldom",
    "sometimes": "Sometimes",
    "yes":       "Most-Often",
}
MOOD_SWING_MAP = {
    "no":       "NO",
    "mild":     "YES",
    "moderate": "YES",
    "yes":      "YES",
}
OVERTHINKING_MAP = {
    "no":        "NO",
    "sometimes": "YES",
    "yes":       "YES",
}
FAMILY_HISTORY_MAP = {
    "no":         0,
    "unknown":    0,
    "yes_second": 1,
    "yes_first":  2,
}


def build_dataframe(data: dict) -> pd.DataFrame:
    """Convert the JSON payload into a single-row DataFrame
    matching the model's expected schema."""
    try:
        # MDQ score comes directly as an integer 0-13
        mdq_score = int(data["mdq_score"])
        print(f"[DEBUG] mdq_score: {mdq_score}")

        # Compute a rough hamilton_score from depressive symptoms
        # (the model expects this; we derive it from the available inputs)
        mood_val   = {"no": 0, "mild": 1, "moderate": 2, "yes": 3}[data["mood_swing"]]
        sad_val    = {"seldom": 0, "sometimes": 1, "usually": 2, "always": 3}[data["sadness"]]
        conc_val   = {"normal": 0, "mild": 1, "moderate": 2, "low": 3}[data["concentration"]]
        social_val = int(data["social_impact"])
        hamilton_score = mood_val + sad_val + conc_val + (social_val / 2.5)
        print(f"[DEBUG] hamilton_score: {hamilton_score}")

        # Compute a rough beck_score from depressive / suicidal items
        suic_val = {"no": 0, "passive": 1, "yes": 2, "attempt": 3}[data["suicidal"]]
        fat_val  = {"no": 0, "sometimes": 1, "yes": 2}[data["fatigue"]]
        impulsive_val = int(data.get("impulsive", 0))
        aggressive_val = {"no": 0, "mild": 1, "yes": 2}.get(data.get("aggressive", "no"), 0)
        beck_score = sad_val + suic_val + fat_val + conc_val + mood_val + impulsive_val + aggressive_val
        print(f"[DEBUG] beck_score: {beck_score}")

        # Map exact age to closest learned category
        row = {
            "age": map_exact_age(data["age"]),
            "gender":                  GENDER_MAP[data["gender"]],
            "suicidal_thoughts":       SUICIDAL_THOUGHTS_MAP[data["suicidal"]],
            "social_impact":           social_val,
            "racing_thoughts":         RACING_THOUGHTS_MAP[data["racing_thoughts"]],
            "concentration":           CONCENTRATION_MAP[data["concentration"]],
            "sadness":                 SADNESS_MAP[data["sadness"]],
            "euphoria":                EUPHORIA_MAP[data["euphoria"]],
            "fatigue":                 FATIGUE_MAP[data["fatigue"]],
            "mood_swing":              MOOD_SWING_MAP[data["mood_swing"]],
            "overthinking":            OVERTHINKING_MAP[data["overthinking"]],
            "family_history_bipolar":  FAMILY_HISTORY_MAP[data["family_history"]],
            "suicide_attempt":         SUICIDE_ATTEMPT_MAP[data["suicidal"]],
            "hamilton_score":          hamilton_score,
            "mdq_score":               mdq_score,
            "beck_score":              beck_score,
        }
        print(f"[DEBUG] row: {row}")
        df = pd.DataFrame([row])
        print(f"[DEBUG] DataFrame created successfully")
        return df
    except Exception as e:
        print(f"[ERROR] Error in build_dataframe: {e}")
        import traceback
        traceback.print_exc()
        raise


def risk_level(probability: float) -> str:
    if probability >= 0.7:
        return "high"
    elif probability >= 0.4:
        return "moderate"
    return "low"


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


@app.route("/predict", methods=["POST"])
def predict():
    try:
        data = request.get_json(force=True)
        print(f"[DEBUG] Received payload: {data}")
        
        df = build_dataframe(data)
        print(f"[DEBUG] Built DataFrame:\n{df}")
        print(f"[DEBUG] DataFrame dtypes:\n{df.dtypes}")

        prediction = int(model.predict(df)[0])
        print(f"[DEBUG] Prediction: {prediction}")

        # Probability of the positive class (bipolar = 1)
        if hasattr(model, "predict_proba"):
            probability = float(model.predict_proba(df)[0][1])
        else:
            probability = float(prediction)

        return jsonify({
            "probability": round(probability, 4),
            "prediction": prediction,
            "risk_level": risk_level(probability),
        })
    except KeyError as e:
        print(f"[ERROR] KeyError: {e}")
        return jsonify({"error": f"Missing or invalid field: {e}"}), 400
    except Exception as e:
        print(f"[ERROR] Exception: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ---------------------------------------------------------------------------
if __name__ == "__main__":
    app.run(debug=True, port=5000)
