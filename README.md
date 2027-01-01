# AutoCleanML

AutoCleanML finds and fixes common problems in tabular datasets, and records the reason for each change. It reads CSV or Parquet files and returns a cleaned dataset, a report, and a log of every operation.

You can run it from the command line, a Streamlit app, a REST API, or a React dashboard.

## What it does

1. **Profiles the data:** types, missing values, distributions, and correlations.
2. **Works out what each column means:** for example an ID, a category, a date, or a currency.
3. **Chooses a method for each problem** from statistics and domain rules.
4. **Cleans the data:** missing values, duplicates, outliers, types, and encoding.
5. **Validates and reports:** a quality score, charts, column lineage, and train and test files.

Domain rules are included for banking, healthcare, HR, retail, and telecom.

**Feedback:** you can rate a cleaning decision, and the knowledge base records how often each method was rated correct or wrong.

**Optional LLM:** a local model through Ollama can help interpret columns. It is off by default; set `use_llm: true` in `project/config/default_config.yaml` to use it.

## Setup

```bash
git clone https://github.com/agrawalayush29/AutoCleanML.git
cd AutoCleanML/project
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements_v4.txt
```

## Run

From the `project` folder:

| Interface | Command |
| --- | --- |
| Command line | `python run.py --input path/to/data.csv --no-ui` |
| Streamlit app | `streamlit run src/ui/app.py` |
| REST API | `uvicorn src.api.api:app --port 8000` |

Results are written to `project/outputs/`. Add `--target-col`, `--ml-task`, or `--domain` to guide the command line run.

For the React dashboard, start the API and then, in a second terminal:

```bash
cd website
npm install
npm run dev
```

It opens at http://localhost:3000.

## Main API routes

| Route | Purpose |
| --- | --- |
| `POST /pipeline/upload` | Upload a file and get a preview |
| `POST /pipeline/start/{job_id}` | Start cleaning |
| `GET /pipeline/status/{job_id}` | Progress and logs |
| `GET /pipeline/results/{job_id}` | Quality score and operations |
| `GET /pipeline/download/{job_id}/{file_path}` | Download an output file |

Interactive documentation is at http://localhost:8000/docs while the API is running. Jobs are kept in memory, so run the API as a single process.

## Tests

```bash
pip install pytest
python -m pytest tests
```

## Project structure

```
project/
  run.py             command line entry point
  src/profiler/      loading and profiling
  src/semantic/      column meaning and optional LLM
  src/intelligence/  rules, strategy choice, lineage
  src/transformation/ cleaning and encoding
  src/validation/    quality checks
  src/feedback/      user ratings
  src/api/           FastAPI service
  src/ui/            Streamlit app
  config/            settings and domain rules
website/             React dashboard
```

## Tools

Python, Polars, Pandas, scikit-learn, FastAPI, Streamlit, React

## Author

Ayush Agrawal: [LinkedIn](https://www.linkedin.com/in/ayush-agrawal-1825582a0) · [GitHub](https://github.com/agrawalayush29)
