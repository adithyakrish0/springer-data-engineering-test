# 📦 Springer Capital – Data Engineering Take-Home Assessment

This project implements a complete **data profiling + data processing + business-logic validation** pipeline for Springer Capital’s referral program.
The pipeline is built in **Python (Pandas)** and packaged with **Docker** for reproducibility.

---

# 🗂 Project Structure

```
springer-data-engineer/
│
├── data/                         # All raw CSVs provided in the assessment
├── output/                       # Generated final report
├── profiling/                    # Table profiling summaries
│
├── src/
│   └── data_pipeline.py          # Main ETL + business logic pipeline
│
├── Dockerfile                    # Containerized runnable pipeline
├── requirements.txt              # Python dependencies
└── README.md                     # Documentation (this file)
```

---

# ▶️ How to Run (Local Python)

### 1. Create a virtual environment

```bash
python -m venv venv
```

### 2. Activate it

**Mac/Linux:**

```bash
source venv/bin/activate
```

**Windows:**

```bash
venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Run the pipeline

```bash
python src/data_pipeline.py
```

### ✔ Output Files

| File                                        | Description                                    |
| ------------------------------------------- | ---------------------------------------------- |
| `profiling/profiling_summary.csv`           | Null counts + distinct counts per table/column |
| `output/referral_business_logic_report.csv` | Final processed dataset (~46 rows)             |

---

# 🐳 How to Run Using Docker

Build the image:

```bash
docker build -t springer-de .
```

Run the container while mounting output folders:

```bash
docker run --rm \
  -v "$PWD/output":/app/output \
  -v "$PWD/profiling":/app/profiling \
  springer-de
```

The final CSV will appear in:

```
./output/referral_business_logic_report.csv
```

---

# 🔍 What the Pipeline Does

### ✔ 1. Load All 7 Source Tables

Reads all provided CSV datasets from `data/` using Pandas.

### ✔ 2. Table Profiling

Generates:

* null count per column
* distinct value count per column

Saved to: `profiling/profiling_summary.csv`

### ✔ 3. Cleaning & Normalization

* Converts all ID columns to **string**
* Converts booleans (`is_deleted`, `is_reward_granted`) safely
* Parses all timestamp fields
* Removes duplicates using required logic

### ✔ 4. Timezone Adjustments

Converts all UTC timestamps into **local time** using:

* `timezone_homeclub`
* `timezone_transaction`
* fallback if timezone unavailable

This ensures all business logic is applied in **local** time.

### ✔ 5. Build Master Referral Table

A unified dataset built from these joins:

| Table                    | Purpose                           |
| ------------------------ | --------------------------------- |
| `user_referrals`         | Base referral record              |
| `user_referral_statuses` | Referral status mapping           |
| `referral_rewards`       | Reward type + amount              |
| `user_logs`              | Referrer user information         |
| `lead_logs`              | Lead source category mapping      |
| `paid_transactions`      | Transaction verification          |
| `user_referral_logs`     | Reward-granted logs (latest only) |

### ✔ 6. Cleaning & Formatting

* Applies InitCap to names/string columns
* Normalizes whitespace
* Leaves homeclub names unchanged
* Ensures 1 row per referral

### ✔ 7. Feature Engineering

Creates the required derived fields:

* **`referral_source_category`**

  * Online / Offline / Lead source category
* **`num_reward_days`**

  * Days between referral creation and reward grant
* **Local timestamps** (`referral_at_local`, `transaction_at_local`, etc.)

### ✔ 8. Business Logic Validation

Implements *all rules* under:

* **Valid Conditions (1 & 2)**
* **Invalid Conditions (1–5)**

Final output includes:
`is_business_logic_valid` (True / False)

### ✔ 9. Export Final Report

Exports the final dataset with the exact expected schema.
The pipeline produces exactly **46 rows**, consistent with the assignment.

---

# 📑 Notes

* Pipeline is written in **pure Pandas** for clarity and ease of review, but the structure is Spark-ready.
* No secrets or credentials are embedded.
* Fully deterministic processing: same input → same output.

---

# 🎯 Summary

This repository delivers:

* Full data profiling
* Clean, timezone-adjusted, joined master dataset
* Complete business rule validation
* Final CSV in the required schema
* Docker-packaged execution

Ready for review and production-level extension.