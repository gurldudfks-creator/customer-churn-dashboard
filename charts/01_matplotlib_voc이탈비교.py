import os

import matplotlib.pyplot as plt
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
OUTPUT_PATH = os.path.join(OUTPUT_DIR, "01_matplotlib_voc이탈비교.png")

plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False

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

labels = ["전체 고객", "해지관련 부정 VOC 이력 있음"]
rates = [total_rate, target_rate]
colors = ["#a8a7a1", "#d03b3b"]

fig, ax = plt.subplots(figsize=(6, 5))
bars = ax.bar(labels, rates, color=colors, width=0.5)

for bar, rate in zip(bars, rates):
    ax.text(
        bar.get_x() + bar.get_width() / 2,
        bar.get_height() + 0.8,
        f"{rate:.1f}%",
        ha="center",
        va="bottom",
        fontsize=13,
        fontweight="bold",
        color="#0b0b0b",
    )

ax.set_ylabel("이탈율 (%)")
ax.set_title("전체 고객 vs 해지관련 부정 VOC 이력 고객의 이탈율 비교")
ax.set_ylim(0, max(rates) * 1.25)
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)

os.makedirs(OUTPUT_DIR, exist_ok=True)
fig.tight_layout()
fig.savefig(OUTPUT_PATH, dpi=150)

print(f"전체 고객: {total_count}명, 이탈: {total_churned}명, 이탈율: {total_rate:.2f}%")
print(f"해지관련 부정 VOC 고객: {target_count}명, 이탈: {target_churned}명, 이탈율: {target_rate:.2f}%")
print(f"저장 완료: {OUTPUT_PATH}")
