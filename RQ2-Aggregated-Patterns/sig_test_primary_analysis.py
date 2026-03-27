import os
import pandas as pd
import numpy as np
import statsmodels.api as sm
import statsmodels.formula.api as smf
from statsmodels.stats.multitest import multipletests
from myutil import extract_data_from_group

PROJECT_ROOT = os.path.dirname(os.path.dirname(__file__))

# --- Mapping & Constants ---
ASPECT_LABEL_MAPPING = {"Intention": "Label1",
                        "ActionNTool": "Label2", "Emotion": "Label3"}
GROUP_NAME_MAPPING = {"AI_java_task_renamed": "Java-AI", "AI_python_task_renamed": "Python-AI",
                      "Non_AI_java_task_renamed": "Java-NonAI", "Non_AI_python_task_renamed": "Python-NonAI"}

EMOTION_SCORE_MAPPING = {"Extremely Negative": 1, "Negative": 2, "Slightly Negative": 3,
                         "Neutral": 4, "Slightly Positive": 5, "Positive": 6, "Extremely Positive": 7}

# --- Data Collection Helper ---
def flatten_data_to_dataframe(ai_py_raw, ai_java_raw, non_ai_py_raw, non_ai_java_raw):
    """
    Each row = one interval (log entry).
    We'll later aggregate per participant for RQ2 to satisfy reviewer independence concern.
    """
    rows = []

    def process_group(raw_data, group_label, task_label, group_display):
        is_java = 1 if task_label == "Java" else 0
        is_ai = 1 if group_label == "AI" else 0

        for user_idx, user_data in enumerate(raw_data):
            # If your JSON has a stable participant id, you can replace this with it.
            user_id = f"{group_label}_{task_label}_User_{user_idx}"

            for log in user_data.get('logs', []):
                intention = log.get(ASPECT_LABEL_MAPPING["Intention"])
                emo_str = log.get(ASPECT_LABEL_MAPPING["Emotion"])
                emo_score = EMOTION_SCORE_MAPPING.get(emo_str, 4)

                actions = []
                tools = []
                raw_act_tool = log.get(ASPECT_LABEL_MAPPING["ActionNTool"])
                if raw_act_tool:
                    clean_str = raw_act_tool.replace("(", "").replace(")", "").replace(" ", "")
                    if clean_str:
                        for item in clean_str.split(";"):
                            if "," in item:
                                a, t = item.replace("[", "").replace("]", "").split(",")
                                actions.append(a)
                                tools.append(t)

                rows.append({
                    "UserID": user_id,
                    "Group": group_label,          # "AI" / "Non-AI"
                    "GroupDisplay": group_display, # "Java-AI" etc (for reporting)
                    "Is_AI": is_ai,
                    "TaskType": is_java,           # 1=Java, 0=Python
                    "Intention": intention if intention is not None else "Missing",
                    "EmotionScore": emo_score,
                    "Actions": actions,
                    "Tools": tools
                })

    # Use mapping for display names (folder -> display)
    process_group(ai_py_raw, "AI", "Python", GROUP_NAME_MAPPING.get("AI_python_task_renamed", "Python-AI"))
    process_group(ai_java_raw, "AI", "Java", GROUP_NAME_MAPPING.get("AI_java_task_renamed", "Java-AI"))
    process_group(non_ai_py_raw, "Non-AI", "Python", GROUP_NAME_MAPPING.get("Non_AI_python_task_renamed", "Python-NonAI"))
    process_group(non_ai_java_raw, "Non-AI", "Java", GROUP_NAME_MAPPING.get("Non_AI_java_task_renamed", "Java-NonAI"))

    return pd.DataFrame(rows)

# =========================
# Per-participant aggregation 
# =========================

def _list_to_set(x):
    if x is None:
        return set()
    if isinstance(x, (list, tuple, set)):
        return set([i for i in x if i is not None and str(i).strip() != ""])
    s = str(x).strip()
    if not s or s.lower() == "nan":
        return set()
    return set([s])

def build_participant_table(df: pd.DataFrame) -> pd.DataFrame:
    """
    One row per participant with:
    - EmotionMean
    - NIntervals
    and covariates (Is_AI, TaskType)
    """
    g = df.groupby("UserID", as_index=False).agg(
        Is_AI=("Is_AI", "first"),
        TaskType=("TaskType", "first"),
        Group=("Group", "first"),
        GroupDisplay=("GroupDisplay", "first"),
        NIntervals=("UserID", "size"),
        EmotionMean=("EmotionScore", "mean"),
    )
    return g

def top_categories_over_intervals(df: pd.DataFrame, col: str, top_n: int):
    """
    For Intention: use value_counts over intervals.
    For Actions/Tools: count category occurrence over intervals (presence in interval set).
    """
    if col == "Intention":
        return df["Intention"].value_counts().head(top_n).index.tolist()

    # Actions/Tools presence counting per interval
    sets = df[col].apply(_list_to_set)
    all_items = []
    for s in sets:
        all_items.extend(list(s))
    if len(all_items) == 0:
        return []
    return pd.Series(all_items).value_counts().head(top_n).index.tolist()

def add_rate_columns_per_participant(df: pd.DataFrame, part: pd.DataFrame, col: str, categories: list):
    """
    Add per-participant rate__{cat} columns:
    - Intention: rate of intervals with intention == cat
    - Actions/Tools: rate of intervals where cat appears (presence) (no explode)
    """
    out = part.copy()

    if col == "Intention":
        for cat in categories:
            counts = df.assign(is_cat=(df["Intention"] == cat).astype(int)) \
                       .groupby("UserID", as_index=False)["is_cat"].sum() \
                       .rename(columns={"is_cat": f"count__{cat}"})
            out = out.merge(counts, on="UserID", how="left")
            out[f"count__{cat}"] = out[f"count__{cat}"].fillna(0).astype(int)
            out[f"rate__{cat}"] = out[f"count__{cat}"] / out["NIntervals"]
        return out

    # Actions/Tools
    interval_sets = df[col].apply(_list_to_set)
    tmp_df = df[["UserID"]].copy()
    tmp_df["set_col"] = interval_sets

    for cat in categories:
        counts = tmp_df.assign(is_cat=tmp_df["set_col"].apply(lambda s: 1 if cat in s else 0)) \
                       .groupby("UserID", as_index=False)["is_cat"].sum() \
                       .rename(columns={"is_cat": f"count__{cat}"})
        out = out.merge(counts, on="UserID", how="left")
        out[f"count__{cat}"] = out[f"count__{cat}"].fillna(0).astype(int)
        out[f"rate__{cat}"] = out[f"count__{cat}"] / out["NIntervals"]

    return out

# =========================
# Participant-level tests (OLS + robust SE + BH)
# =========================

def run_participant_level_emotion(part_df: pd.DataFrame):
    """
    Participant is unit of analysis.
    EmotionMean ~ Is_AI + TaskType with robust SE.
    """
    print("\n" + "="*50)
    print(">>> RQ2 (PER-PARTICIPANT) EMOTION MODEL")
    print("="*50)

    model = smf.ols("EmotionMean ~ Is_AI + TaskType", data=part_df).fit(cov_type="HC3")
    print(model.summary())
    coef = model.params.get("Is_AI", np.nan)
    pval = model.pvalues.get("Is_AI", np.nan)
    print(f"\nIs_AI coef={coef:.4f}, p={pval:.5f}")

def run_participant_level_rates(part_df: pd.DataFrame, categories: list, alpha=0.05):
    """
    For each category rate: rate__cat ~ Is_AI + TaskType (robust SE)
    BH correction across tested categories.
    """
    rows = []
    raw_p = []

    for cat in categories:
        ycol = f"rate__{cat}"
        if ycol not in part_df.columns:
            continue
        m = smf.ols(f'Q("{ycol}") ~ Is_AI + TaskType', data=part_df).fit(cov_type="HC3")
        coef = m.params.get("Is_AI", np.nan)
        pval = m.pvalues.get("Is_AI", np.nan)
        rows.append({"Category": cat, "Coef_Is_AI": coef, "Raw_P": pval})
        raw_p.append(pval)

    # BH correction
    raw_p_arr = np.array(raw_p, dtype=float)
    valid = ~np.isnan(raw_p_arr)
    adj = np.full_like(raw_p_arr, np.nan)
    sig = np.array([""] * len(raw_p_arr), dtype=object)

    if valid.any():
        reject, p_adj, _, _ = multipletests(raw_p_arr[valid], alpha=alpha, method="fdr_bh")
        adj[valid] = p_adj
        sig[valid] = np.where(reject, "*", "")

    out = pd.DataFrame(rows)
    out["Adj_P"] = adj
    out["Sig"] = sig
    out = out.sort_values(["Adj_P", "Raw_P"], na_position="last")

    # print
    print(f"\nResults (per-participant rates, controlled for TaskType):")
    header = f"{'Category':<40} | {'Coef':<10} | {'Raw P':<10} | {'Adj P':<10} | Sig"
    print(header + "\n" + "-"*90)
    for _, r in out.iterrows():
        print(f"{str(r['Category']):<40} | {r['Coef_Is_AI']:<10.4f} | {r['Raw_P']:<10.5f} | {r['Adj_P']:<10.5f} | {r['Sig']}")
    return out

# =========================
# Main
# =========================

if __name__ == "__main__":
    print("Loading data...")

    ai_py_path = os.path.join(PROJECT_ROOT, "AI_python_task_renamed")
    non_ai_py_path = os.path.join(PROJECT_ROOT, "Non_AI_python_task_renamed")
    ai_py_data = extract_data_from_group(ai_py_path)
    non_ai_py_data = extract_data_from_group(non_ai_py_path)

    ai_java_path = os.path.join(PROJECT_ROOT, "AI_java_task_renamed")
    non_ai_java_path = os.path.join(PROJECT_ROOT, "Non_AI_java_task_renamed")
    ai_java_data = extract_data_from_group(ai_java_path)
    non_ai_java_data = extract_data_from_group(non_ai_java_path)

    df = flatten_data_to_dataframe(ai_py_data, ai_java_data, non_ai_py_data, non_ai_java_data)

    print(f"Data Loaded. Total Intervals (Rows): {len(df)}")
    print(f"Unique Users: {df['UserID'].nunique()}")

    # Build participant-level base table
    part = build_participant_table(df)
    print("\n--- Participant-level preview ---")
    print(part.head(10))

    # (Optional) Save participant summary for debugging
    output_csv_path = os.path.join(os.path.dirname(__file__), "rq2_participant_level_summary.csv")
    part.to_csv(output_csv_path, index=False)
    print(f"\nSaved participant-level summary to: {output_csv_path}")

    # =========================
    # RQ2 per-participant analyses
    # =========================

    # Emotion
    run_participant_level_emotion(part)

    # Intention rates
    top_int = top_categories_over_intervals(df, "Intention", top_n=10)
    part_int = add_rate_columns_per_participant(df, part, "Intention", top_int)
    print("\n" + "="*50)
    print(">>> RQ2 (PER-PARTICIPANT) INTENTION RATES")
    print("="*50)
    run_participant_level_rates(part_int, top_int, alpha=0.05)

    # Action rates (interval presence, no explode)
    top_act = top_categories_over_intervals(df, "Actions", top_n=12)
    part_act = add_rate_columns_per_participant(df, part, "Actions", top_act)
    print("\n" + "="*50)
    print(">>> RQ2 (PER-PARTICIPANT) ACTION RATES")
    print("="*50)
    run_participant_level_rates(part_act, top_act, alpha=0.05)

    # Tool rates (interval presence, no explode)
    top_tool = top_categories_over_intervals(df, "Tools", top_n=6)
    part_tool = add_rate_columns_per_participant(df, part, "Tools", top_tool)
    print("\n" + "="*50)
    print(">>> RQ2 (PER-PARTICIPANT) TOOL RATES")
    print("="*50)
    run_participant_level_rates(part_tool, top_tool, alpha=0.05)
