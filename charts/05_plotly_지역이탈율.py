import os

import pandas as pd
import plotly.express as px

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")

customers = pd.read_csv(os.path.join(DATA_DIR, "data_customers.csv"), encoding="utf-8-sig")

summary = (
    customers.groupby("region")
    .agg(고객수=("customer_id", "count"), 이탈고객수=("churn_yn", lambda s: (s == "Y").sum()))
    .reset_index()
)
summary["이탈율"] = summary["이탈고객수"] / summary["고객수"] * 100
summary = summary.sort_values("이탈율", ascending=False)

highlight_regions = {"부산", "대구"}
color_map = {r: ("#d03b3b" if r in highlight_regions else "#a8a7a1") for r in summary["region"]}

fig = px.bar(
    summary,
    x="region",
    y="이탈율",
    color="region",
    color_discrete_map=color_map,
    custom_data=["고객수", "이탈고객수"],
    title="지역별 이탈율",
)

fig.update_traces(
    hovertemplate=(
        "<b>%{x}</b><br>"
        "고객 수: %{customdata[0]}명<br>"
        "이탈 고객 수: %{customdata[1]}명<br>"
        "이탈율: %{y:.1f}%<extra></extra>"
    )
)

incheon = summary.loc[summary["region"] == "인천"].iloc[0]
caption = (
    f"* 인천은 표본이 {int(incheon['고객수'])}건이지만 이탈은 {int(incheon['이탈고객수'])}건뿐입니다 "
    "(표본이 적어 해석에 주의 필요)."
)

fig.update_layout(
    yaxis_title="이탈율 (%)",
    xaxis_title="지역",
    showlegend=False,
    margin=dict(b=100),
)
fig.add_annotation(
    text=caption,
    xref="paper",
    yref="paper",
    x=0,
    y=-0.25,
    showarrow=False,
    font=dict(size=12, color="#52514e"),
    align="left",
)

print(summary.to_string(index=False))

fig.show()
