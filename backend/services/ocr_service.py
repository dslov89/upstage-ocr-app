import os
import json
import requests
from openai import OpenAI

UPSTAGE_API_KEY = os.environ.get("UPSTAGE_API_KEY", "")

SYSTEM_PROMPT = """당신은 영수증 OCR 전문가입니다.
아래 OCR 추출 텍스트를 분석하여 다음 JSON 형식으로만 응답하세요. 다른 텍스트는 절대 포함하지 마세요.

{
  "store_name": "string",
  "receipt_date": "YYYY-MM-DD",
  "receipt_time": "HH:MM 또는 null",
  "category": "식료품|외식|교통|쇼핑|의료|기타",
  "items": [{"name": "string", "quantity": 1, "unit_price": 0, "total_price": 0}],
  "subtotal": 0,
  "discount": 0,
  "tax": 0,
  "total_amount": 0,
  "payment_method": "string 또는 null"
}"""


def ocr_document(file_bytes: bytes, filename: str, content_type: str) -> str:
    """Upstage /v1/document-digitization API로 텍스트 추출"""
    response = requests.post(
        "https://api.upstage.ai/v1/document-digitization",
        headers={"Authorization": f"Bearer {UPSTAGE_API_KEY}"},
        files={"document": (filename, file_bytes, content_type)},
        data={"model": "ocr"},
        timeout=30,
    )
    response.raise_for_status()
    result = response.json()
    # 전체 페이지 텍스트 합치기
    pages = result.get("pages", [])
    return "\n".join(p.get("text", "") for p in pages)


def structure_receipt(ocr_text: str) -> dict:
    """Solar LLM으로 OCR 텍스트를 JSON 구조화"""
    client = OpenAI(
        api_key=UPSTAGE_API_KEY,
        base_url="https://api.upstage.ai/v1",
    )
    response = client.chat.completions.create(
        model="solar-pro",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"다음 영수증 텍스트를 분석해주세요:\n\n{ocr_text}"},
        ],
        max_tokens=1024,
        temperature=0,
    )
    raw = response.choices[0].message.content.strip()
    # JSON 블록 제거
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    return json.loads(raw.strip())


def parse_receipt(file_bytes: bytes, filename: str, content_type: str) -> dict:
    """OCR + 구조화를 합쳐서 지출 JSON 반환"""
    ocr_text = ocr_document(file_bytes, filename, content_type)
    return structure_receipt(ocr_text)
