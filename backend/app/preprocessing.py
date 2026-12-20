import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_selection import RFE
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder, MinMaxScaler
from imblearn.over_sampling import SMOTE

from app.config import RANDOM_STATE

_ID_DROP_CANDIDATES = {"id", "unnamed: 0", "unnamed: 47"}
_LABEL_CANDIDATES = ["label", "Label", "attack_cat", "class", "Class", "target", "attack_category", "Attack_cat"]
_NORMAL_VALUES = {"normal", "0", "benign", "0.0", "normal."}


def detect_label_column(df: pd.DataFrame) -> str:
    candidates = ["label", "Label", "attack_cat", "class", "Class", "target"]
    for c in candidates:
        if c in df.columns:
            return c
    return df.columns[-1]


def detect_attack_cat_column(df: pd.DataFrame):
    candidates = ["attack_cat", "attack_category", "Attack_cat"]
    for c in candidates:
        if c in df.columns:
            return c
    return None


def encode_labels_binary(y: pd.Series) -> pd.Series:
    y_norm = y.astype(str).str.strip().str.lower()
    return y_norm.map(lambda val: 0 if val in _NORMAL_VALUES else 1).astype(int)


def encode_labels_multiclass(y: pd.Series) -> tuple:
    le = LabelEncoder()
    y_enc = le.fit_transform(y.astype(str).str.strip())
    return pd.Series(y_enc, index=y.index), le


def _drop_non_feature_columns(df: pd.DataFrame, extra_drops: list[str] | None = None) -> pd.DataFrame:
    drop_cols = set(extra_drops or [])
    for col in df.columns:
        if col.lower() in _ID_DROP_CANDIDATES or col.lower().startswith("unnamed:"):
            drop_cols.add(col)
    present = [c for c in drop_cols if c in df.columns]
    return df.drop(columns=present)


def _fit_transform_categoricals(
    X_train: pd.DataFrame, X_test: pd.DataFrame | None = None
) -> tuple[pd.DataFrame, pd.DataFrame | None, dict[str, LabelEncoder]]:
    X_tr = X_train.copy()
    X_te = X_test.copy() if X_test is not None else None
    le_dict: dict[str, LabelEncoder] = {}
    cat_cols = X_tr.select_dtypes(include=["object", "category", "string"]).columns.tolist()

    for col in cat_cols:
        le = LabelEncoder()
        tr_vals = X_tr[col].astype(str).fillna("unknown")
        le.fit(tr_vals)
        X_tr[col] = le.transform(tr_vals)
        le_dict[col] = le

        if X_te is not None and col in X_te.columns:
            mapping = {cls: idx for idx, cls in enumerate(le.classes_)}
            X_te[col] = X_te[col].astype(str).fillna("unknown").map(mapping).fillna(0).astype(int)

    return X_tr, X_te, le_dict


def preprocess_train_test(
    df: pd.DataFrame,
    target_column: str | None = None,
    mode: str = "binary",
    test_size: float = 0.2,
    random_state: int = RANDOM_STATE,
    max_rfe_features: int = 30,
) -> dict:
    """Leakage-free preprocessing: split BEFORE fitting encoders, scaler, RFE, and SMOTE."""
    df = df.copy()
    df.replace([np.inf, -np.inf], np.nan, inplace=True)

    label_col = target_column if (target_column and target_column in df.columns) else detect_label_column(df)
    attack_cat_col = detect_attack_cat_column(df)

    # Auto-switch to multiclass if target_column is attack_cat and has >2 classes
    if target_column and attack_cat_col and target_column == attack_cat_col and df[target_column].nunique() > 2:
        mode = "multiclass"

    if mode == "multiclass" and attack_cat_col and (not target_column or target_column == attack_cat_col or target_column == label_col):
        y_col = attack_cat_col
    else:
        y_col = label_col

    df = df.dropna(subset=[y_col]).drop_duplicates()

    # Fill remaining feature NaNs conservatively before split (numeric median / categorical mode on train later; drop if minimal)
    y_raw = df[y_col].copy()
    drop_cols = [label_col]
    if attack_cat_col and attack_cat_col not in drop_cols:
        drop_cols.append(attack_cat_col)
    for c in _LABEL_CANDIDATES:
        if c in df.columns and c not in drop_cols and c != y_col:
            # Prevent label <-> attack_cat target leakage
            if c.lower() in ("label", "attack_cat", "attack_category"):
                drop_cols.append(c)

    X_raw = _drop_non_feature_columns(df, extra_drops=drop_cols)

    label_encoder = None
    if mode == "binary":
        y = encode_labels_binary(y_raw)
        class_names = ["Normal", "Attack"]
    else:
        y, label_encoder = encode_labels_multiclass(y_raw)
        class_names = [str(c) for c in label_encoder.classes_]

    # Split BEFORE fitting any stateful transformers
    stratify_arg = y if (y.nunique() >= 2 and y.value_counts().min() >= 2) else None
    try:
        X_train_raw, X_test_raw, y_train, y_test = train_test_split(
            X_raw, y, test_size=test_size, random_state=random_state, stratify=stratify_arg
        )
    except ValueError:
        X_train_raw, X_test_raw, y_train, y_test = train_test_split(
            X_raw, y, test_size=test_size, random_state=random_state
        )

    # Impute missing values using training statistics only
    num_cols = X_train_raw.select_dtypes(include=[np.number]).columns.tolist()
    if num_cols:
        medians = X_train_raw[num_cols].median().fillna(0)
        X_train_raw[num_cols] = X_train_raw[num_cols].fillna(medians)
        X_test_raw[num_cols] = X_test_raw[num_cols].fillna(medians)

    cat_cols = X_train_raw.select_dtypes(include=["object", "category", "string"]).columns.tolist()
    for col in cat_cols:
        mode_series = X_train_raw[col].mode(dropna=True)
        fill_val = str(mode_series.iloc[0]) if not mode_series.empty else "unknown"
        X_train_raw[col] = X_train_raw[col].fillna(fill_val)
        X_test_raw[col] = X_test_raw[col].fillna(fill_val)

    # Encode categoricals using train-fitted LabelEncoders
    X_train_enc, X_test_enc, le_dict = _fit_transform_categoricals(X_train_raw, X_test_raw)
    original_columns = X_train_enc.columns.tolist()

    # Fit scaler on train only
    scaler = MinMaxScaler()
    X_train_scaled = pd.DataFrame(
        scaler.fit_transform(X_train_enc), columns=original_columns, index=X_train_enc.index
    )
    X_test_scaled = pd.DataFrame(
        scaler.transform(X_test_enc), columns=original_columns, index=X_test_enc.index
    )

    # Fit RFE on train only
    n_features = min(max_rfe_features, X_train_scaled.shape[1])
    if n_features < X_train_scaled.shape[1] and n_features >= 1:
        selector = RFE(
            estimator=RandomForestClassifier(n_estimators=50, random_state=random_state, n_jobs=-1),
            n_features_to_select=n_features,
            step=5,
        )
        selector.fit(X_train_scaled, y_train)
        selected_features = X_train_scaled.columns[selector.support_].tolist()
    else:
        selector = None
        selected_features = original_columns

    X_train_sel = X_train_scaled[selected_features]
    X_test_sel = X_test_scaled[selected_features]

    # Apply SMOTE on training split ONLY
    minority_count = int(y_train.value_counts().min()) if len(y_train) > 0 else 0
    if y_train.nunique() >= 2 and minority_count >= 2:
        k_neighbors = min(5, minority_count - 1)
        try:
            smote = SMOTE(random_state=random_state, k_neighbors=k_neighbors)
            X_train_res, y_train_res = smote.fit_resample(X_train_sel, y_train)
            X_train_res = pd.DataFrame(X_train_res, columns=selected_features)
            y_train_res = pd.Series(y_train_res)
        except Exception:
            X_train_res, y_train_res = X_train_sel, y_train
    else:
        X_train_res, y_train_res = X_train_sel, y_train

    return {
        "X_train": X_train_res,
        "X_test": X_test_sel,
        "y_train": y_train_res,
        "y_test": y_test,
        "scaler": scaler,
        "selector": selector,
        "selected_features": selected_features,
        "label_encoder": label_encoder,
        "class_names": class_names,
        "feature_names": selected_features,
        "le_dict": le_dict,
        "original_columns": original_columns,
        "mode": mode,
        "target_column": y_col,
    }


def preprocess_dataset(df: pd.DataFrame, mode: str = "binary", max_rfe_features: int = 30):
    """Backward-compatible wrapper returning full resampled X/y and transformers."""
    res = preprocess_train_test(df, mode=mode, max_rfe_features=max_rfe_features)
    return {
        "X": res["X_train"],
        "y": res["y_train"],
        "X_train": res["X_train"],
        "X_test": res["X_test"],
        "y_train": res["y_train"],
        "y_test": res["y_test"],
        "scaler": res["scaler"],
        "selector": res["selector"],
        "selected_features": res["selected_features"],
        "label_encoder": res["label_encoder"],
        "class_names": res["class_names"],
        "feature_names": res["feature_names"],
        "le_dict": res["le_dict"],
        "original_columns": res["original_columns"],
        "mode": res["mode"],
        "target_column": res["target_column"],
    }


def preprocess_input(df: pd.DataFrame, bundle: dict) -> pd.DataFrame:
    """Transform inference records using the exact fitted transformers from the model bundle."""
    df = df.copy()
    df.replace([np.inf, -np.inf], np.nan, inplace=True)

    drop_cols = [c for c in _LABEL_CANDIDATES if c in df.columns]
    for c in df.columns:
        if c.lower() in _ID_DROP_CANDIDATES or c.lower().startswith("unnamed:"):
            if c not in drop_cols:
                drop_cols.append(c)
    if drop_cols:
        df.drop(columns=drop_cols, inplace=True)

    le_dict = bundle.get("le_dict", {})
    feature_names = bundle.get("feature_names", [])
    selected_features = bundle.get("selected_features", feature_names)
    original_columns = bundle.get("original_columns", selected_features)
    scaler = bundle.get("scaler")
    selector = bundle.get("selector")

    # Handle one-hot encoding case from custom_preprocessor
    if "__onehot_columns__" in le_dict:
        cat_cols = df.select_dtypes(include=["object", "category", "string"]).columns.tolist()
        if cat_cols:
            df = pd.get_dummies(df, columns=cat_cols, drop_first=False)
        oh_cols = le_dict["__onehot_columns__"]
        for col in oh_cols:
            if col not in df.columns:
                df[col] = 0
        df = df[oh_cols]
    else:
        for col in df.select_dtypes(include=["object", "category", "string"]).columns:
            if col in le_dict:
                le = le_dict[col]
                mapping = {str(cls): idx for idx, cls in enumerate(le.classes_)}
                df[col] = df[col].astype(str).map(mapping).fillna(0).astype(int)
            else:
                df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    for col in original_columns:
        if col not in df.columns:
            df[col] = 0
    df = df[[c for c in original_columns if c in df.columns]]
    df = df.apply(pd.to_numeric, errors="coerce").fillna(0)

    if scaler is not None:
        X_scaled = pd.DataFrame(scaler.transform(df), columns=df.columns, index=df.index)
    else:
        X_scaled = df

    if isinstance(selector, PCA):
        X_pca_arr = selector.transform(X_scaled)
        pca_cols = selected_features or [f"PC{i+1}" for i in range(X_pca_arr.shape[1])]
        return pd.DataFrame(X_pca_arr, columns=pca_cols, index=df.index)

    for f in selected_features:
        if f not in X_scaled.columns:
            X_scaled[f] = 0
    return X_scaled[selected_features]
