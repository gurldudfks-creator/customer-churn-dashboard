import pandas as pd
import plotly.graph_objects as go
from google.cloud import bigquery
from plotly.subplots import make_subplots

PROJECT_ID = "project-4fdda586-c9f3-4e69-abc"

client = bigquery.Client(project=PROJECT_ID)

csat_df = client.query(f"""
    SELECT a.training_completed_yn, AVG(s.csat) AS avg_csat
    FROM `{PROJECT_ID}.cs_data.agents` AS a
    JOIN `{PROJECT_ID}.cs_data.consultations` AS c ON a.agent_id = c.agent_id
    JOIN `{PROJECT_ID}.cs_data.satisfaction` AS s ON c.consult_id = s.consult_id
    GROUP BY a.training_completed_yn
""").to_dataframe()

recontact_df = client.query(f"""
    SELECT a.training_completed_yn, AVG(CAST(c.is_recontact AS INT64)) * 100 AS recontact_rate
    FROM `{PROJECT_ID}.cs_data.agents` AS a
    JOIN `{PROJECT_ID}.cs_data.consultations` AS c ON a.agent_id = c.agent_id
    GROUP BY a.training_completed_yn
""").to_dataframe()


def label(v):
    return "Y" if v else "N"


csat_df["group"] = csat_df["training_completed_yn"].apply(label)
recontact_df["group"] = recontact_df["training_completed_yn"].apply(label)
csat_df = csat_df.set_index("group").reindex(["Y", "N"])
recontact_df = recontact_df.set_index("group").reindex(["Y", "N"])

BLUE = "#2a78d6"
GRAY = "#a8a7a1"
colors = [BLUE, GRAY]

fig = make_subplots(rows=1, cols=2, subplot_titles=["CSAT 평균", "재문의율 평균"])

fig.add_trace(
    go.Bar(
        x=csat_df.index,
        y=csat_df["avg_csat"],
        marker_color=colors,
        text=csat_df["avg_csat"].round(2),
        texttemplate="%{text:.2f}",
        textposition="outside",
        showlegend=False,
    ),
    row=1,
    col=1,
)

fig.add_trace(
    go.Bar(
        x=recontact_df.index,
        y=recontact_df["recontact_rate"],
        marker_color=colors,
        text=recontact_df["recontact_rate"].round(1),
        texttemplate="%{text:.1f}%",
        textposition="outside",
        showlegend=False,
    ),
    row=1,
    col=2,
)

fig.update_yaxes(title_text="CSAT 평균", row=1, col=1)
fig.update_yaxes(title_text="재문의율 (%)", row=1, col=2)
fig.update_xaxes(title_text="교육 이수 여부", row=1, col=1)
fig.update_xaxes(title_text="교육 이수 여부", row=1, col=2)

fig.update_layout(title="교육 이수 여부(Y/N)에 따른 CSAT 평균 vs 재문의율 평균")

print(csat_df)
print(recontact_df)

fig.show()
