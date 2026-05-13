# CLAUDE.md

이 파일은 Claude Code(claude.ai/code)가 이 저장소에서 작업할 때 참고하는 가이드입니다.

## 프로젝트 개요

영수증 지출 관리 앱 — 사용자가 영수증 이미지/PDF를 업로드하면 Upstage Vision LLM이 자동으로 내용을 파싱·구조화하는 경량 웹 애플리케이션. DB 미사용; 데이터는 `backend/data/expenses.json`에 누적 저장하고, Vercel의 임시 파일 시스템 문제에 대응하기 위해 클라이언트 `localStorage`에도 병행 저장한다.

## 아키텍처

```
frontend/  (React 18 + Vite + TailwindCSS)
  src/
    pages/       Dashboard.jsx | UploadPage.jsx | ExpenseDetail.jsx
    components/  DropZone, ParsePreview, ExpenseCard, SummaryCard, FilterBar,
                 Badge, Modal, Toast, Header, ProgressBar
    api/         axios.js  ← Axios 인스턴스; baseURL은 VITE_API_BASE_URL 환경변수

backend/   (Python FastAPI)
  main.py              ← 앱 초기화, CORS, 라우터 등록
  routers/             upload.py | expenses.py | summary.py
  services/            ocr_service.py (LangChain + ChatUpstage) | storage_service.py (JSON 읽기/쓰기)
  data/expenses.json   ← append-only JSON 배열

vercel.json            ← @vercel/static-build (프론트) + @vercel/python (백엔드)
```

**데이터 흐름**: 브라우저 → `POST /api/upload` (multipart) → FastAPI 파일 검증 (JPG/PNG/PDF, 10MB 이하) → `ocr_service.parse_receipt()`에서 Base64 변환 후 LangChain Chain(`ChatUpstage` + `JsonOutputParser`) 호출 → 구조화 JSON 반환 → `storage_service`로 `expenses.json`에 저장

**핵심 제약**: Vercel 서버리스는 파일 시스템이 휘발성이다. 백엔드는 `VERCEL=1` 환경변수 감지 시 `/tmp/expenses.json`을 사용하고, 프론트엔드는 저장 시 `localStorage`에도 미러링한다.

## 개발 명령어

### 백엔드
```bash
# 가상환경 생성 및 활성화
python -m venv venv
venv\Scripts\activate          # Windows

pip install -r backend/requirements.txt

# 개발 서버 실행
uvicorn backend.main:app --reload
# → http://localhost:8000/docs  (Swagger UI)

# 업로드 엔드포인트 테스트
curl -X POST http://localhost:8000/api/upload -F "file=@images/01_emart.png"
```

### 프론트엔드
```bash
cd frontend
npm install
npm run dev       # → http://localhost:5173
npm run build     # 프로덕션 빌드
npm run preview   # 프로덕션 빌드 미리보기
```

## 환경변수

| 변수명 | 위치 | 비고 |
|---|---|---|
| `UPSTAGE_API_KEY` | `.env` + Vercel 환경변수 | OCR 호출에 필수 |
| `VITE_API_BASE_URL` | 개발: `.env.local`, 프로덕션: `.env.production`에 빈값 | 빈값 = Vercel에서 동일 도메인 상대경로 사용 |
| `DATA_FILE_PATH` | 자동 감지 | `VERCEL=1`이면 백엔드가 `/tmp/expenses.json`으로 자동 설정 |

## 백엔드 `requirements.txt`
```
fastapi==0.111.0
uvicorn[standard]==0.29.0
python-multipart==0.0.9
openai>=1.30.0
python-dotenv==1.0.1
requests==2.32.0
```
> Phase 0 검증 결과: `langchain`, `langchain-upstage`, `pdf2image`, `pillow` 제거. Upstage API가 PDF/JPG/PNG 직접 처리하므로 pdf2image 불필요. Upstage API는 OpenAI SDK 호환이므로 `openai` SDK 사용.

## API 엔드포인트

| 메서드 | 경로 | 비고 |
|---|---|---|
| `POST` | `/api/upload` | multipart; 파싱된 지출 JSON 반환 |
| `GET` | `/api/expenses` | 쿼리 파라미터: `from`, `to` (YYYY-MM-DD) |
| `DELETE` | `/api/expenses/{id}` | UUID; 없으면 404 반환 |
| `PUT` | `/api/expenses/{id}` | 부분 업데이트 |
| `GET` | `/api/summary` | 쿼리 파라미터: `month` (YYYY-MM) |

## 지출 항목 JSON 스키마
```json
{
  "id": "uuid-v4",
  "created_at": "ISO-8601",
  "store_name": "string",
  "receipt_date": "YYYY-MM-DD",
  "receipt_time": "HH:MM | null",
  "category": "식료품|외식|교통|쇼핑|의료|기타",
  "items": [{ "name": "", "quantity": 0, "unit_price": 0, "total_price": 0 }],
  "subtotal": 0, "discount": 0, "tax": 0, "total_amount": 0,
  "payment_method": "string | null",
  "raw_image_path": "uploads/..."
}
```

## UI 디자인 토큰 (TailwindCSS)
- **Primary 색상**: `indigo-600` / hover `indigo-700`
- **페이지 배경**: `gray-50` / **카드·모달**: `white`, `rounded-xl border border-gray-200 shadow-sm`
- **폰트**: Pretendard → fallback Noto Sans KR
- **Toast**: `fixed bottom-4 right-4`, 3초 자동 소멸, 타입별 green/red/blue
- **반응형 그리드**: `grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4`

`tailwind.config.js`에 커스텀 keyframes 등록 필요: `slide-up`, `scale-in`, `fade-in`

## OCR 서비스 패턴
`ocr_service.py`는 LangChain의 `ChatUpstage`(모델: `document-digitization-vision`)와 `JsonOutputParser`를 Chain으로 연결한다. 시스템 프롬프트는 위 스키마 형식의 순수 JSON만 출력하도록 지시한다. PDF 입력은 `pdf2image`로 이미지 변환 후 Base64 인코딩한다. Vercel 환경에서 임시 파일은 반드시 `/tmp/` 경로를 사용한다.

## 주요 리스크
- **Vercel 파일시스템 휘발성**: 컨테이너 재시작 시 데이터 손실 → MVP에서는 `localStorage`가 클라이언트 측 폴백
- **Vercel에서 pdf2image**: Poppler 설치가 필요하며, 없을 경우 사용자에게 오류 안내 후 기능 비활성화
- **OCR 정확도**: 사용자가 `ParsePreview`에서 저장 전에 모든 필드를 직접 수정 가능

## 오류 처리 규칙
- 네트워크 단절·5xx: 빨간 Toast + 재시도 버튼
- 4xx: 노란 Toast
- 로딩 중: 제출 버튼 비활성화 (`opacity-50 cursor-not-allowed`)
- 파일 형식·크기 오류: 인라인 빨간 메시지로 즉시 차단 (API 호출 전)

## PRD 문서 동시에 업데이트
* source code가 변경되거나 라이브러리 버전이 변경되면 반드시 @PRD_영수증_지출관리앱.md 같이 업데이트합니다. 
* 기능구현이 완료되면 @PRD_영수증_지출관리앱.md 문서에 있는 수락기준과 완료 기준의 Check Box에 완료된 사항들도 반드시 체크하세요. 

### 임의로 git push 금지
* git push 요청이 있을 때만 Push 하세요. 임의로 하기 금지 