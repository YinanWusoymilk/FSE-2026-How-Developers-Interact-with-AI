# fse-developer-AI-Interaction

This repository is the **replication package** for the FSE-submitted paper:  
**"How Do Developers Interact with AI? An Exploratory Study on Modeling Developer Programming Behavior"**

This repository provides selected materials and data analysis from our study, including the annotation tool, surveys, experiment results, and analyses for each research question (RQ1–RQ3).

Please note that data containing personally identifiable information (PII) collected from participants are not included in this package due to privacy considerations and restrictions imposed by our Institutional Review Board (IRB).

---


## Repository Structure

### 1. Annotation Tool
- A browser-based annotation tool that allows annotating programming behavior using **four dimensions** (Intention, Action, Supporting Tool, Emotion).
- Includes a `README` file with setup and usage instructions.

---

### 2. Surveys
- **Pre-survey:** Collects participants’ background information, programming experience and etc.
- **Post-survey:** Collects participants’ feedback after completing the tasks steps.

---
### 3. Experiment Setup
- This section describes the programming tasks (Python Task and Java task), the interview question bank, and the overall study steps.



### 4. Task Completion Results
- Contains processed results collected from participants.
- Includes:
  - Task completion statistics
  - AI Assistants Reported by Participants in AI-assisted groups
  - Annotation Tool Feedback Responses (Optional)

---

### 5. RQ1 - S-ISAE Model
- Table 1 presents the proposed S-IASE model, which characterizes developer behavior along four dimensions: intention, action, supporting tools, and emotion.
- Table 2 summarizes the annotation statistics for each dimension. It reports the number of categories and the total number of occurrences across the four participant groups (AI–Python, Non-AI–Python, AI–Java, and Non-AI–Java).

---

### 6. RQ2 — Aggregated Patterns 

- In RQ2, we mainly compare AI-assisted vs. non-AI-assisted participants across four dimensions (Intention, Action, Supporting Tool, Emotion).

- Procedure:
  - Counted the number of occurrences for each dimension.
  - Calculated the mean occurrences per participant (Stats Sum - Raw Count.csv).
  - Computed the relative difference per task and averaged across tasks (Stats Sum - Aggrageted Count.csv).
  - We also include the boxplots of four dimensions' occurences and the script of analyzing significance difference.

- Statistical Analysis:
  - Primary Analysis (Per-Participant): We fitted Ordinary Least Squares (OLS) regression models with heteroscedasticity-robust standard errors (HC3) to evaluate per-participant aggregated data. To account for multiple comparisons, p-values were adjusted using the Benjamini–Hochberg false discovery rate (FDR) correction.
  - Robustness Check (Interval-Level): We applied Linear Mixed-Effects Models (LMM) for the continuous emotion dimension and Generalized Estimating Equations (GEE) for categorical dimensions.

---

### 7. RQ3 — Seuquential Patterns
- Clospon Results Folder Contains the script and results of sequential pattern mining across four dimensions of the S-IASE model. We applied the CloSpan algorithm with a minimum support threshold of 10%, 


- Interview Analysis Folder includes two files that document how our semi-structured interview data were analyzed using a socio-technical grounded theory (STGT) approach:

  - Interview-Analysis-Code-Book : provides illustrative examples of how raw interview quotes (paraphrased for privacy) were coded. Please note that only a subset of representative quotes is included here, as raw transcripts cannot be shared due to IRB and privacy restrictions.

  - STGT Findings Analysis: presents the higher-level analytic synthesis.



