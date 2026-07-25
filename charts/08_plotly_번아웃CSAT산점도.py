import pandas as pd
import plotly.express as px
from google.cloud import bigquery

PROJECT_ID = "project-4fdda586-c9f3-4e69-abc"

client = bigquery.Client(project=PROJECT_ID)

query = f"""
SELECT
    a.agent_id,
    a.overtime_hours_avg,
    AVG(s.csat) AS avg_csat
FROM `{PROJECT_ID}.cs_data.agents` AS a
JOIN `{PROJECT_ID}.cs_data.consultations` AS c ON a.agent_id = c.agent_id
JOIN `{PROJECT_ID}.cs_data.satisfaction` AS s ON c.consult_id = s.consult_id
GROUP BY a.agent_id, a.overtime_hours_avg
"""

df = client.query(query).to_dataframe()

corr = df["overtime_hours_avg"].corr(df["avg_csat"])

fig = px.scatter(
    df,
    x="overtime_hours_avg",
    y="avg_csat",
    trendline="ols",
    custom_data=["agent_id", "overtime_hours_avg", "avg_csat"],
    title="초과근무 시간(번아웃) vs 상담원별 CSAT 평균",
)

fig.update_traces(
    hovertemplate=(
        "상담원ID: %{customdata[0]}<br>"
        "초과근무 시간: %{customdata[1]}시간<br>"
        "CSAT 평균: %{customdata[2]:.2f}<extra></extra>"
    ),
    selector=dict(mode="markers"),
)

fig.add_annotation(
    text=f"r = {corr:.2f}",
    xref="paper",
    yref="paper",
    x=0.98,
    y=0.98,
    showarrow=False,
    font=dict(size=16, color="#0b0b0b"),
    align="right",
)

fig.update_layout(
    xaxis_title="초과근무 시간(월평균, 시간)",
    yaxis_title="CSAT 평균",
)

print(df.sort_values("overtime_hours_avg"))
print(f"상관계수 r = {corr:.2f}")

fig.show()
