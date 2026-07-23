import os

import pandas as pd
import plotly.express as px

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")

customers = pd.read_csv(os.path.join(DATA_DIR, "data_customers.csv"), encoding="utf-8-sig")
consultations = pd.read_csv(os.path.join(DATA_DIR, "data_consultations.csv"), encoding="utf-8-sig")

recontact_count = (
    consultations[consultations["is_recontact"] == "Y"]
    .groupby("customer_id")
    .size()
    .rename("recontact_count")
)

customers = customers.merge(recontact_count, on="customer_id", how="left")
customers["recontact_count"] = customers["recontact_count"].fillna(0).astype(int)


def bucket(count):
    if count == 0:
        return "0회"
    if count == 1:
        return "1회"
    return "2회 이상"


customers["재문의구간"] = customers["recontact_count"].apply(bucket)

order = ["0회", "1회", "2회 이상"]
summary = (
    customers.groupby("재문의구간")
    .agg(고객수=("customer_id", "count"), 이탈고객수=("churn_yn", lambda s: (s == "Y").sum()))
    .reindex(order)
    .reset_index()
)
summary["이탈율"] = summary["이탈고객수"] / summary["고객수"] * 100

total_count = len(customers)
total_churned = (customers["churn_yn"] == "Y").sum()
total_rate = total_churned / total_count * 100

fig = px.bar(
    summary,
    x="재문의구간",
    y="이탈율",
    color="재문의구간",
    color_discrete_map={"0회": "#a8a7a1", "1회": "#a8a7a1", "2회 이상": "#d03b3b"},
    custom_data=["고객수", "이탈고객수"],
    title="재문의 횟수 구간별 이탈율",
)

fig.update_traces(
    hovertemplate=(
        "<b>%{x}</b><br>"
        "고객 수: %{customdata[0]}명<br>"
        "이탈 고객 수: %{customdata[1]}명<br>"
        "이탈율: %{y:.1f}%<extra></extra>"
    )
)

fig.add_hline(
    y=total_rate,
    line_dash="dash",
    line_color="#52514e",
    annotation_text=f"전체 평균 이탈율 {total_rate:.1f}%",
    annotation_position="top left",
)

fig.update_layout(
    yaxis_title="이탈율 (%)",
    xaxis_title="재문의 횟수 구간",
    showlegend=False,
)

print(summary.to_string(index=False))
print(f"전체 평균 이탈율: {total_rate:.2f}%")

fig.show()
