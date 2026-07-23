import os

import pandas as pd
import plotly.express as px

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")

customers = pd.read_csv(os.path.join(DATA_DIR, "data_customers.csv"), encoding="utf-8-sig")
usage = pd.read_csv(os.path.join(DATA_DIR, "data_usage_history.csv"), encoding="utf-8-sig")

REF_DATE = pd.Timestamp("2024-12-31")
customers["join_date"] = pd.to_datetime(customers["join_date"])
customers["tenure_months"] = (
    (REF_DATE.year - customers["join_date"].dt.year) * 12
    + (REF_DATE.month - customers["join_date"].dt.month)
)

avg_usage = usage.groupby("customer_id")["data_gb"].mean().rename("avg_data_gb")

merged = customers.merge(avg_usage, on="customer_id", how="left")

fig = px.scatter(
    merged,
    x="tenure_months",
    y="avg_data_gb",
    color="churn_yn",
    color_discrete_map={"N": "#a8a7a1", "Y": "#d03b3b"},
    custom_data=["customer_id", "tenure_months", "avg_data_gb", "churn_yn"],
    title="가입기간 vs 평균 데이터 사용량 (이탈 여부별)",
)

fig.update_traces(
    hovertemplate=(
        "고객ID: %{customdata[0]}<br>"
        "가입기간: %{customdata[1]}개월<br>"
        "평균 데이터 사용량: %{customdata[2]:.2f}GB<br>"
        "이탈 여부: %{customdata[3]}<extra></extra>"
    )
)

fig.update_layout(
    xaxis_title="가입기간 (개월)",
    yaxis_title="평균 데이터 사용량 (GB)",
    legend_title_text="이탈 여부",
)

print(merged[["customer_id", "tenure_months", "avg_data_gb", "churn_yn"]].head())

fig.show()
