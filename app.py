import os

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

GRAY = "#a8a7a1"
RED = "#d03b3b"


@st.cache_data
def load_data():
    return {
        "customers": pd.read_csv(os.path.join(DATA_DIR, "data_customers.csv"), encoding="utf-8-sig"),
        "voc": pd.read_csv(os.path.join(DATA_DIR, "data_voc.csv"), encoding="utf-8-sig"),
        "satisfaction": pd.read_csv(os.path.join(DATA_DIR, "data_satisfaction.csv"), encoding="utf-8-sig"),
        "consultations": pd.read_csv(os.path.join(DATA_DIR, "data_consultations.csv"), encoding="utf-8-sig"),
        "usage": pd.read_csv(os.path.join(DATA_DIR, "data_usage_history.csv"), encoding="utf-8-sig"),
    }


def chart_voc(customers, voc):
    target_ids = voc.loc[
        (voc["category"] == "해지관련") & (voc["sentiment"] == "부정"), "customer_id"
    ].unique()
    target_customers = customers[customers["customer_id"].isin(target_ids)]

    total_count = len(customers)
    total_rate = (customers["churn_yn"] == "Y").sum() / total_count * 100
    target_count = len(target_customers)
    target_rate = (target_customers["churn_yn"] == "Y").sum() / target_count * 100

    summary = pd.DataFrame(
        {
            "구분": ["전체 고객", "해지관련 부정 VOC 이력 있음"],
            "이탈율": [total_rate, target_rate],
            "고객수": [total_count, target_count],
        }
    )

    fig = px.bar(
        summary,
        x="구분",
        y="이탈율",
        color="구분",
        color_discrete_map={"전체 고객": GRAY, "해지관련 부정 VOC 이력 있음": RED},
        custom_data=["고객수"],
        title="전체 고객 vs 해지관련 부정 VOC 이력 고객의 이탈율 비교",
    )
    fig.update_traces(
        hovertemplate="<b>%{x}</b><br>고객 수: %{customdata[0]}명<br>이탈율: %{y:.1f}%<extra></extra>"
    )
    fig.update_layout(yaxis_title="이탈율 (%)", xaxis_title=None, showlegend=False)
    return fig


def chart_channel_csat(satisfaction, consultations):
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
                "<b>%{x}</b><br>CSAT 평균: %{y:.2f}<br>재문의율: %{customdata[0]:.1f}%<br>"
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
            line=dict(color=RED, width=2),
            marker=dict(size=8),
            customdata=summary[["csat_mean", "건수"]],
            hovertemplate=(
                "<b>%{x}</b><br>재문의율: %{y:.1f}%<br>CSAT 평균: %{customdata[0]:.2f}<br>"
                "상담 건수: %{customdata[1]}건<extra></extra>"
            ),
        ),
        secondary_y=True,
    )
    fig.update_layout(title="채널별 CSAT 평균 vs 재문의율 (CSAT 낮은 순)", xaxis_title="채널", hovermode="x unified")
    fig.update_yaxes(title_text="CSAT 평균", secondary_y=False)
    fig.update_yaxes(title_text="재문의율 (%)", secondary_y=True)
    return fig


def chart_recontact_bucket(customers, consultations):
    recontact_count = (
        consultations[consultations["is_recontact"] == "Y"]
        .groupby("customer_id")
        .size()
        .rename("recontact_count")
    )
    df = customers.merge(recontact_count, on="customer_id", how="left")
    df["recontact_count"] = df["recontact_count"].fillna(0).astype(int)

    def bucket(count):
        if count == 0:
            return "0회"
        if count == 1:
            return "1회"
        return "2회 이상"

    df["재문의구간"] = df["recontact_count"].apply(bucket)
    order = ["0회", "1회", "2회 이상"]
    summary = (
        df.groupby("재문의구간")
        .agg(고객수=("customer_id", "count"), 이탈고객수=("churn_yn", lambda s: (s == "Y").sum()))
        .reindex(order)
        .reset_index()
    )
    summary["이탈율"] = summary["이탈고객수"] / summary["고객수"] * 100
    total_rate = (df["churn_yn"] == "Y").sum() / len(df) * 100

    fig = px.bar(
        summary,
        x="재문의구간",
        y="이탈율",
        color="재문의구간",
        color_discrete_map={"0회": GRAY, "1회": GRAY, "2회 이상": RED},
        custom_data=["고객수", "이탈고객수"],
        title="재문의 횟수 구간별 이탈율",
    )
    fig.update_traces(
        hovertemplate=(
            "<b>%{x}</b><br>고객 수: %{customdata[0]}명<br>이탈 고객 수: %{customdata[1]}명<br>"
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
    fig.update_layout(yaxis_title="이탈율 (%)", xaxis_title="재문의 횟수 구간", showlegend=False)
    return fig


def chart_plan(customers):
    summary = (
        customers.groupby("plan")
        .agg(고객수=("customer_id", "count"), 이탈고객수=("churn_yn", lambda s: (s == "Y").sum()))
        .reset_index()
    )
    summary["이탈율"] = summary["이탈고객수"] / summary["고객수"] * 100
    summary = summary.sort_values("이탈율", ascending=False)

    fig = px.bar(
        summary,
        x="plan",
        y="이탈율",
        color="plan",
        color_discrete_map={"베이직": RED, "스탠다드": GRAY, "프리미엄": GRAY},
        custom_data=["고객수", "이탈고객수"],
        title="요금제별 이탈율",
    )
    fig.update_traces(
        hovertemplate=(
            "<b>%{x}</b><br>고객 수: %{customdata[0]}명<br>이탈 고객 수: %{customdata[1]}명<br>"
            "이탈율: %{y:.1f}%<extra></extra>"
        )
    )
    fig.update_layout(yaxis_title="이탈율 (%)", xaxis_title="요금제", showlegend=False)
    return fig


def chart_region(customers):
    summary = (
        customers.groupby("region")
        .agg(고객수=("customer_id", "count"), 이탈고객수=("churn_yn", lambda s: (s == "Y").sum()))
        .reset_index()
    )
    summary["이탈율"] = summary["이탈고객수"] / summary["고객수"] * 100
    summary = summary.sort_values("이탈율", ascending=False)

    highlight_regions = {"부산", "대구"}
    color_map = {r: (RED if r in highlight_regions else GRAY) for r in summary["region"]}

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
            "<b>%{x}</b><br>고객 수: %{customdata[0]}명<br>이탈 고객 수: %{customdata[1]}명<br>"
            "이탈율: %{y:.1f}%<extra></extra>"
        )
    )

    incheon = summary.loc[summary["region"] == "인천"].iloc[0]
    caption = (
        f"* 인천은 표본이 {int(incheon['고객수'])}건이지만 이탈은 {int(incheon['이탈고객수'])}건뿐입니다 "
        "(표본이 적어 해석에 주의 필요)."
    )
    fig.update_layout(yaxis_title="이탈율 (%)", xaxis_title="지역", showlegend=False, margin=dict(b=100))
    fig.add_annotation(
        text=caption, xref="paper", yref="paper", x=0, y=-0.25, showarrow=False,
        font=dict(size=12, color="#52514e"), align="left",
    )
    return fig


def chart_tenure_usage(customers, usage):
    ref_date = pd.Timestamp("2024-12-31")
    df = customers.copy()
    df["join_date"] = pd.to_datetime(df["join_date"])
    df["tenure_months"] = (
        (ref_date.year - df["join_date"].dt.year) * 12 + (ref_date.month - df["join_date"].dt.month)
    )
    avg_usage = usage.groupby("customer_id")["data_gb"].mean().rename("avg_data_gb")
    merged = df.merge(avg_usage, on="customer_id", how="left")

    fig = px.scatter(
        merged,
        x="tenure_months",
        y="avg_data_gb",
        color="churn_yn",
        color_discrete_map={"N": GRAY, "Y": RED},
        custom_data=["customer_id", "tenure_months", "avg_data_gb", "churn_yn"],
        title="가입기간 vs 평균 데이터 사용량 (이탈 여부별)",
    )
    fig.update_traces(
        hovertemplate=(
            "고객ID: %{customdata[0]}<br>가입기간: %{customdata[1]}개월<br>"
            "평균 데이터 사용량: %{customdata[2]:.2f}GB<br>이탈 여부: %{customdata[3]}<extra></extra>"
        )
    )
    fig.update_layout(xaxis_title="가입기간 (개월)", yaxis_title="평균 데이터 사용량 (GB)", legend_title_text="이탈 여부")
    return fig


st.set_page_config(page_title="고객은 왜 이탈하는가", layout="wide")

data = load_data()
customers = data["customers"]

st.title("고객은 왜 이탈하는가 — 이탈 원인 진단 대시보드")

total_count = len(customers)
total_churned = (customers["churn_yn"] == "Y").sum()
total_rate = total_churned / total_count * 100

col1, col2, col3 = st.columns(3)
col1.metric("전체 고객 수", f"{total_count}명")
col2.metric("이탈 고객 수", f"{total_churned}명")
col3.metric("전체 이탈율", f"{total_rate:.1f}%")

st.subheader("① VOC로 본 이탈")
st.plotly_chart(chart_voc(customers, data["voc"]), use_container_width=True)

st.subheader("② 채널·만족도로 본 이탈")
st.plotly_chart(chart_channel_csat(data["satisfaction"], data["consultations"]), use_container_width=True)

st.subheader("③ 재문의 반복으로 본 이탈")
st.plotly_chart(chart_recontact_bucket(customers, data["consultations"]), use_container_width=True)

st.subheader("④ 요금제로 본 이탈")
st.plotly_chart(chart_plan(customers), use_container_width=True)

st.subheader("⑤ 지역으로 본 이탈")
st.plotly_chart(chart_region(customers), use_container_width=True)

st.subheader("⑥ 가입기간·이용량으로 본 이탈")
st.plotly_chart(chart_tenure_usage(customers, data["usage"]), use_container_width=True)
