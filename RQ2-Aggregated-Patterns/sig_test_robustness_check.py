import os
import statistics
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
    Convert the nested list structure into a flat Pandas DataFrame required for Mixed Effects Models.
    Each row represents one 'Interval' (one log entry).
    """
    rows = []

    # Helper to process a group
    def process_group(raw_data, group_label, task_label):
        is_java = 1 if task_label == "Java" else 0
        is_ai = 1 if group_label == "AI" else 0
        
        for user_idx, user_data in enumerate(raw_data):
            user_id = f"{group_label}_{task_label}_User_{user_idx}"
            
            for log in user_data['logs']:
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
                    "Group": group_label,
                    "Is_AI": is_ai,
                    "TaskType": is_java, # 任务因素：Java vs Python
                    "Intention": intention,
                    "EmotionScore": emo_score,
                    "Actions": actions,
                    "Tools": tools      
                })

    # handle each subgroup
    process_group(ai_py_raw, "AI", "Python")
    process_group(ai_java_raw, "AI", "Java")
    process_group(non_ai_py_raw, "Non-AI", "Python")
    process_group(non_ai_java_raw, "Non-AI", "Java")


    return pd.DataFrame(rows)

# --- Statistical Tests ---

def run_mixed_effects_for_emotion(df):
    """
    RQ2 Re-analysis for Emotion using Linear Mixed Effects Model (LMM).
    Formula: EmotionScore ~ Group + (1 | UserID)
    """
    print("\n" + "="*50)
    print(">>> RUNNING MIXED-EFFECTS MODEL FOR EMOTION")
    print("="*50)
    
    # We fit a model where the intercept varies by UserID (Random Intercept)
    # The 'Is_AI' coefficient tells us the fixed effect of being in the AI group.
    try:
        model = smf.mixedlm("EmotionScore ~ Is_AI + TaskType", df, groups=df["UserID"])
        result = model.fit(reml=True)
        print(result.summary())
        
        coef = result.params['Is_AI']
        p_val = result.pvalues['Is_AI']
        
        print("-" * 30)
        print(f"Result for Emotion Score:")
        print(f"Coefficient (AI Group Effect): {coef:.4f}")
        print(f"P-value: {p_val:.5f}")
        if p_val < 0.05:
            print(">> SIGNIFICANT DIFFERENCE found accounting for user clustering.")
        else:
            print(">> NO significant difference found.")
            
    except Exception as e:
        print(f"Error running MixedLM for emotion: {e}")


def run_gee_for_categorical(df, category_column, top_n=5):
    """
    Interval-level GEE with participant clustering (NO explode).

    - For Intention (single label per interval): Target = 1 if Intention == cat else 0
    - For Actions/Tools (list per interval):    Target = 1 if cat is present in the list else 0
      (Presence-per-interval, so each interval contributes at most 1 to each category.)
    
    Model: Target ~ Is_AI + TaskType
    Cluster: UserID
    """
    print("\n" + "="*50)
    print(f">>> RUNNING GEE (LOGISTIC) FOR {category_column.upper()} (WITH TASK CONTROL, PRESENCE PER INTERVAL)")
    print("="*50)

    model_df = df.copy()

    # --- Determine top categories ---
    if category_column in ["Actions", "Tools"]:
        # Count categories by interval-presence (not by token count)
        # We build a frequency table where each interval contributes at most 1 per category.
        presence_counts = {}
        for lst in model_df[category_column]:
            if not lst:
                continue
            # de-duplicate within an interval
            unique_items = set([x for x in lst if x is not None and str(x).strip() != ""])
            for item in unique_items:
                presence_counts[item] = presence_counts.get(item, 0) + 1

        if not presence_counts:
            print(f"No data found for {category_column}.")
            return

        top_categories = (
            pd.Series(presence_counts)
            .sort_values(ascending=False)
            .head(top_n)
            .index
            .tolist()
        )

    else:
        # Intention (single string per interval)
        model_df[category_column] = model_df[category_column].fillna("Missing")
        top_categories = model_df[category_column].value_counts().head(top_n).index.tolist()

    raw_p_values = []
    results_data = []

    # --- Fit a separate logistic GEE for each category ---
    for cat in top_categories:
        current_df = model_df.copy()

        if category_column in ["Actions", "Tools"]:
            # Presence per interval (no explode)
            current_df["Target"] = current_df[category_column].apply(
                lambda lst: 1 if (lst and cat in set(lst)) else 0
            )
        else:
            current_df["Target"] = (current_df[category_column] == cat).astype(int)

        # Edge case: if Target is all 0 or all 1, the model is not identifiable
        if current_df["Target"].nunique() < 2:
            raw_p_values.append(np.nan)
            results_data.append({"Category": cat, "Coef": np.nan, "Raw_P": np.nan})
            continue

        try:
            mod = smf.gee(
                "Target ~ Is_AI + TaskType",
                groups="UserID",
                data=current_df,
                family=sm.families.Binomial(),
                cov_struct=sm.cov_struct.Exchangeable()
            )
            res = mod.fit()

            p_val = res.pvalues["Is_AI"]
            coef = res.params["Is_AI"]
            raw_p_values.append(p_val)
            results_data.append({"Category": cat, "Coef": coef, "Raw_P": p_val})

        except Exception as e:
            raw_p_values.append(np.nan)
            results_data.append({"Category": cat, "Coef": np.nan, "Raw_P": np.nan})

    # --- Multiple comparison correction (BH/FDR) ---
    valid_indices = [i for i, p in enumerate(raw_p_values) if not np.isnan(p)]
    if valid_indices:
        reject, p_adj, _, _ = multipletests(
            [raw_p_values[i] for i in valid_indices],
            alpha=0.05,
            method="fdr_bh"
        )
        for i, idx in enumerate(valid_indices):
            results_data[idx]["Adj_P"] = p_adj[i]
            results_data[idx]["Sig"] = "*" if reject[i] else " "
    else:
        # No valid p-values
        for r in results_data:
            r["Adj_P"] = np.nan
            r["Sig"] = " "

    # --- Print results ---
    print(f"\n{category_column} Results (Interval-level presence, clustered by participant):")
    header = f"{'Category':<40} | {'Coef':<8} | {'Raw P':<10} | {'Adj P':<10} | Sig"
    print(header + "\n" + "-"*90)

    for r in results_data:
        adjp = r.get("Adj_P", np.nan)
        sig = r.get("Sig", " ")
        print(f"{str(r['Category']):<40} | {r['Coef']:<8.3f} | {r['Raw_P']:<10.5f} | {adjp:<10.5f} | {sig}")



if __name__ == "__main__":
    # --- 1. Load Data ---
    print("Loading data...")
    # Load Python Group
    ai_py_path = os.path.join(PROJECT_ROOT, "AI_python_task_renamed")
    non_ai_py_path = os.path.join(PROJECT_ROOT, "Non_AI_python_task_renamed")
    ai_py_data = extract_data_from_group(ai_py_path)
    non_ai_py_data = extract_data_from_group(non_ai_py_path)

    # Load Java Group
    ai_java_path = os.path.join(PROJECT_ROOT, "AI_java_task_renamed")
    non_ai_java_path = os.path.join(PROJECT_ROOT, "Non_AI_java_task_renamed")
    ai_java_data = extract_data_from_group(ai_java_path)
    non_ai_java_data = extract_data_from_group(non_ai_java_path)


    # --- 2. Convert to DataFrame (Essential for Statsmodels) ---
    df = flatten_data_to_dataframe(ai_py_data, ai_java_data, non_ai_py_data, non_ai_java_data)
    
    # Step 1: Explode the Actions column so that each action in a list gets its own row
    # If a row contains multiple Actions, it will become multiple rows, one for each Action
    df_view = df.explode('Actions')
    
    # Step 2: add 'TaskType' to align with the model
    # 'Group' has to be in flatten_data_to_dataframe's rows 
    df_view_clean = df_view[['UserID', 'Group', 'TaskType', 'Intention', 'Actions']]
    
    # Step 3: print preview
    print("\n--- Preview of the Long Format Data (Including TaskType) ---")
    print(df_view_clean.head(10))

    # Step 4: Save as a CSV file
    output_csv_path = os.path.join(os.path.dirname(__file__), "debug_user_actions_list.csv")
    df_view_clean.to_csv(output_csv_path, index=True)
    print(f"\nSuccessfully saved data to '{output_csv_path}'")
    # ==========================================

    print(f"Data Loaded. Total Intervals (Rows): {len(df)}")
    print(f"Unique Users: {df['UserID'].nunique()}")

    # --- 3. Run New Statistical Tests (Reviewer Requested) ---
    
    # 3.1 Emotion (Linear Mixed Effects)
    run_mixed_effects_for_emotion(df)

    # 3.2 Intention (GEE - Logistic Clustering)
    # Testing top 8 most frequent intentions
    run_gee_for_categorical(df, "Intention", top_n=10)

    # 3.3 Actions
    run_gee_for_categorical(df, "Actions", top_n=12)

    # 3.4 Tools
    run_gee_for_categorical(df, "Tools", top_n=6)