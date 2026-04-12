# INSTALL
 
## Installation Steps
 
### 1. Install Python
 
Ensure Python 3.8+ is installed on your system. You can verify by running:
 
```bash
python --version
```
 
or
 
```bash
python3 --version
```
 
### 2. Install Dependencies
 
Navigate to the annotation tool directory and install the required package:
 
```bash
cd Annotation Tool
pip install bottle
```
 
### 3. Run the Annotation Tool
 
```bash
cd app_study
python server.py -p data/inni_template.json
```
 
If your system uses `python3`:
 
```bash
python3 server.py -p data/inni_template.json
```
 
### 4. Verify Installation
 
Open your browser and navigate to:
 
```
http://localhost:8080/
```
 
If the installation is successful, you should see the annotation tool interface with a video upload area and annotation controls (intention, action, supporting tool, and emotion dropdowns).
 
### 5. Quick Test
 
To confirm the tool is working:
 
1. Click `Choose File` and select any screen recording video file.
2. Click `Load Video` to load it into the tool.
3. Set a start and end time, select an intention, an action-tool pair, and an emotion valence.
4. Click `Add Log` — the annotation should appear in the Logs Table.
5. The annotation is saved to `app_study/data/inni_template.json`.
 
## Other Artifact Components
 
The remaining materials (surveys, experiment setup, task completion results, RQ1–RQ3 analysis results) are provided as PDF, CSV, and text files. No installation is required — they can be opened directly with any standard viewer.