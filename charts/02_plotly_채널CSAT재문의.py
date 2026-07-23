import os

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")

satisfaction = pd.read_csv(os.path.join(DATA_DIR, "data_satisfaction.csv"), encoding="utf-8-sig")
consultations = pd.read_csv(os.path.join(DATA_DIR, "data_consultations.csv"), encoding="utf-8-sig")

merged = satisfaction.merge(consultations, on="consult_id", suffixes=("_sat", "_cons"))

summary = (
    merged.groupby("channel")
    .agg(
        csat_mean=("csat", "mean"),
        recontact_rate=("is_recontact", lambda s: (s == "Y").mean() * 100),
        건수=("consult_id", "count"),
    )
    .reset_index()
    .sort_values("csat_mean", ascending=True)
)

fig = make_subplots(specs=[[{"secondary_y": True}]])

fig.add_trace(
    go.Bar(
        x=summary["channel"],
        y=summary["csat_mean"],
        name="CSAT 평균",
        marker_color="#2a78d6",
        customdata=summary[["recontact_rate", "건수"]],
        hovertemplate=(
            "<b>%{x}</b><br>"
            "CSAT 평균: %{y:.2f}<br>"
            "재문의율: %{customdata[0]:.1f}%<br>"
            "상담 건수: %{customdata[1]}건<extra></extra>"
        ),
    ),
    secondary_y=False,
)

fig.add_trace(
    go.Scatter(
        x=summary["channel"],
        y=summary["recontact_rate"],
        name="재문의율",
        mode="lines+markers",
        line=dict(color="#d03b3b", width=2),
        marker=dict(size=8),
        customdata=summary[["csat_mean", "건수"]],
        hovertemplate=(
            "<b>%{x}</b><br>"
            "재문의율: %{y:.1f}%<br>"
            "CSAT 평균: %{customdata[0]:.2f}<br>"
            "상담 건수: %{customdata[1]}건<extra></extra>"
        ),
    ),
    secondary_y=True,
)

fig.update_layout(
    title="채널별 CSAT 평균 vs 재문의율 (CSAT 낮은 순)",
    xaxis_title="채널",
    hovermode="x unified",
)
fig.update_yaxes(title_text="CSAT 평균", secondary_y=False)
fig.update_yaxes(title_text="재문의율 (%)", secondary_y=True)

print(summary.to_string(index=False))

fig.show()
