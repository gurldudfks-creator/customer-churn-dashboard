import os

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from google.cloud import bigquery
from google.oauth2 import service_account
from plotly.subplots import make_subplots

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
PROJECT_ID = "project-4fdda586-c9f3-4e69-abc"
SNAPSHOT_DATE = "2026-07-25"
# BigQuery 라이브 조회 계획이 없을 때 True로 두면 스냅샷을 1순위로 시도한다.
# (라이브 인증 시도가 느리게 실패하는 경우, 매번 그 지연을 기다리지 않도록)
PREFER_SNAPSHOT = True

GRAY = "#a8a7a1"
RED = "#d03b3b"
BLUE = "#2a78d6"


def get_bigquery_client():
    try:
        service_account_info = st.secrets["gcp_service_account"]
    except Exception:
        service_account_info = None

    if service_account_info is not None:
        credentials = service_account.Credentials.from_service_account_info(service_account_info)
        return bigquery.Client(project=PROJECT_ID, credentials=credentials)
    return bigquery.Client(project=PROJECT_ID)


@st.cache_data
def load_data():
    return {
        "customers": pd.read_csv(os.path.join(DATA_DIR, "data_customers.csv"), encoding="utf-8-sig"),
        "voc": pd.read_csv(os.path.join(DATA_DIR, "data_voc.csv"), encoding="utf-8-sig"),
        "satisfaction": pd.read_csv(os.path.join(DATA_DIR, "data_satisfaction.csv"), encoding="utf-8-sig"),
        "consultations": pd.read_csv(os.path.join(DATA_DIR, "data_consultations.csv"), encoding="utf-8-sig"),
        "usage": pd.read_csv(os.path.join(DATA_DIR, "data_usage_history.csv"), encoding="utf-8-sig"),
    }


@st.cache_data
def load_agents():
    client = get_bigquery_client()
    return client.query(
        f"""
        SELECT agent_id, team, agent_satisfaction, overtime_hours_avg, training_completed_yn
        FROM `{PROJECT_ID}.cs_data.agents`
        """
    ).to_dataframe()


@st.cache_data
def load_agent_csat():
    client = get_bigquery_client()
    return client.query(
        f"""
        SELECT a.agent_id, a.team, s.csat
        FROM `{PROJECT_ID}.cs_data.agents` AS a
        JOIN `{PROJECT_ID}.cs_data.consultations` AS c ON a.agent_id = c.agent_id
        JOIN `{PROJECT_ID}.cs_data.satisfaction` AS s ON c.consult_id = s.consult_id
        """
    ).to_dataframe()


@st.cache_data
def load_agent_recontact():
    client = get_bigquery_client()
    return client.query(
        f"""
        SELECT a.agent_id, a.team, c.is_recontact
        FROM `{PROJECT_ID}.cs_data.agents` AS a
        JOIN `{PROJECT_ID}.cs_data.consultations` AS c ON a.agent_id = c.agent_id
        """
    ).to_dataframe()


@st.cache_data
def load_agent_data_live():
    return {
        "agents": load_agents(),
        "csat": load_agent_csat(),
        "recontact": load_agent_recontact(),
    }


@st.cache_data
def load_agent_data_snapshot():
    agents_snapshot = pd.read_csv(
        os.path.join(DATA_DIR, "agents_snapshot.csv"), encoding="utf-8-sig"
    )
    consult_snapshot = pd.read_csv(
        os.path.join(DATA_DIR, "agent_consultations_snapshot.csv"), encoding="utf-8-sig"
    )

    training_map = consult_snapshot.groupby("agent_id")["training_completed_yn"].first()
    agents = agents_snapshot[["agent_id", "team", "overtime_hours_avg", "agent_satisfaction"]].copy()
    agents["training_completed_yn"] = agents["agent_id"].map(training_map)

    return {
        "agents": agents,
        "csat": consult_snapshot[["agent_id", "team", "csat"]],
        "recontact": consult_snapshot[["agent_id", "team", "is_recontact"]],
    }


def load_agent_data():
    """PREFER_SNAPSHOT 설정에 따라 우선순위대로 시도하고, 실패하면 다른 쪽으로 대체한다.

    Returns:
        (data, mode) 튜플. data는 {"agents", "csat", "recontact"} 딕셔너리(둘 다 실패하면 None),
        mode는 "live" / "snapshot" / "unavailable" 중 하나.
    """
    if PREFER_SNAPSHOT:
        attempts = [(load_agent_data_snapshot, "snapshot"), (load_agent_data_live, "live")]
    else:
        attempts = [(load_agent_data_live, "live"), (load_agent_data_snapshot, "snapshot")]

    for loader, mode in attempts:
        try:
            return loader(), mode
        except Exception:
            continue

    return None, "unavailable"


def calc_enps(scores):
    total = len(scores)
    promoters = (scores >= 9).sum()
    detractors = (scores <= 6).sum()
    return (promoters - detractors) / total * 100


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


def calc_team_enps(agents_df):
    return (
        agents_df.groupby("team")["agent_satisfaction"]
        .apply(calc_enps)
        .reindex(["1팀", "2팀", "3팀"])
    )


def chart_enps_gauge(value, title):
    NEG_BG = "#f7dcdb"
    POS_BG = "#e4e4e0"

    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=value,
            title={"text": title},
            number={"font": {"size": 40}},
            gauge={
                "axis": {"range": [-100, 100]},
                "bar": {"color": "#0b0b0b", "thickness": 0.3},
                "steps": [
                    {"range": [-100, 0], "color": NEG_BG},
                    {"range": [0, 100], "color": POS_BG},
                ],
            },
        )
    )
    fig.update_layout(height=280, margin=dict(t=60, b=20, l=30, r=30))
    return fig


def chart_enps_team_card(team, value, is_selected):
    title_text = f"▶ {team} eNPS" if is_selected else f"{team} eNPS"
    fig = go.Figure(
        go.Indicator(
            mode="number",
            value=value,
            title={"text": title_text},
            number={"font": {"size": 34, "color": RED if value < 0 else GRAY}},
        )
    )
    fig.update_layout(height=280, margin=dict(t=60, b=20, l=10, r=10))
    return fig


def chart_burnout_csat(agents_df, agent_csat_df, selected_team):
    csat_avg = agent_csat_df.groupby("agent_id")["csat"].mean().rename("avg_csat")
    merged = agents_df[["agent_id", "overtime_hours_avg"]].merge(csat_avg, on="agent_id", how="inner")

    label = "전체" if selected_team == "전체" else selected_team
    title = f"초과근무 시간(번아웃) vs 상담원별 CSAT 평균 ({label})"

    if len(merged) < 2:
        fig = px.scatter(merged, x="overtime_hours_avg", y="avg_csat", title=title)
        fig.add_annotation(
            text="표본이 부족해 상관계수를 계산할 수 없습니다",
            xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False,
        )
        return fig

    corr = merged["overtime_hours_avg"].corr(merged["avg_csat"])

    fig = px.scatter(
        merged,
        x="overtime_hours_avg",
        y="avg_csat",
        trendline="ols",
        custom_data=["agent_id", "overtime_hours_avg", "avg_csat"],
        title=title,
    )
    fig.update_traces(
        hovertemplate=(
            "상담원ID: %{customdata[0]}<br>초과근무 시간: %{customdata[1]}시간<br>"
            "CSAT 평균: %{customdata[2]:.2f}<extra></extra>"
        ),
        selector=dict(mode="markers"),
    )
    fig.add_annotation(
        text=f"r = {corr:.2f}",
        xref="paper", yref="paper", x=0.98, y=0.98, showarrow=False,
        font=dict(size=16, color="#0b0b0b"), align="right",
    )
    fig.update_layout(xaxis_title="초과근무 시간(월평균, 시간)", yaxis_title="CSAT 평균")
    return fig


def chart_training_comparison(agents_df, agent_csat_df, agent_recontact_df, selected_team):
    training_map = agents_df.set_index("agent_id")["training_completed_yn"]

    csat_by_training = (
        agent_csat_df.assign(training=agent_csat_df["agent_id"].map(training_map))
        .groupby("training")["csat"]
        .mean()
    )
    recontact_by_training = (
        agent_recontact_df.assign(training=agent_recontact_df["agent_id"].map(training_map))
        .groupby("training")["is_recontact"]
        .apply(lambda s: s.mean() * 100)
    )

    def label(v):
        return "Y" if v else "N"

    csat_by_training.index = csat_by_training.index.map(label)
    recontact_by_training.index = recontact_by_training.index.map(label)
    csat_by_training = csat_by_training.reindex(["Y", "N"])
    recontact_by_training = recontact_by_training.reindex(["Y", "N"])

    colors = [BLUE, GRAY]
    label_text = "전체" if selected_team == "전체" else selected_team

    fig = make_subplots(rows=1, cols=2, subplot_titles=["CSAT 평균", "재문의율 평균"])

    fig.add_trace(
        go.Bar(
            x=csat_by_training.index,
            y=csat_by_training.values,
            marker_color=colors,
            text=csat_by_training.round(2),
            texttemplate="%{text:.2f}",
            textposition="outside",
            showlegend=False,
        ),
        row=1, col=1,
    )
    fig.add_trace(
        go.Bar(
            x=recontact_by_training.index,
            y=recontact_by_training.values,
            marker_color=colors,
            text=recontact_by_training.round(1),
            texttemplate="%{text:.1f}%",
            textposition="outside",
            showlegend=False,
        ),
        row=1, col=2,
    )

    fig.update_yaxes(title_text="CSAT 평균", row=1, col=1)
    fig.update_yaxes(title_text="재문의율 (%)", row=1, col=2)
    fig.update_xaxes(title_text="교육 이수 여부", row=1, col=1)
    fig.update_xaxes(title_text="교육 이수 여부", row=1, col=2)
    fig.update_layout(title=f"교육 이수 여부(Y/N)에 따른 CSAT 평균 vs 재문의율 평균 ({label_text})")
    return fig


def load_report_markdown():
    report_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "Report", "고객서비스_만족도개선_리포트.md"
    )
    with open(report_path, encoding="utf-8") as f:
        text = f.read()
    if text.startswith("---"):
        end = text.find("---", 3)
        if end != -1:
            text = text[end + 3:].lstrip()
    return text


st.set_page_config(page_title="고객은 왜 이탈하는가", layout="wide")

st.title("고객은 왜 이탈하는가 — 이탈 원인 진단 대시보드")

tab_dashboard, tab_report = st.tabs(["대시보드", "개선 제안 리포트"])

with tab_dashboard:
    data = load_data()
    customers = data["customers"]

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

    st.subheader("상담원 관점: 직원만족도와 고객 경험")

    agent_data, data_mode = load_agent_data()

    if agent_data is None:
        st.error(
            "BigQuery 라이브 연결과 로컬 스냅샷 모두 사용할 수 없어 이 섹션을 표시할 수 없습니다. "
            "`data/agents_snapshot.csv`, `data/agent_consultations_snapshot.csv` 파일이 있는지 확인해주세요."
        )
    else:
        if data_mode == "live":
            st.caption("🟢 BigQuery 라이브 데이터")
        else:
            snapshot_month_day = pd.Timestamp(SNAPSHOT_DATE).strftime("%m월 %d일").lstrip("0").replace(" 0", " ")
            st.caption(
                f"🟡 로컬 스냅샷 데이터 ({snapshot_month_day} 기준) — "
                "BigQuery 라이브 조회 대신 그 시점 데이터를 표시 중입니다"
            )

        agents_full = agent_data["agents"]
        agent_csat_full = agent_data["csat"]
        agent_recontact_full = agent_data["recontact"]

        team_options = ["전체"] + sorted(agents_full["team"].unique().tolist())
        selected_team = st.selectbox("팀 선택", team_options)

        if selected_team == "전체":
            agents_scope = agents_full
            agent_csat_scope = agent_csat_full
            agent_recontact_scope = agent_recontact_full
        else:
            agents_scope = agents_full[agents_full["team"] == selected_team]
            agent_csat_scope = agent_csat_full[agent_csat_full["team"] == selected_team]
            agent_recontact_scope = agent_recontact_full[agent_recontact_full["team"] == selected_team]

        overall_enps = calc_enps(agents_full["agent_satisfaction"])
        team_enps = calc_team_enps(agents_full)
        gauge_value = overall_enps if selected_team == "전체" else team_enps[selected_team]
        gauge_title = "전체 eNPS" if selected_team == "전체" else f"{selected_team} eNPS"

        col_gauge, col_t1, col_t2, col_t3 = st.columns([2, 1, 1, 1])
        with col_gauge:
            st.plotly_chart(chart_enps_gauge(gauge_value, gauge_title), use_container_width=True)
        for col, team in zip([col_t1, col_t2, col_t3], ["1팀", "2팀", "3팀"]):
            with col:
                st.plotly_chart(
                    chart_enps_team_card(team, team_enps[team], team == selected_team),
                    use_container_width=True,
                )

        st.plotly_chart(chart_burnout_csat(agents_scope, agent_csat_scope, selected_team), use_container_width=True)
        st.plotly_chart(
            chart_training_comparison(agents_scope, agent_csat_scope, agent_recontact_scope, selected_team),
            use_container_width=True,
        )

with tab_report:
    st.markdown(load_report_markdown())
