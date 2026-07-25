import pandas as pd
import plotly.express as px
from google.cloud import bigquery
from plotly.subplots import make_subplots
from scipy.stats import linregress

PROJECT_ID = "project-4fdda586-c9f3-4e69-abc"
OUTLIER_THRESHOLD = 25  # 초과근무 25시간 이상을 이상치로 간주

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

df_full = client.query(query).to_dataframe()
outliers = df_full.loc[df_full["overtime_hours_avg"] >= OUTLIER_THRESHOLD, "agent_id"].tolist()
df_excl = df_full[df_full["overtime_hours_avg"] < OUTLIER_THRESHOLD]


def stats(df):
    result = linregress(df["overtime_hours_avg"], df["avg_csat"])
    return result.rvalue, result.slope


r_full, slope_full = stats(df_full)
r_excl, slope_excl = stats(df_excl)

panels = [
    ("포함 (전체 20명)", df_full, r_full, slope_full),
    (f"제외 ({'·'.join(outliers)} 제외, {len(df_excl)}명)", df_excl, r_excl, slope_excl),
]

fig = make_subplots(
    rows=1,
    cols=2,
    subplot_titles=[p[0] for p in panels],
)

for col, (label, df, r, slope) in enumerate(panels, start=1):
    sub_fig = px.scatter(df, x="overtime_hours_avg", y="avg_csat", trendline="ols")
    for trace in sub_fig.data:
        fig.add_trace(trace, row=1, col=col)
    fig.add_annotation(
        text=f"r = {r:.3f}<br>기울기 = {slope:.3f}",
        xref=f"x{'' if col == 1 else col} domain",
        yref=f"y{'' if col == 1 else col} domain",
        x=0.98,
        y=0.98,
        showarrow=False,
        align="right",
        font=dict(size=14, color="#0b0b0b"),
        row=1,
        col=col,
    )
    fig.update_xaxes(title_text="초과근무 시간(월평균, 시간)", row=1, col=col)
    fig.update_yaxes(title_text="CSAT 평균", row=1, col=col)

fig.update_layout(
    title="초과근무 이상치(25시간 이상) 포함 vs 제외 비교",
    showlegend=False,
)

print(f"제외된 상담원: {outliers}")
print(f"포함 (n={len(df_full)}): r={r_full:.3f}, 기울기={slope_full:.3f}")
print(f"제외 (n={len(df_excl)}): r={r_excl:.3f}, 기울기={slope_excl:.3f}")

fig.show()
