import os

import pandas as pd
import plotly.express as px

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")

customers = pd.read_csv(os.path.join(DATA_DIR, "data_customers.csv"), encoding="utf-8-sig")
voc = pd.read_csv(os.path.join(DATA_DIR, "data_voc.csv"), encoding="utf-8-sig")

# 전체 고객 이탈율
total_count = len(customers)
total_churned = (customers["churn_yn"] == "Y").sum()
total_rate = total_churned / total_count * 100

# 해지관련 + 부정 VOC를 남긴 고객의 이탈율
target_ids = voc.loc[
    (voc["category"] == "해지관련") & (voc["sentiment"] == "부정"), "customer_id"
].unique()
target_customers = customers[customers["customer_id"].isin(target_ids)]
target_count = len(target_customers)
target_churned = (target_customers["churn_yn"] == "Y").sum()
target_rate = target_churned / target_count * 100

summary = pd.DataFrame(
    {
        "구분": ["전체 고객", "해지관련 부정 VOC 이력 있음"],
        "이탈율": [total_rate, target_rate],
        "고객수": [total_count, target_count],
        "이탈고객수": [total_churned, target_churned],
    }
)

fig = px.bar(
    summary,
    x="구분",
    y="이탈율",
    color="구분",
    color_discrete_map={
        "전체 고객": "#a8a7a1",
        "해지관련 부정 VOC 이력 있음": "#d03b3b",
    },
    custom_data=["고객수", "이탈고객수"],
    title="전체 고객 vs 해지관련 부정 VOC 이력 고객의 이탈율 비교",
)

fig.update_traces(
    hovertemplate=(
        "<b>%{x}</b><br>"
        "고객 수: %{customdata[0]}명<br>"
        "이탈 고객 수: %{customdata[1]}명<br>"
        "이탈율: %{y:.1f}%<extra></extra>"
    )
)

fig.update_layout(
    yaxis_title="이탈율 (%)",
    xaxis_title=None,
    showlegend=False,
)

print(f"전체 고객: {total_count}명, 이탈: {total_churned}명, 이탈율: {total_rate:.2f}%")
print(f"해지관련 부정 VOC 고객: {target_count}명, 이탈: {target_churned}명, 이탈율: {target_rate:.2f}%")

fig.show()
