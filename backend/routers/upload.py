from fastapi import APIRouter, UploadFile, File, HTTPException

router = APIRouter()

ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "application/pdf"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB


@router.post("/upload")
async def upload_receipt(file: UploadFile = File(...)):
    if file.content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(status_code=400, detail=f"지원하지 않는 파일 형식입니다. JPG, PNG, PDF만 허용됩니다.")

    contents = await file.read()
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="파일 크기가 10MB를 초과합니다.")

    # TODO: Phase 2에서 OCR 서비스 연동
    return {"message": "업로드 라우터 준비 완료 (Phase 2에서 OCR 구현 예정)"}
