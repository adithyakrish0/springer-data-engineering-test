# src/data_pipeline.py

from pathlib import Path
from typing import List

import numpy as np
import pandas as pd


# ---------- CONFIG ----------

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "output"
PROFILING_DIR = BASE_DIR / "profiling"

OUTPUT_DIR.mkdir(exist_ok=True)
PROFILING_DIR.mkdir(exist_ok=True)


# ---------- HELPERS ----------

def load_csv(filename: str, parse_dates: List[str] = None) -> pd.DataFrame:
    """Load a CSV from the /data folder with optional datetime parsing."""
    path = DATA_DIR / filename
    if parse_dates is None:
        return pd.read_csv(path)
    return pd.read_csv(path, parse_dates=parse_dates)


def profile_dataframe(df: pd.DataFrame, table_name: str) -> pd.DataFrame:
    """Simple profiling: null count + distinct count for each column."""
    return pd.DataFrame(
        {
            "table": table_name,
            "column": df.columns,
            "null_count": df.isna().sum().values,
            "distinct_count": df.nunique(dropna=True).values,
        }
    )


def save_profiling(profiles: List[pd.DataFrame]) -> None:
    """Save profiling summary to /profiling."""
    all_prof = pd.concat(profiles, ignore_index=True)
    all_prof.to_csv(PROFILING_DIR / "profiling_summary.csv", index=False)


def to_local_time(utc_series: pd.Series, tz_series: pd.Series) -> pd.Series:
    """Convert naive UTC timestamps to local time using row-wise timezones.

    Returns timezone-naive LOCAL timestamps.
    """
    s = pd.to_datetime(utc_series, utc=True, errors="coerce")

    def convert(row):
        ts, tz = row
        if pd.isna(ts) or pd.isna(tz):
            return pd.NaT
        try:
            return ts.tz_convert(str(tz)).tz_localize(None)
        except Exception:
            # Fallback: return UTC as naive if timezone string is invalid
            return ts.tz_localize(None)

    return pd.DataFrame({"ts": s, "tz": tz_series}).apply(convert, axis=1)


def initcap_except_null(s: pd.Series) -> pd.Series:
    """Apply InitCap (title case) while leaving NaN as NaN."""
    return s.fillna("").str.strip().str.title().replace({"": np.nan})


# ---------- MAIN PIPELINE ----------

def main() -> None:
    # 1. LOAD DATA
    lead_logs = load_csv("lead_log.csv", parse_dates=["created_at"])
    user_referrals = load_csv(
        "user_referrals.csv", parse_dates=["referral_at", "updated_at"]
    )
    user_referral_logs = load_csv(
        "user_referral_logs.csv", parse_dates=["created_at"]
    )
    user_logs = load_csv(
        "user_logs.csv", parse_dates=["membership_expired_date"]
    )
    user_referral_statuses = load_csv(
        "user_referral_statuses.csv", parse_dates=["created_at"]
    )
    referral_rewards = load_csv(
        "referral_rewards.csv", parse_dates=["created_at"]
    )
    paid_transactions = load_csv(
        "paid_transactions.csv", parse_dates=["transaction_at"]
    )

    # 2. DATA PROFILING
    profiling_tables = [
        profile_dataframe(lead_logs, "lead_logs"),
        profile_dataframe(user_referrals, "user_referrals"),
        profile_dataframe(user_referral_logs, "user_referral_logs"),
        profile_dataframe(user_logs, "user_logs"),
        profile_dataframe(user_referral_statuses, "user_referral_statuses"),
        profile_dataframe(referral_rewards, "referral_rewards"),
        profile_dataframe(paid_transactions, "paid_transactions"),
    ]
    save_profiling(profiling_tables)

    # 3. BASIC CLEANING / TYPE NORMALIZATION

    # lead_logs IDs
    for col in ["id", "lead_id"]:
        if col in lead_logs.columns:
            lead_logs[col] = lead_logs[col].astype(str)

    # user_referrals IDs
    for col in [
        "referral_id",
        "referrer_id",
        "referee_id",
        "referral_reward_id",
        "transaction_id",
        "user_referral_status_id",
    ]:
        if col in user_referrals.columns:
            user_referrals[col] = user_referrals[col].astype(str)

    # user_referral_logs IDs
    for col in ["id", "user_referral_id", "source_transaction_id"]:
        if col in user_referral_logs.columns:
            user_referral_logs[col] = user_referral_logs[col].astype(str)

    # user_logs IDs
    for col in ["id", "user_id"]:
        if col in user_logs.columns:
            user_logs[col] = user_logs[col].astype(str)

    # user_referral_statuses IDs
    if "id" in user_referral_statuses.columns:
        user_referral_statuses["id"] = user_referral_statuses["id"].astype(str)

    # referral_rewards IDs
    if "id" in referral_rewards.columns:
        referral_rewards["id"] = referral_rewards["id"].astype(str)

    # paid_transactions IDs
    if "transaction_id" in paid_transactions.columns:
        paid_transactions["transaction_id"] = paid_transactions["transaction_id"].astype(str)

    # Normalize booleans (with safety fillna)
    if "is_deleted" in user_logs.columns:
        user_logs["is_deleted"] = user_logs["is_deleted"].fillna(0).astype(bool)

    if "is_reward_granted" in user_referral_logs.columns:
        user_referral_logs["is_reward_granted"] = (
            user_referral_logs["is_reward_granted"].fillna(0).astype(bool)
        )

    # 4. TIMEZONE ADJUSTMENTS (UTC -> LOCAL)

    # 4.1 paid_transactions
    if "timezone_transaction" in paid_transactions.columns:
        paid_transactions["transaction_at_local"] = to_local_time(
            paid_transactions["transaction_at"],
            paid_transactions["timezone_transaction"],
        )
    else:
        paid_transactions["transaction_at_local"] = paid_transactions["transaction_at"]

    # 4.2 referrals with user timezone
    user_logs_tz = user_logs[["user_id", "timezone_homeclub"]].drop_duplicates()
    user_referrals = user_referrals.merge(
        user_logs_tz,
        how="left",
        left_on="referrer_id",
        right_on="user_id",
        suffixes=("", "_tz"),
    )

    if "timezone_homeclub" in user_referrals.columns:
        user_referrals["referral_at_local"] = to_local_time(
            user_referrals["referral_at"], user_referrals["timezone_homeclub"]
        )
        user_referrals["updated_at_local"] = to_local_time(
            user_referrals["updated_at"], user_referrals["timezone_homeclub"]
        )
    else:
        user_referrals["referral_at_local"] = user_referrals["referral_at"]
        user_referrals["updated_at_local"] = user_referrals["updated_at"]

    # 4.3 LATEST referral log per referral
    user_referral_logs_latest = (
        user_referral_logs.sort_values("created_at", ascending=False)
        .drop_duplicates(subset=["user_referral_id"], keep="first")
        .copy()
    )

    # attach timezone for reward_granted_at
    user_referral_logs_latest = user_referral_logs_latest.merge(
        user_referrals[["referral_id", "timezone_homeclub"]],
        how="left",
        left_on="user_referral_id",
        right_on="referral_id",
        suffixes=("", "_ref"),
    )

    user_referral_logs_latest["reward_granted_at_local"] = to_local_time(
        user_referral_logs_latest["created_at"],
        user_referral_logs_latest["timezone_homeclub"],
    )

    # 5. BUILD MASTER REFERRAL TABLE

    master = user_referrals.copy()

    # 5.1 statuses
    master = master.merge(
        user_referral_statuses[["id", "description"]].drop_duplicates(),
        how="left",
        left_on="user_referral_status_id",
        right_on="id",
        suffixes=("", "_status"),
    )
    master.rename(columns={"description": "referral_status"}, inplace=True)

    # 5.2 rewards
    master = master.merge(
        referral_rewards[["id", "reward_value", "reward_type"]].drop_duplicates(),
        how="left",
        left_on="referral_reward_id",
        right_on="id",
        suffixes=("", "_reward"),
    )

    # 5.3 referrer info
    referrer_info = (
        user_logs[
            [
                "user_id",
                "name",
                "phone_number",
                "homeclub",
                "membership_expired_date",
                "is_deleted",
            ]
        ]
        .drop_duplicates("user_id")
        .copy()
    )

    master = master.merge(
        referrer_info,
        how="left",
        left_on="referrer_id",
        right_on="user_id",
        suffixes=("", "_ref_user"),
    )

    master.rename(
        columns={
            "name": "referrer_name_full",
            "phone_number": "referrer_phone_number",
            "homeclub": "referrer_homeclub",
            "membership_expired_date": "referrer_membership_expired_date",
            "is_deleted": "referrer_is_deleted",
        },
        inplace=True,
    )

    # 5.4 lead info
    if {"lead_id", "source_category"}.issubset(lead_logs.columns):
        lead_info = lead_logs[["lead_id", "source_category"]].drop_duplicates()
        master = master.merge(
            lead_info,
            how="left",
            left_on="referee_id",
            right_on="lead_id",
            suffixes=("", "_lead"),
        )
    else:
        master["source_category"] = np.nan

    # 5.5 transactions
    txn_info = (
        paid_transactions[
            [
                "transaction_id",
                "transaction_status",
                "transaction_at_local",
                "transaction_location",
                "transaction_type",
            ]
        ]
        .drop_duplicates("transaction_id")
        .copy()
    )

    master = master.merge(txn_info, how="left", on="transaction_id")

    # 5.6 referral logs (LATEST ONLY) - make sure we keep the log id as referral_details_id
    log_info = user_referral_logs_latest[
        ["user_referral_id", "id", "is_reward_granted", "reward_granted_at_local"]
    ].copy()
    log_info.rename(columns={"id": "referral_details_id"}, inplace=True)

    master = master.merge(
        log_info,
        how="left",
        left_on="referral_id",
        right_on="user_referral_id",
        suffixes=("", "_log"),
    )

    # Drop the status/reward helper id columns if still present
    for col in ["id", "user_id", "lead_id", "user_referral_id"]:
        if col in master.columns:
            master.drop(columns=[col], inplace=True)

    # Ensure 1 row per referral
    master = master.drop_duplicates(subset=["referral_id"], keep="first")

    # 6. STRING FORMATTING
    for col in ["referee_name", "referral_status", "transaction_location", "transaction_type"]:
        if col in master.columns:
            master[col] = initcap_except_null(master[col])

    if "referrer_name_full" in master.columns:
        master["referrer_name"] = initcap_except_null(master["referrer_name_full"])

    # 7. REFERRAL SOURCE CATEGORY
    def compute_source_category(row: pd.Series) -> str | float:
        src = str(row.get("referral_source", "")).strip()
        if src == "User Sign Up":
            return "Online"
        if src == "Draft Transaction":
            return "Offline"
        if src == "Lead":
            return row.get("source_category")
        return np.nan

    master["referral_source_category"] = master.apply(compute_source_category, axis=1)

    # 8. NUM REWARD DAYS
    master["num_reward_days"] = (
        pd.to_datetime(master["reward_granted_at_local"], errors="coerce")
        - pd.to_datetime(master["referral_at_local"], errors="coerce")
    ).dt.days

    # 9. BUSINESS LOGIC VALIDATION
    master["reward_value"] = pd.to_numeric(master["reward_value"], errors="coerce")
    master["referrer_membership_expired_date"] = pd.to_datetime(
        master["referrer_membership_expired_date"], errors="coerce"
    )
    master["is_reward_granted"] = master["is_reward_granted"].fillna(False).astype(bool)
    master["referrer_is_deleted"] = master["referrer_is_deleted"].fillna(False).astype(bool)

    reward_value_gt0 = master["reward_value"].fillna(0) > 0
    has_txn_id = master["transaction_id"].notna() & (master["transaction_id"] != "nan")
    txn_status_paid = master["transaction_status"].fillna("").str.upper() == "PAID"
    txn_type_new = master["transaction_type"].fillna("").str.upper() == "NEW"

    txn_at = pd.to_datetime(master["transaction_at_local"], errors="coerce")
    ref_at = pd.to_datetime(master["referral_at_local"], errors="coerce")

    txn_after_ref = (txn_at > ref_at) & txn_at.notna() & ref_at.notna()
    same_month = (
        (txn_at.dt.to_period("M") == ref_at.dt.to_period("M"))
        & txn_at.notna()
        & ref_at.notna()
    )

    membership_exp = pd.to_datetime(
        master["referrer_membership_expired_date"], errors="coerce"
    )
    membership_not_expired = (
        (membership_exp.dt.date >= txn_at.dt.date)
        & membership_exp.notna()
        & txn_at.notna()
    )

    referrer_not_deleted = ~master["referrer_is_deleted"]
    reward_granted = master["is_reward_granted"]

    status_berhasil = master["referral_status"].fillna("").str.lower() == "berhasil"
    status_pending_or_failed = master["referral_status"].fillna("").str.lower().isin(
        ["menunggu", "tidak berhasil"]
    )
    reward_missing_or_zero = master["reward_value"].isna() | (
        master["reward_value"] == 0
    )

    # VALID
    valid_c1 = (
        reward_value_gt0
        & status_berhasil
        & has_txn_id
        & txn_status_paid
        & txn_type_new
        & txn_after_ref
        & same_month
        & membership_not_expired
        & referrer_not_deleted
        & reward_granted
    )
    valid_c2 = status_pending_or_failed & reward_missing_or_zero

    # INVALID
    invalid_c1 = reward_value_gt0 & ~status_berhasil
    invalid_c2 = reward_value_gt0 & ~has_txn_id
    invalid_c3 = reward_missing_or_zero & has_txn_id & txn_status_paid & txn_after_ref
    invalid_c4 = status_berhasil & reward_missing_or_zero
    invalid_c5 = (txn_at < ref_at) & txn_at.notna() & ref_at.notna()

    invalid_any = invalid_c1 | invalid_c2 | invalid_c3 | invalid_c4 | invalid_c5

    master["is_business_logic_valid"] = np.where(
        valid_c1 | valid_c2,
        True,
        np.where(invalid_any, False, False),
    )

    # 10. FINAL REPORT
    if "referee_phone" not in master.columns:
        master["referee_phone"] = np.nan

    report_cols = {
        "referral_details_id": "referral_details_id",
        "referral_id": "referral_id",
        "referral_source": "referral_source",
        "referral_source_category": "referral_source_category",
        "referral_at": "referral_at_local",
        "referrer_id": "referrer_id",
        "referrer_name": "referrer_name",
        "referrer_phone_number": "referrer_phone_number",
        "referrer_homeclub": "referrer_homeclub",
        "referee_id": "referee_id",
        "referee_name": "referee_name",
        "referee_phone": "referee_phone",
        "referral_status": "referral_status",
        "num_reward_days": "num_reward_days",
        "transaction_id": "transaction_id",
        "transaction_status": "transaction_status",
        "transaction_at": "transaction_at_local",
        "transaction_location": "transaction_location",
        "transaction_type": "transaction_type",
        "updated_at": "updated_at_local",
        "reward_granted_at": "reward_granted_at_local",
        "reward_type": "reward_type",
        "is_business_logic_valid": "is_business_logic_valid",
    }

    existing_cols = [v for v in report_cols.values() if v in master.columns]
    final_df = master[existing_cols].copy()

    col_mapping = {v: k for k, v in report_cols.items() if v in existing_cols}
    final_df.columns = [col_mapping.get(c, c) for c in final_df.columns]

    for col in final_df.select_dtypes(include=["object"]).columns:
        final_df[col] = final_df[col].fillna("")

    if "num_reward_days" in final_df.columns:
        final_df["num_reward_days"] = (
            final_df["num_reward_days"].fillna(0).astype(int)
        )

    output_path = OUTPUT_DIR / "referral_business_logic_report.csv"
    final_df.to_csv(output_path, index=False)

    print(f"Report saved to: {output_path}")
    print(f"Total rows in report: {len(final_df)}")

    if "is_business_logic_valid" in final_df.columns:
        valid_count = final_df["is_business_logic_valid"].sum()
        invalid_count = len(final_df) - valid_count
        print(f"Valid records: {valid_count}")
        print(f"Invalid records: {invalid_count}")


if __name__ == "__main__":
    main()
