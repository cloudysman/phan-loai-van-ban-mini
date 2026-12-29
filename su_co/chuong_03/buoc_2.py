"""Bước 2: thêm giới hạn thời gian cho lời gọi LLM."""

import json
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from openai import OpenAI
from pydantic import BaseModel

LOI_NHAC = Path("app/loi_nhac.txt").read_text(encoding="utf-8")

app = FastAPI()
client = OpenAI(
    base_url=os.getenv("LLM_BASE_URL", "http://127.0.0.1:8900/v1"),
    api_key="khoa-viet-thang-trong-ma-nguon",
    timeout=6,
    max_retries=1,
)


class VanBan(BaseModel):
    noi_dung: str


@app.get("/", include_in_schema=False)
async def trang_web():
    return FileResponse("web/index.html")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/phan-loai")
def phan_loai(van_ban: VanBan):
    tra_loi = client.chat.completions.create(
        model="nha-cung-cap-gia",
        messages=[
            {"role": "system", "content": LOI_NHAC},
            {"role": "user", "content": van_ban.noi_dung},
        ],
    )
    return json.loads(tra_loi.choices[0].message.content)
