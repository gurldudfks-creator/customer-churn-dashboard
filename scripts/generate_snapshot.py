import os

from google.cloud import bigquery

PROJECT_ID = "project-4fdda586-c9f3-4e69-abc"
DATASET = "cs_data"

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

client = bigquery.Client(project=PROJECT_ID)

# 상담원 단위: agent_id별 만족도·번아웃·교육이수 + 상담원별 평균 CSAT
agent_query = f"""
WITH agent_csat AS (
  SELECT c.agent_id, AVG(s.csat) AS avg_csat
  FROM `{PROJECT_ID}.{DATASET}.consultations` c
  JOIN `{PROJECT_ID}.{DATASET}.satisfaction` s ON c.consult_id = s.consult_id
  WHERE c.agent_id IS NOT NULL
  GROUP BY c.agent_id
)
SELECT a.agent_id, a.team, a.overtime_hours_avg, a.agent_satisfaction, ac.avg_csat
FROM `{PROJECT_ID}.{DATASET}.agents` a
JOIN agent_csat ac ON a.agent_id = ac.agent_id
"""

# 상담 단위: 상담 1건마다 agent_id, team, 교육이수여부, 재문의여부, CSAT
consult_query = f"""
SELECT c.agent_id, a.team, a.training_completed_yn, c.is_recontact, s.csat
FROM `{PROJECT_ID}.{DATASET}.consultations` c
JOIN `{PROJECT_ID}.{DATASET}.satisfaction` s ON c.consult_id = s.consult_id
JOIN `{PROJECT_ID}.{DATASET}.agents` a ON c.agent_id = a.agent_id
"""

agents_df = client.query(agent_query).result().to_dataframe()
consult_df = client.query(consult_query).result().to_dataframe()

agents_path = os.path.join(DATA_DIR, "agents_snapshot.csv")
consult_path = os.path.join(DATA_DIR, "agent_consultations_snapshot.csv")

agents_df.to_csv(agents_path, index=False, encoding="utf-8-sig")
consult_df.to_csv(consult_path, index=False, encoding="utf-8-sig")

print(f"agents_snapshot.csv: {len(agents_df)}행 저장 완료 -> {agents_path}")
print(f"agent_consultations_snapshot.csv: {len(consult_df)}행 저장 완료 -> {consult_path}")
