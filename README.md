# 🚀 AutoCleanML – Intelligent Automated Data Cleaning Framework

![Python](https://img.shields.io/badge/Python-3.9+-blue.svg)
![Machine Learning](https://img.shields.io/badge/Machine%20Learning-Scikit--Learn-orange)
![Data Processing](https://img.shields.io/badge/Data%20Processing-Pandas%20%7C%20Polars-green)
![API](https://img.shields.io/badge/API-FastAPI-red)
![License](https://img.shields.io/badge/License-MIT-yellow)

AutoCleanML is an intelligent **data preprocessing framework** that automatically detects and resolves common **data quality issues** such as missing values, outliers, inconsistent formats, and schema anomalies.

The system combines **rule-based techniques, machine learning strategies, and LLM-assisted reasoning** to generate explainable and scalable **data-cleaning pipelines**.

The goal of this project is to **automate the most time-consuming stage of ML pipelines — data preprocessing**, enabling faster experimentation and reliable model development.

---

# ✨ Key Features

## 🔍 Automated Data Quality Detection

Automatically identifies:

- Missing values  
- Outliers  
- Duplicate records  
- Schema inconsistencies  
- Invalid data formats  

---

## 🧠 Intelligent Cleaning Strategies

Applies optimal preprocessing techniques such as:

- Statistical imputation  
- Outlier detection and removal  
- Data normalization  
- Type correction  
- Rule-based transformations  

---

## 🤖 LLM-Assisted Reasoning

Leverages **Large Language Models** to:

- Interpret dataset schema  
- Suggest appropriate preprocessing strategies  
- Generate explainable cleaning pipelines  

---

## ⚡ High Performance Processing

Supports high-performance data processing using:

- **Polars**
- **Pandas**

This enables efficient processing of **large-scale datasets**.

---

## 🔁 Feedback-Based Learning

AutoCleanML adapts over time using **feedback-driven improvements**, enabling smarter preprocessing decisions in future runs.

---

## 🌐 API-Based Architecture

Provides **REST APIs** using **FastAPI**, allowing seamless integration into:

- ML pipelines  
- Data engineering workflows  
- Automated analytics systems  

---

# 🏗 System Architecture
Dataset Input
│
▼
Data Profiling Module
│
▼
Issue Detection Engine
│
▼
Strategy Recommendation
(Rules + ML + LLM)
│
▼
Data Cleaning Pipeline
│
▼
Clean Dataset Output


---

# 🛠 Tech Stack

### Programming
- Python

### Data Processing
- Pandas  
- Polars  
- NumPy  

### Machine Learning
- Scikit-learn  

### Backend / API
- FastAPI  

### Tools
- Git  
- Logging  
- Pipeline Management  

---

# 📂 Project Structure
AutoCleanML/
│
├── ACM/
│ ├── core/ # Core cleaning engine
│ ├── handlers/ # Data processing handlers
│ ├── pipeline/ # Cleaning pipeline logic
│ ├── utils/ # Utility functions
│ └── run.py # Main entry point
│
├── datasets/ # Sample datasets
├── configs/ # Configuration files
├── logs/ # System logs
├── requirements.txt
└── README.md

---

# ⚙️ Installation

### 1️⃣ Clone the Repository

```bash
git clone https://github.com/agrawalayush29/AutoCleanML.git
cd AutoCleanML
2️⃣ Create Virtual Environment
python -m venv venv
3️⃣ Activate Virtual Environment

Windows

venv\Scripts\activate

Mac / Linux

source venv/bin/activate
4️⃣ Install Dependencies
pip install -r requirements.txt
```
---
## ▶️ Usage

Run the system with a dataset:

```bash
python ACM/run.py --input path_to_dataset.csv
Example:

python ACM/run.py --input datasets/sample_data.csv
```
The system will:

Profile the dataset

Detect anomalies

Generate cleaning strategies

Produce a cleaned dataset

## 🔄 Example Workflow
Raw Dataset
    ↓
Data Profiling
    ↓
Issue Detection
    ↓
Strategy Selection
    ↓
Automated Cleaning
    ↓
Clean Dataset Ready for ML

---

## 🎯 Use Cases

- Machine learning data preprocessing  
- Automated data quality management  
- Data engineering pipelines  
- Rapid ML experimentation
  
## 🚀 Future Improvements

- Automated feature engineering  
- Reinforcement learning for strategy optimization  
- Data warehouse integrations  
- Web dashboard for monitoring pipelines  
- Distributed processing support  

---

## 👨‍💻 Author

**Ayush Agrawal**

📧 Email  
ayush.2601agrawal@gmail.com  

🔗 LinkedIn  
https://www.linkedin.com/in/ayush-agrawal-1825582a0  

💻 GitHub  
https://github.com/agrawalayush29
