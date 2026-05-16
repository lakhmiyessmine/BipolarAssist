import joblib
import warnings

warnings.filterwarnings("ignore", category=UserWarning)

try:
    from sklearn.compose._column_transformer import _RemainderColsList
except ImportError:
    import sklearn.compose._column_transformer as _ct_module

    class _RemainderColsList(list):
        def __init__(self, *args, **kwargs):
            super().__init__(*args)
            for k, v in kwargs.items():
                setattr(self, k, v)

    _ct_module._RemainderColsList = _RemainderColsList

def patch_model_instances(obj):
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

m = joblib.load('best_bipolar_model.pkl')
patch_model_instances(m)

print(m.feature_names_in_)

# Let's find the preprocessor and the categorical transformer
import pandas as pd

# Test prediction
row = {
    "age": "18-25",
    "gender": "Male",
    "suicidal_thoughts": "NO",
    "social_impact": 5,
    "racing_thoughts": "Normal speech",
    "concentration": "1 From 10",
    "sadness": "Seldom",
    "euphoria": "Seldom",
    "fatigue": "Seldom",
    "mood_swing": "NO",
    "overthinking": "NO",
    "family_history_bipolar": 0,
    "suicide_attempt": 0,
    "hamilton_score": 5,
    "mdq_score": 0,
    "beck_score": 5,
}

df = pd.DataFrame([row])
print("DataFrame columns:", df.columns.tolist())
try:
    pred = m.predict(df)
    print("Prediction:", pred)
except Exception as e:
    import traceback
    traceback.print_exc()


