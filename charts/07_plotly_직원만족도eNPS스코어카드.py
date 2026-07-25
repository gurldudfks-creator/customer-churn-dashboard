import pandas as pd
import plotly.graph_objects as go
from google.cloud import bigquery
from plotly.subplots import make_subplots

PROJECT_ID = "project-4fdda586-c9f3-4e69-abc"

client = bigquery.Client(project=PROJECT_ID)
agents = client.query(
    f"SELECT team, agent_satisfaction FROM `{PROJECT_ID}.cs_data.agents`"
).to_dataframe()


def calc_enps(scores):
    total = len(scores)
    promoters = (scores >= 9).sum()
    detractors = (scores <= 6).sum()
    return (promoters - detractors) / total * 100


overall_enps = calc_enps(agents["agent_satisfaction"])

team_enps = (
    agents.groupby("team")["agent_satisfaction"]
    .apply(calc_enps)
    .reindex(["1팀", "2팀", "3팀"])
)

RED = "#d03b3b"
GRAY = "#52514e"
NEG_BG = "#f7dcdb"
POS_BG = "#e4e4e0"

fig = make_subplots(
    rows=1,
    cols=4,
    column_widths=[0.4, 0.2, 0.2, 0.2],
    specs=[[{"type": "indicator"}] * 4],
)

fig.add_trace(
    go.Indicator(
        mode="gauge+number",
        value=overall_enps,
        title={"text": "전체 eNPS"},
        number={"suffix": "", "font": {"size": 40}},
        gauge={
            "axis": {"range": [-100, 100]},
            "bar": {"color": "#0b0b0b", "thickness": 0.3},
            "steps": [
                {"range": [-100, 0], "color": NEG_BG},
                {"range": [0, 100], "color": POS_BG},
            ],
        },
    ),
    row=1,
    col=1,
)

for i, team in enumerate(["1팀", "2팀", "3팀"], start=2):
    value = team_enps[team]
    fig.add_trace(
        go.Indicator(
            mode="number",
            value=value,
            title={"text": f"{team} eNPS"},
            number={"font": {"size": 34, "color": RED if value < 0 else GRAY}},
        ),
        row=1,
        col=i,
    )

fig.update_layout(title="직원 만족도 eNPS 스코어카드", height=400)

print(f"전체 eNPS: {overall_enps:.1f}")
print(team_enps.round(1))

fig.show()
