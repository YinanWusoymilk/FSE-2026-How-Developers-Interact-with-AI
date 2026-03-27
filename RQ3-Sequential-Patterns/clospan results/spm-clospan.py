import json
import os
import time
import csv

# Path to the SPMF JAR
SPMF_JAR_PATH = "PATH_TO_SPMF_JAR/spmf.jar"

# Root directory
BASE_FOLDER = "PATH_TO_LABEL_JSON_FILES"

# Folders for JSON files from AI and Non-AI tasks
AI_FOLDERS = ["AI_python_task", "AI_java_task"]
NON_AI_FOLDERS = ["Non_AI_python_task", "Non_AI_java_task"]

# Output files
AI_SPMF_INPUT_FILE = "OUTPUT_PATH/ai_spmf_input.txt"
AI_SPMF_OUTPUT_FILE = "OUTPUT_PATH/ai_spmf_output.txt"
AI_LABEL_MAPPING_FILE = "OUTPUT_PATH/ai_label_mapping.txt"
AI_CSV_OUTPUT = "OUTPUT_PATH/ai_sequential_patterns.csv"

NON_AI_SPMF_INPUT_FILE = "OUTPUT_PATH/non_ai_spmf_input.txt"
NON_AI_SPMF_OUTPUT_FILE = "OUTPUT_PATH/non_ai_spmf_output.txt"
NON_AI_LABEL_MAPPING_FILE = "OUTPUT_PATH/non_ai_label_mapping.txt"
NON_AI_CSV_OUTPUT = "OUTPUT_PATH/non_ai_sequential_patterns.csv"

# Load label_mapping.txt
def load_label_mapping(mapping_file):
    label_mapping = {}
    if os.path.exists(mapping_file):
        with open(mapping_file, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split(",", 1)
                if len(parts) == 2:
                    label_mapping[parts[1].strip()] = int(parts[0])  # Label1 -> ID
    return label_mapping

# Save label_mapping.txt
def save_label_mapping(mapping_file, label_mapping):
    with open(mapping_file, "w", encoding="utf-8") as f:
        for label, label_id in sorted(label_mapping.items(), key=lambda x: x[1]):
            f.write(f"{label_id},{label}\n")

# Read JSON and convert to ID sequences, **sorted by timestamp**
def extract_labels_from_json(folders, label_mapping):
    sequences = []

    for folder in folders:
        folder_path = os.path.join(BASE_FOLDER, folder)
        if not os.path.exists(folder_path):
            print(f"⚠️ Folder {folder_path} does not exist. Skipping.")
            continue

        for filename in os.listdir(folder_path):
            if filename.endswith(".json"):
                file_path = os.path.join(folder_path, filename)
                with open(file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)

                    # Sort by `Timestamps["start"]` in ascending order
                    logs_sorted = sorted(data.get("logs", []), key=lambda x: x["Timestamps"]["start"])

                    sequence = []
                    for log in logs_sorted:
                        label = log.get("Label1")
                        if not label:
                            continue
                        if label not in label_mapping:
                            continue  # Skip unknown labels
                        sequence.append(label_mapping[label])

                    if sequence:
                        sequences.append(sequence)

    return sequences, label_mapping


# Save sequences in SPMF format
def save_to_spmf_format(sequences, output_file):
    with open(output_file, "w", encoding="utf-8") as f:
        for sequence in sequences:
            line = " ".join(map(str, sequence)) + " -1 -2\n"
            f.write(line)

# Run SPMF CloSpan
    # We use CloSpan (Closed Sequential Pattern Mining) to avoid redundant subsequences,
    # so the result set contains only the most representative (non-subsumed) patterns.
    # This reduces noise and focuses on closed patterns that best summarize the data.
    #
    # The minimum support threshold is set to 10%, meaning a pattern must appear
    # in at least 10% of sequences to be considered frequent.
    # This threshold balances the trade-off between pattern significance and result size:
    # - Higher thresholds may miss interesting patterns,
    # - Lower thresholds may yield too many patterns, many of which are trivial.
def run_spmf(input_file, output_file, min_support="10%"):
    command = f'java -jar "{SPMF_JAR_PATH}" run CloSpan "{input_file}" "{output_file}" {min_support}'
    os.system(command)

    time.sleep(2)  # Wait for SPMF to finish

    if not os.path.exists(output_file):
        print(f"⚠️ SPMF failed. Output file not found: {output_file}")
        return False
    return True

# Read SPMF output, map back to Label1, and save as CSV
def read_spmf_output(output_file, label_mapping, csv_output):
    reverse_mapping = {v: k for k, v in label_mapping.items()}  # ID -> Label1
    patterns = []

    if os.path.exists(output_file):
        with open(output_file, "r", encoding="utf-8") as f:
            for line in f:
                items = line.strip().split()

                if "#SUP:" in items:
                    sup_index = items.index("#SUP:")
                    pattern = items[:sup_index]  # Pattern items
                    support = items[sup_index + 1]  # Support count

                    translated_pattern = [reverse_mapping.get(int(i), i) if i.isdigit() else i for i in pattern]
                    
                    if support.isdigit():
                        patterns.append([" -> ".join(translated_pattern), support])
                    else:
                        print(f"⚠️ Invalid support value: {' '.join(items)}")

    # Save to CSV
    with open(csv_output, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Pattern", "Support"])
        writer.writerows(patterns)

# Full SPMF process
def process_spmf(folders, spmf_input, spmf_output, label_mapping_file, csv_output):
    # 1️⃣ Load existing label_mapping.txt
    label_mapping = load_label_mapping(label_mapping_file)

    # 2️⃣ Parse JSON files, sort by timestamp, add new labels
    sequences, label_mapping = extract_labels_from_json(folders, label_mapping)

    # 3️⃣ Save updated label_mapping.txt
    save_label_mapping(label_mapping_file, label_mapping)

    # 4️⃣ Save in SPMF format
    save_to_spmf_format(sequences, spmf_input)

    # 5️⃣ Run SPMF and convert output to CSV
    if run_spmf(spmf_input, spmf_output):
        read_spmf_output(spmf_output, label_mapping, csv_output)

# Execute
if __name__ == "__main__":
    print("🚀 Processing AI tasks...")
    process_spmf(AI_FOLDERS, AI_SPMF_INPUT_FILE, AI_SPMF_OUTPUT_FILE, AI_LABEL_MAPPING_FILE, AI_CSV_OUTPUT)
    print(f"✅ AI sequential patterns extracted and saved to {AI_CSV_OUTPUT}")

    print("\n🚀 Processing Non-AI tasks...")
    process_spmf(NON_AI_FOLDERS, NON_AI_SPMF_INPUT_FILE, NON_AI_SPMF_OUTPUT_FILE, NON_AI_LABEL_MAPPING_FILE, NON_AI_CSV_OUTPUT)
    print(f"✅ Non-AI sequential patterns extracted and saved to {NON_AI_CSV_OUTPUT}")
