import math
import numpy as np
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)


def _compute_false_positive_rate(cm: np.ndarray) -> float | None:
    """Compute FPR = FP / (FP + TN) for binary or macro-averaged one-vs-rest FPR for multiclass."""
    if cm.size == 0:
        return None
    if cm.shape == (2, 2):
        tn, fp, _fn, _tp = cm.ravel()
        denom = fp + tn
        return round(float(fp / denom), 4) if denom > 0 else 0.0
    total = float(cm.sum())
    if total == 0:
        return None
    fprs = []
    for i in range(cm.shape[0]):
        tp = float(cm[i, i])
        fp = float(cm[:, i].sum() - tp)
        fn = float(cm[i, :].sum() - tp)
        tn = total - tp - fp - fn
        denom = fp + tn
        if denom > 0:
            fprs.append(fp / denom)
    return round(float(np.mean(fprs)), 4) if fprs else 0.0


def _downsample_curve(x_vals: list[float], y_vals: list[float], thresh: list[float], max_pts: int = 200) -> tuple[list[float], list[float], list[float]]:
    n = len(x_vals)
    if n <= max_pts:
        return x_vals, y_vals, thresh
    idx = np.linspace(0, n - 1, max_pts, dtype=int)
    t_out = [thresh[min(i, len(thresh) - 1)] for i in idx] if thresh else []
    return [x_vals[i] for i in idx], [y_vals[i] for i in idx], t_out


def evaluate_model(model, X_test, y_test, class_names=None):
    y_test_arr = np.asarray(y_test)
    y_pred = np.asarray(model.predict(X_test))
    unique_true = np.unique(y_test_arr)
    is_binary = len(unique_true) <= 2 and (class_names is None or len(class_names) <= 2)
    average = "binary" if is_binary else "weighted"

    metrics: dict = {
        "accuracy": round(float(accuracy_score(y_test_arr, y_pred)), 4),
        "precision": round(float(precision_score(y_test_arr, y_pred, average=average, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test_arr, y_pred, average=average, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_test_arr, y_pred, average=average, zero_division=0)), 4),
    }

    y_prob_all = model.predict_proba(X_test) if hasattr(model, "predict_proba") else None

    roc_data = None
    pr_data = None

    try:
        if is_binary:
            if y_prob_all is not None:
                y_scores = y_prob_all[:, 1] if y_prob_all.shape[1] > 1 else y_prob_all[:, 0]
            else:
                y_scores = y_pred.astype(float)

            if len(unique_true) == 2:
                metrics["roc_auc"] = round(float(roc_auc_score(y_test_arr, y_scores)), 4)
                fpr, tpr, thresholds = roc_curve(y_test_arr, y_scores)
                fpr_l = [0.0 if (math.isnan(v) or math.isinf(v)) else round(float(v), 4) for v in fpr]
                tpr_l = [0.0 if (math.isnan(v) or math.isinf(v)) else round(float(v), 4) for v in tpr]
                th_l = [1.0 if (math.isnan(v) or math.isinf(v)) else round(float(v), 4) for v in thresholds]
                fpr_l, tpr_l, th_l = _downsample_curve(fpr_l, tpr_l, th_l)
                roc_data = {"fpr": fpr_l, "tpr": tpr_l, "thresholds": th_l}

                prec_c, rec_c, pr_th = precision_recall_curve(y_test_arr, y_scores)
                ap = round(float(average_precision_score(y_test_arr, y_scores)), 4)
                prec_l = [round(float(v), 4) for v in prec_c]
                rec_l = [round(float(v), 4) for v in rec_c]
                pr_th_l = [round(float(v), 4) for v in pr_th]
                rec_l, prec_l, pr_th_l = _downsample_curve(rec_l, prec_l, pr_th_l)
                pr_data = {
                    "precision": prec_l,
                    "recall": rec_l,
                    "thresholds": pr_th_l,
                    "average_precision": ap,
                }
            else:
                metrics["roc_auc"] = None
        else:
            if y_prob_all is not None and len(unique_true) >= 2:
                metrics["roc_auc"] = round(
                    float(roc_auc_score(y_test_arr, y_prob_all, multi_class="ovr", average="weighted")), 4
                )
            else:
                metrics["roc_auc"] = None
    except Exception:
        metrics["roc_auc"] = None

    cm_arr = confusion_matrix(y_test_arr, y_pred)
    metrics["false_positive_rate"] = _compute_false_positive_rate(cm_arr)
    cm = cm_arr.tolist()

    _unique_classes = np.unique(np.concatenate([y_test_arr, y_pred]))
    _target_names = (
        [str(class_names[int(c)]) for c in _unique_classes if int(c) < len(class_names)]
        if class_names
        else None
    )
    if _target_names and len(_target_names) != len(_unique_classes):
        _target_names = None

    report = classification_report(
        y_test_arr,
        y_pred,
        labels=_unique_classes,
        target_names=_target_names,
        output_dict=True,
        zero_division=0,
    )

    return {
        "metrics": metrics,
        "confusion_matrix": cm,
        "classification_report": report,
        "roc_curve": roc_data,
        "precision_recall_curve": pr_data,
        "y_test": y_test_arr.tolist(),
        "y_pred": y_pred.tolist(),
        "y_prob": y_prob_all.tolist() if y_prob_all is not None else None,
        "class_names": class_names,
    }
