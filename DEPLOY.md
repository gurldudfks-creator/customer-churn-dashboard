# 배포 가이드

이 대시보드를 GitHub·Streamlit Community Cloud로 배포하는 방법입니다. **BigQuery 접근 권한이 있는 사람도, 없는 사람도 아래 순서만 따라 하면 정상적으로 배포됩니다.**

## 왜 이런 구조가 필요한가

"상담원 관점: 직원만족도와 고객 경험" 섹션은 BigQuery(`project-4fdda586-c9f3-4e69-abc.cs_data`)를 직접 조회합니다. 그런데:

- 로컬 개발 환경에는 `gcloud auth application-default login`으로 만든 ADC(Application Default Credentials)가 있어서 별도 설정 없이 BigQuery 조회가 됩니다.
- **Streamlit Community Cloud에는 이 ADC가 없습니다.** 별도 인증 수단을 등록하지 않으면 이 섹션에서 `TransportError` 등으로 에러가 납니다.
- BigQuery용 서비스 계정 키를 새로 만들려면 조직 정책(`iam.disableServiceAccountKeyCreation`)에 막히는 경우가 있는데, **이 정책을 스스로 풀 수 있는지 여부는 계정마다 다릅니다.**

그래서 `app.py`는 아래처럼 동작하도록 만들어져 있습니다 (`load_agent_data()` 함수, `app.py` 참고):

1. 라이브 BigQuery 조회(`load_agent_data_live()`)를 먼저 시도
2. 인증 실패든 네트워크 문제든 **어떤 이유로든 예외가 나면**, `data/agents_snapshot.csv`·`data/agent_consultations_snapshot.csv`로 만든 로컬 스냅샷(`load_agent_data_snapshot()`)으로 자동 대체
3. 화면 상단에 현재 어떤 데이터를 보고 있는지 항상 배지로 표시:
   - 🟢 `BigQuery 라이브 데이터`
   - 🟡 `로컬 스냅샷 데이터 (OO월 OO일 기준) — 배포 환경에 BigQuery 인증 정보가 없어 그 시점 데이터로 대체 표시 중입니다`

**어느 쪽이든 앱은 정상 작동합니다.** BigQuery 키를 못 만들어도 배포에는 전혀 문제가 없습니다.

## 로컬에서 그냥 실행하면

```
pip install -r requirements.txt
streamlit run app.py
```

- BigQuery 접근 권한이 있고 ADC로 로그인되어 있다면 → "상담원 관점" 섹션이 🟢 라이브로 뜹니다.
- 없다면 → 자동으로 🟡 스냅샷으로 뜹니다.

**둘 다 정상입니다.** 실제로 `GOOGLE_APPLICATION_CREDENTIALS` 환경변수를 존재하지 않는 경로로 지정해 인증을 일부러 깨뜨려도, 앱이 크래시하지 않고 🟡 스냅샷으로 정상 전환되는 것을 확인했습니다:

```powershell
$env:GOOGLE_APPLICATION_CREDENTIALS = "C:\nonexistent\bad-credentials.json"
streamlit run app.py
```

## (선택) 스냅샷 새로 만들기

`data/agents_snapshot.csv`, `data/agent_consultations_snapshot.csv`는 특정 시점(`app.py` 상단의 `SNAPSHOT_DATE`)에 미리 뽑아둔 것이라 최신이 아닐 수 있습니다. BigQuery에 접근 가능하고 최신 스냅샷으로 갱신하고 싶다면:

```
python scripts/generate_snapshot.py
```

이 스크립트는 "상담원 관점" 섹션이 실제로 쓰는 것과 같은 두 쿼리(상담원 단위, 상담 단위)를 그대로 실행해 두 CSV를 utf-8-sig로 갱신합니다. 실행 후 `app.py` 상단의 `SNAPSHOT_DATE` 값도 오늘 날짜로 함께 바꿔주세요. **이 단계는 건너뛰어도 배포에는 지장 없습니다.**

## GitHub에 올리기

이미 저장소가 있다면(이 프로젝트는 이미 아래로 연결되어 있습니다):

```
git add .
git commit -m "커밋 메시지"
git push origin main
```

본인 계정으로 새로 시작하는 경우:

```
git init
git add .
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/<본인계정>/customer-churn-dashboard.git
git push -u origin main
```

## Streamlit Community Cloud 배포

1. https://share.streamlit.io 접속 → GitHub 계정으로 로그인
2. **"Create app"** → **"Deploy a public app from GitHub"**
3. Repository: `<본인계정>/customer-churn-dashboard`, Branch: **`main`**, Main file path: `app.py`
4. **Deploy 누르기 전에 "Advanced settings" 클릭 → Python version을 3.12로 선택** (중요, 아래 트러블슈팅 참고)
5. **Deploy**

이 상태만으로도 앱은 정상 배포되고, "상담원 관점" 섹션은 🟡 스냅샷으로 표시됩니다.

## (선택) BigQuery 라이브로 연결하고 싶다면

본인 계정에 BigQuery 서비스 계정 키를 만들 수 있는 권한이 있다면:

1. GCP 콘솔 → IAM 및 관리자 → 서비스 계정 → 새 서비스 계정 생성
   - "조직 정책으로 키 생성이 차단됨"(`iam.disableServiceAccountKeyCreation`) 에러가 뜨면, 조직 관리자에게 예외 처리를 요청하거나 **이 단계를 건너뛰고 스냅샷 모드로 그대로 두면 됩니다** — 배포에 아무 문제 없습니다.
   - 서비스 계정에 `BigQuery 데이터 뷰어(BigQuery Data Viewer)`, `BigQuery 작업 사용자(BigQuery Job User)` 역할 부여
2. 키 → 새 키 만들기 → JSON → 다운로드
3. Streamlit Cloud → 앱 화면 우측 하단 **"Manage app"** → Settings → **Secrets**에 아래 형식으로 붙여넣기 (다운로드한 JSON의 각 필드를 그대로 옮김):

```toml
[gcp_service_account]
type = "service_account"
project_id = "project-4fdda586-c9f3-4e69-abc"
private_key_id = "..."
private_key = "-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----\n"
client_email = "...@....iam.gserviceaccount.com"
client_id = "..."
auth_uri = "https://accounts.google.com/o/oauth2/auth"
token_uri = "https://oauth2.googleapis.com/token"
auth_provider_x509_cert_url = "https://www.googleapis.com/oauth2/v1/certs"
client_x509_cert_url = "..."
universe_domain = "googleapis.com"
```

4. **Save** → 앱이 자동 재시작되며, "상담원 관점" 섹션 배지가 🟢 라이브로 바뀌는지 확인

`app.py`의 `get_bigquery_client()` 함수가 이 Secrets 유무를 자동으로 감지합니다 — 있으면 서비스 계정으로, 없으면(로컬처럼) ADC로 인증합니다.

## 트러블슈팅

| 증상 | 원인 | 해결 |
|---|---|---|
| 배포 로그가 `Using Python 3.14.x environment`에서 멈추거나 매우 느림 | Streamlit Cloud가 강제하는 최신 Python과 `requirements.txt`의 구버전 패키지 간 wheel 미지원 | 앱 **삭제 후 재배포**하면서 Advanced settings에서 Python 3.12 선택 (`runtime.txt`는 현재 Streamlit 버그로 무시되니 반드시 이 화면에서 지정) |
| `ModuleNotFoundError: statsmodels` | `trendline="ols"`가 내부적으로 statsmodels를 쓰는데 requirements.txt에 없음 | `requirements.txt`에 `statsmodels==0.14.6`이 있는지 확인 (이미 포함되어 있음) |
| "상담원 관점" 섹션에서 서비스 계정 키 관련 에러가 화면에 노출됨 | 이 문서 작성 이전 버전의 코드 | 최신 `app.py`는 예외를 잡아 자동으로 🟡 스냅샷으로 전환하므로, 에러 화면이 뜨면 안 됨 — 뜬다면 `app.py`가 최신 버전인지 확인 |
| 배지가 항상 🟡로만 뜨고 🟢가 안 뜸 (Secrets 등록했는데도) | 서비스 계정에 `BigQuery Job User` 역할 누락, 또는 Secrets의 `private_key` 줄바꿈(`\n`)이 깨짐 | IAM에서 역할 추가 후 Reboot / Secrets의 `private_key` 값이 JSON 원본 그대로(이스케이프된 `\n` 포함) 붙여넣어졌는지 확인 |
| 조직 정책 때문에 서비스 계정 키 자체를 못 만듦 | `iam.disableServiceAccountKeyCreation` 조직 정책 | 무시해도 됨 — 자동으로 🟡 스냅샷 모드로 전환되어 배포에는 지장 없음. 라이브 연결이 꼭 필요하면 조직 관리자에게 예외 처리 요청 |
