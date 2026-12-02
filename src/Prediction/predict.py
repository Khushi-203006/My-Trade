
import pandas as pd
import joblib
from pathlib import Path
from sqlalchemy import create_engine, inspect, text
import tkinter as tk
from tkinter import ttk

# ============================================================
# PATHS
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[2]

FEATURE_FILE = (
    BASE_DIR / "data" / "processed" / "ml_features.csv"
)

MODEL_FILE = (
    BASE_DIR / "src" / "Prediction" / "model.pkl"
)

PREDICTION_DIR = (
    BASE_DIR / "data" / "predictions"
)

PREDICTION_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# ============================================================
# MYSQL CONNECTION
# ============================================================

DB_USER = "root"
DB_PASSWORD = "khushi"
DB_HOST = "localhost"
DB_PORT = "3306"
DB_NAME = "stock_prediction"

engine = create_engine(
    f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@"
    f"{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

print("Connected to prediction database successfully.")


# ============================================================
# FEATURES USED BY THE MODEL
# ============================================================

def show_prediction_window(
    predictions_df,
    history_df,
    prediction_date,
    csv_path,
    eligible_count
):
    """
    Display daily stock predictions and prediction history
    in a Tkinter desktop window.
    """

    root = tk.Tk()
    root.title("My-Trade | Stock Prediction System")
    root.geometry("1150x720")
    root.minsize(950, 600)

    # ---------- MAIN CONTAINER ----------
    main_frame = ttk.Frame(root, padding=15)
    main_frame.pack(fill="both", expand=True)

    # ---------- TITLE ----------
    title = ttk.Label(
        main_frame,
        text="MY-TRADE STOCK PREDICTION SYSTEM",
        font=("Arial", 20, "bold")
    )
    title.pack(pady=(5, 15))

    subtitle = ttk.Label(
        main_frame,
        text=f"Prediction Date: {prediction_date}",
        font=("Arial", 11)
    )
    subtitle.pack(pady=(0, 15))

    # ---------- SUMMARY ----------
    summary_frame = ttk.LabelFrame(
        main_frame,
        text="Prediction Summary",
        padding=12
    )
    summary_frame.pack(fill="x", pady=10)

    summary_text = (
        f"Stocks qualifying (Probability >= 60%): {eligible_count}     "
        f"Total predictions saved: {len(predictions_df)}"
    )

    ttk.Label(
        summary_frame,
        text=summary_text,
        font=("Arial", 11, "bold")
    ).pack(anchor="w")

    # ---------- NOTEBOOK / TABS ----------
    notebook = ttk.Notebook(main_frame)
    notebook.pack(fill="both", expand=True, pady=10)

    # ==================================================
    # TAB 1: TOP 10 PREDICTIONS
    # ==================================================

    prediction_tab = ttk.Frame(notebook, padding=10)
    notebook.add(prediction_tab, text="Top 10 Predictions")

    columns = (
        "Rank",
        "Symbol",
        "Company",
        "Close",
        "Probability_UP",
        "Predicted"
    )

    tree = ttk.Treeview(
        prediction_tab,
        columns=columns,
        show="headings",
        height=12
    )

    for column in columns:
        tree.heading(column, text=column)
        tree.column(column, anchor="center", width=140)

    tree.column("Company", width=250)

    # Add scrollbar
    scrollbar = ttk.Scrollbar(
        prediction_tab,
        orient="vertical",
        command=tree.yview
    )
    tree.configure(yscrollcommand=scrollbar.set)

    tree.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    for _, row in predictions_df.iterrows():
        tree.insert(
            "",
            "end",
            values=(
                row["prediction_rank"],
                row["Symbol"],
                row["Company"],
                f"{row['Close']:.2f}",
                f"{row['Probability_UP']:.2%}",
                row["Predicted"]
            )
        )

    # ==================================================
    # TAB 2: PREDICTION HISTORY
    # ==================================================

    history_tab = ttk.Frame(notebook, padding=10)
    notebook.add(history_tab, text="Prediction History")

    history_columns = (
        "Prediction Date",
        "Total Predictions"
    )

    history_tree = ttk.Treeview(
        history_tab,
        columns=history_columns,
        show="headings",
        height=15
    )

    for column in history_columns:
        history_tree.heading(column, text=column)
        history_tree.column(column, anchor="center", width=250)

    history_tree.pack(fill="both", expand=True)

    for _, row in history_df.iterrows():
        history_tree.insert(
            "",
            "end",
            values=(
                str(row["prediction_date"]),
                row["total_predictions"]
            )
        )

    # ---------- CSV LOCATION ----------
    csv_frame = ttk.LabelFrame(
        main_frame,
        text="Saved Prediction File",
        padding=10
    )
    csv_frame.pack(fill="x", pady=10)

    ttk.Label(
        csv_frame,
        text=str(csv_path),
        wraplength=1050
    ).pack(anchor="w")

    # ---------- CLOSE BUTTON ----------
    ttk.Button(
        main_frame,
        text="Close Application",
        command=root.destroy
    ).pack(pady=8)

    root.mainloop()


FEATURES = [
    "PreviousReturn",
    "PreviousRangePct",
    "PreviousGapPct",
    "Return3D",
    "Return5D",
    "Return10D",
    "SMA5",
    "SMA10",
    "PriceVsSMA5",
    "PriceVsSMA10",
    "AvgVolume5D",
    "AvgVolume10D",
    "VolumeRatio",
    "VolumeTrend",
    "Volatility5D",
    "Volatility10D",
    "High5D",
    "Low5D",
    "PricePosition5D"
]


# ============================================================
# LOAD DATA
# ============================================================

print("\n" + "=" * 60)
print("LOADING DATA")
print("=" * 60)

df = pd.read_csv(FEATURE_FILE)

df["Date"] = pd.to_datetime(df["Date"])

latest_date = df["Date"].max()

latest_data = df[
    df["Date"] == latest_date
].copy()

print("Latest date:", latest_date.date())
print("Stocks available:", len(latest_data))


# ============================================================
# CHECK REQUIRED FEATURES
# ============================================================

missing_features = [
    column for column in FEATURES
    if column not in latest_data.columns
]

if missing_features:
    raise ValueError(
        f"Missing model features: {missing_features}"
    )

latest_data[FEATURES] = latest_data[FEATURES].replace(
    [float("inf"), float("-inf")],
    float("nan")
)

if latest_data[FEATURES].isna().any().any():
    raise ValueError(
        "Missing or infinite feature values found. "
        "Fix the latest feature data before prediction."
    )


# ============================================================
# LOAD MODEL
# ============================================================

print("\nLoading model...")

model = joblib.load(MODEL_FILE)

print("Model loaded successfully.")

if 1 not in model.classes_:
    raise ValueError(
        "Model does not contain class 1 (UP)."
    )

up_class_index = list(model.classes_).index(1)


# ============================================================
# GENERATE PREDICTIONS
# ============================================================

print("\nGenerating predictions...")

X = latest_data[FEATURES]

latest_data["Probability_UP"] = (
    model.predict_proba(X)[:, up_class_index]
)

latest_data["Predicted"] = (
    latest_data["Probability_UP"] >= 0.50
).astype(int)


# ============================================================
# SELECT HIGH-CONFIDENCE PREDICTIONS
# ============================================================

predictions = latest_data[
    latest_data["Probability_UP"] >= 0.60
].copy()

print(
    "Stocks with probability >= 60%:",
    len(predictions)
)


# ============================================================
# SORT BY PROBABILITY
# ============================================================

predictions = predictions.sort_values(
    "Probability_UP",
    ascending=False
)


# ============================================================
# SELECT TOP 10
# ============================================================

top10 = predictions.head(10).copy()

if top10.empty:
    raise ValueError(
        "No stocks met the 60% probability threshold. "
        "Previous prediction history has been preserved."
    )

top10["prediction_rank"] = range(
    1, len(top10) + 1
)


# ============================================================
# SELECT OUTPUT COLUMNS
# ============================================================

top10 = top10[
    [
        "Date",
        "Symbol",
        "Company",
        "Close",
        "Probability_UP",
        "Predicted",
        "prediction_rank"
    ]
]


# ============================================================
# PREPARE MYSQL DATA
# ============================================================

mysql_data = top10.rename(
    columns={
        "Date": "prediction_date",
        "Symbol": "symbol",
        "Company": "company",
        "Close": "close_price",
        "Probability_UP": "probability_up",
        "Predicted": "predicted"
    }
).copy()


# ============================================================
# SAVE DAILY PREDICTIONS TO MYSQL
# ============================================================

print("\nSaving predictions to MySQL...")

with engine.begin() as connection:

    # Delete only the date being regenerated.
    # Previous dates will remain untouched.

    if inspect(connection).has_table("todays_prediction"):
        connection.execute(
            text("""
                DELETE FROM todays_prediction
                WHERE DATE(prediction_date) = :prediction_date
            """),
            {
                "prediction_date": latest_date.date()
            }
        )

    # Insert the new predictions

    mysql_data.to_sql(
        "todays_prediction",
        con=connection,
        if_exists="append",
        index=False
    )

print("Daily predictions saved successfully.")


# ============================================================
# SAVE DAILY CSV FILE
# ============================================================

output_file = (
    PREDICTION_DIR
    / f"prediction_{latest_date.strftime('%Y-%m-%d')}.csv"
)

top10.to_csv(
    output_file,
    index=False
)

print("\nDaily prediction CSV saved.")


# ============================================================
# DISPLAY RESULTS
# ============================================================

print("\n" + "=" * 70)
print("TODAY'S TOP STOCK PREDICTIONS")
print("=" * 70)

print(
    top10.to_string(index=False)
)

print("\nPrediction date:", latest_date.date())

print("Total predictions:", len(top10))

print("\nPrediction file saved to:")
print(output_file)


# ============================================================
# VERIFY PREDICTION HISTORY
# ============================================================

with engine.connect() as connection:

    history = pd.read_sql(
        text("""
            SELECT
                DATE(prediction_date) AS prediction_date,
                COUNT(*) AS total_predictions
            FROM todays_prediction
            GROUP BY DATE(prediction_date)
            ORDER BY prediction_date DESC
        """),
        connection
    )

print("\n" + "=" * 70)
print("DAILY PREDICTION HISTORY")
print("=" * 70)

print(history.to_string(index=False))

print("\n" + "=" * 70)
print("PREDICTION COMPLETED SUCCESSFULLY")
print("=" * 70)

# ============================================================
# OPEN TKINTER DESKTOP WINDOW
# ============================================================

show_prediction_window(
    predictions_df=top10,
    history_df=history,
    prediction_date=latest_date.date(),
    csv_path=output_file,
    eligible_count=len(predictions)
)
