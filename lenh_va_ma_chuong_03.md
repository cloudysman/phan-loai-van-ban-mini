# Lệnh và đoạn mã của chương 3

Chép từ đây thay vì chép từ PDF. Dấu nhắc `$` đã được bỏ; dòng có `...` là chỗ học liệu rút gọn.

## 3.1.2 Đoạn mã, thư viện và dịch vụ khác nhau ở người dùng

Tập tin `hoi.py`:

```python
from openai import OpenAI

client = OpenAI(base_url="http://127.0.0.1:8900/v1", api_key="khoa-thu")
tra_loi = client.chat.completions.create(
    model="nha-cung-cap-gia",
    messages=[{"role": "user", "content": "Xin chào"}],
)
print(tra_loi.choices[0].message.content)
```

## 3.2.2 Một lượt trao đổi là vài dòng chữ

```bash
printf 'GET /health HTTP/1.1\r\nHost: 127.0.0.1:8000\r\n'\
'Connection: close\r\n\r\n' | nc 127.0.0.1 8000
```

```bash
curl -sv http://127.0.0.1:8000/chat \
    -H 'Content-Type: application/json' -d '{"message": "Xin chào"}'
```

## 3.2.5 Mã trạng thái cho biết bên nào cần xem trước

```bash
curl -s -w '\n%{http_code}\n' http://127.0.0.1:8000/chats
curl -s -w '\n%{http_code}\n' http://127.0.0.1:8000/chat
curl -s -w '\n%{http_code}\n' http://127.0.0.1:8000/chat \
    -H 'Content-Type: application/json' -d '{"mesage": "Xin chào"}'
```

## 3.2.7 Số giây là manh mối thứ hai sau mã trạng thái

```bash
D='tên miền %{time_namelookup}  nối %{time_connect}  '
D="$D"'TLS %{time_appconnect}  byte đầu %{time_starttransfer}\n'
U=https://generativelanguage.googleapis.com/v1beta/openai/models
curl -s -o /dev/null -o /dev/null -w "$D" $U $U
```

## 3.3.2 Bốn chỗ đặt dữ liệu vào

```bash
curl -s 'http://127.0.0.1:8000/messages?limit=2&after=2'
```

## 3.3.3 JSON chặt hơn vẻ ngoài của nó

```json
{
  "message": "Xin chào",
  "max_words": 60,
  "stream": false
}
```

## 3.4.1 Ba thành phần của một endpoint

Tập tin `main.py`:

```python
from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="chat-service")


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class ChatResponse(BaseModel):
    reply: str = Field(min_length=1)


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    answer = call_llm(req.message)
    return ChatResponse(reply=answer)
```

Tập tin `main.py`:

```python
def call_llm(cau_hoi: str) -> str:  # viết tạm, mục 3.7 thay bằng lời gọi thật
    return "Đã nhận: " + cau_hoi
```

```bash
uvicorn main:app --reload
```

## 3.4.3 Khai báo kiểu cho biết tham số nằm ở đâu

Tập tin `main.py`:

```python
from typing import Annotated

from fastapi import Query


@app.get("/messages/{message_id}")
async def read_message(message_id: int) -> Message:
    ...


@app.get("/messages")
async def list_messages(
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    after: int = 0,
) -> list[Message]:
    ...
```

## 3.4.4 Kiểm tra dữ liệu ngay ở cửa

Tập tin `main.py`:

```python
from pydantic import BaseModel, ConfigDict, Field


class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    message: str = Field(min_length=1, max_length=4000)
```

Tập tin `app/main.py` có sẵn trong bộ thực hành.

## 3.4.5 Response model quyết định thứ được đưa ra ngoài

Tập tin `main.py`:

```python
@app.post("/chat-khong-loc")
async def chat_khong_loc(req: ChatRequest):
    return tra_loi_day_du(req.message)


@app.post("/chat-co-loc", response_model=ChatResponse)
async def chat_co_loc(req: ChatRequest):
    return tra_loi_day_du(req.message)
```

## 3.4.6 Mỗi lượt gọi có một mã riêng

Tập tin `main.py`:

```python
import logging
import uuid

from fastapi import Request
from fastapi.responses import JSONResponse

logging.basicConfig(
    level="INFO", format="%(asctime)s %(levelname)s %(message)s"
)
log = logging.getLogger("chat")


@app.middleware("http")
async def gan_ma(request: Request, goi_tiep):
    ma = uuid.uuid4().hex[:8]
    request.state.ma = ma  # để hàm xử lý ghi log cùng mã
    try:
        phan_hoi = await goi_tiep(request)
    except Exception:  # lỗi mà chưa chỗ nào xử lý
        log.exception("ma=%s", ma)
        phan_hoi = JSONResponse({"detail": "Dịch vụ gặp lỗi."}, 500)
    phan_hoi.headers["X-Request-ID"] = ma
    log.info("ma=%s %s %s %s", ma, request.method,
             request.url.path, phan_hoi.status_code)
    return phan_hoi
```

## 3.4.7 Trang web khác nguồn bị trình duyệt chặn

Tập tin `main.py`:

```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5500"],
    allow_methods=["POST"],
    allow_headers=["Content-Type", "X-API-Key"],
    expose_headers=["X-Request-ID"],
)
```

## 3.5.3 Một lời gọi chặn làm cả dịch vụ đứng yên

Tập tin `ba_cach.py`:

```python
@app.get("/a")
async def a():  # async def, bên trong là một lời gọi chặn
    time.sleep(2)


@app.get("/b")
def b():  # def thường, FastAPI đưa sang thread riêng
    time.sleep(2)


@app.get("/c")
async def c():  # async def, chờ bằng await
    await asyncio.sleep(2)
```

```bash
time seq 3 | xargs -P 3 -I{} curl -s http://127.0.0.1:8000/a
```

## 3.5.5 Thêm tiến trình thì bộ nhớ tách riêng

Tập tin `dem.py`:

```python
dem = 0


@app.post("/dem")
async def tang():
    global dem
    dem += 1
    return {"tien_trinh": os.getpid(), "so_luot": dem}
```

## 3.5.6 Còn sống và sẵn sàng là hai câu hỏi khác nhau

Tập tin `main.py`:

```python
@app.get("/health")
async def health():
    return {"status": "ok"}
```

## 3.6.1 Cấu hình là thứ đổi theo nơi chạy

Tập tin `.env`:

```text
LLM_BASE_URL=http://127.0.0.1:8900/v1
API_KEY=khoa-thu-tren-may
MODEL_NAME=nha-cung-cap-gia
TIMEOUT_S=10
```

## 3.6.2 Thiếu cấu hình thì dừng ngay lúc khởi động

Tập tin `main.py`:

```python
import os

from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("API_KEY")
```

Tập tin `main.py`:

```python
if not api_key:
    raise SystemExit("Thiếu API_KEY. Sao chép .env.example thành .env.")
```

Tập tin `cau_hinh.py`:

```python
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", hide_input_in_errors=True
    )

    api_key: SecretStr = Field(min_length=1)
    llm_base_url: str
    model_name: str
    timeout_s: float = Field(default=8, gt=0, le=60)


if __name__ == "__main__":
    print("timeout_s =", Settings().timeout_s)
```

Tập tin `main.py`:

```python
from cau_hinh import Settings

settings = Settings()
```

## 3.6.3 Khi một biến có ở nhiều nơi

```bash
python cau_hinh.py
TIMEOUT_S=5 python cau_hinh.py
```

## 3.6.4 Khóa API trả lời câu hỏi ai đang gọi

Tập tin `kiem_khoa.py`:

```python
import secrets
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import APIKeyHeader

app = FastAPI()
header_khoa = APIKeyHeader(name="X-API-Key")
KHOA = {"khoa-phong-dao-tao": {"chat"}, "khoa-chi-xem": set()}


def nguoi_goi(khoa: Annotated[str, Depends(header_khoa)]) -> set[str]:
    for khoa_dung, quyen in KHOA.items():
        if secrets.compare_digest(khoa.encode(), khoa_dung.encode()):
            return quyen
    raise HTTPException(status_code=401, detail="Khóa không đúng")


@app.post("/chat")
async def chat(quyen: Annotated[set[str], Depends(nguoi_goi)]):
    if "chat" not in quyen:
        raise HTTPException(403, detail="Khóa này không được gọi /chat")
    return {"reply": "Xin chào"}
```

## 3.6.5 Lấy khóa ở Google AI Studio

```bash
read -rs API_KEY
U=https://generativelanguage.googleapis.com/v1beta/openai
curl -s $U/chat/completions -H "Authorization: Bearer $API_KEY" \
    -H 'Content-Type: application/json' \
    -d '{"model": "gemini-helium",
         "messages": [{"role": "user", "content": "Xin chào"}]}'
```

## 3.7.2 Một lượt gọi LLM là một yêu cầu POST

```bash
curl -s http://127.0.0.1:8900/v1/chat/completions \
    -H 'Authorization: Bearer khoa-thu' \
    -H 'Content-Type: application/json' \
    -d '{"model": "nha-cung-cap-gia",
         "messages": [{"role": "user", "content": "Xin chào"}]}'
```

## 3.7.3 Một client dùng chung cho cả dịch vụ

Tập tin `main.py`:

```python
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from openai import AsyncOpenAI

from cau_hinh import Settings

settings = Settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.llm = AsyncOpenAI(
        base_url=settings.llm_base_url,
        api_key=settings.api_key.get_secret_value(),
    )
    yield  # hàm tạm dừng ở đây suốt thời gian dịch vụ chạy
    await app.state.llm.close()


app = FastAPI(title="chat-service", lifespan=lifespan)


def lay_llm(request: Request) -> AsyncOpenAI:
    return request.app.state.llm


LLM = Annotated[AsyncOpenAI, Depends(lay_llm)]
```

Tập tin `main.py`:

```python
@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest, llm: LLM):
    tra_loi = await llm.chat.completions.create(
        model=settings.model_name,
        messages=[{"role": "user", "content": req.message}],
    )
    return ChatResponse(reply=lay_chu(tra_loi))
```

## 3.7.4 Mô hình chỉ biết những gì có trong yêu cầu

```json
{"messages": [
  {"role": "user",
   "content": "Còn của Nhật?"}
]}
```

```json
{"messages": [
  {"role": "user",
   "content": "Thủ đô của Pháp?"},
  {"role": "assistant",
   "content": "Paris."},
  {"role": "user",
   "content": "Còn của Nhật?"}
]}
```

## 3.7.7 Câu trả lời của LLM là dữ liệu từ bên ngoài

Tập tin `lich_thi.py`:

```python
from datetime import date

from pydantic import BaseModel, Field


class LichThi(BaseModel):
    mon: str = Field(min_length=1)
    ngay: date | None
    phong: str | None


lich = LichThi.model_validate_json(cau_tra_loi)
```

Tập tin `main.py`:

```python
from fastapi import HTTPException


def lay_chu(tra_loi) -> str:
    chu = ""
    if tra_loi.choices:  # có lúc nhà cung cấp trả danh sách rỗng
        chu = (tra_loi.choices[0].message.content or "").strip()
    if not chu:
        raise HTTPException(502, "LLM trả về câu trả lời rỗng.")
    return chu
```

## 3.7.8 Trả lời từng phần để người dùng bớt chờ

Tập tin `main.py`:

```python
from collections.abc import AsyncIterable

from fastapi.sse import EventSourceResponse, ServerSentEvent
from openai import OpenAIError


@app.post("/chat/stream", response_class=EventSourceResponse)
async def tung_phan(
    req: ChatRequest, llm: LLM
) -> AsyncIterable[ServerSentEvent]:
    try:
        dong_chu = await llm.chat.completions.create(
            model=settings.model_name,
            messages=[{"role": "user", "content": req.message}],
            stream=True,
        )
        async for manh in dong_chu:
            if manh.choices and manh.choices[0].delta.content:
                yield ServerSentEvent(
                    data=manh.choices[0].delta.content, event="chu"
                )
    except OpenAIError:
        yield ServerSentEvent(data="LLM chưa trả lời xong.", event="loi")
```

## 3.8.4 Thời gian chờ và hạn tổng là hai đồng hồ khác nhau

Tập tin `main.py`:

```python
app.state.llm = AsyncOpenAI(
    base_url=settings.llm_base_url,
    api_key=settings.api_key.get_secret_value(),
    timeout=6,
    max_retries=1,
)
```

Tập tin `main.py`:

```python
import asyncio

HAN_TONG = 12  # giây, nhỏ hơn lời hứa 15 giây

async with asyncio.timeout(HAN_TONG):
    tra_loi = await llm.chat.completions.create(
        model=settings.model_name,
        messages=[{"role": "user", "content": req.message}],
    )
```

Tập tin `main.py`, sau khi sửa:

```python
app.state.llm = AsyncOpenAI(
    base_url=settings.llm_base_url,
    api_key=settings.api_key.get_secret_value(),
    timeout=settings.timeout_s,
    max_retries=1,
)
```

## 3.8.7 Báo lỗi bằng 502, 503 và 504

Tập tin `main.py`:

```python
from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    InternalServerError,
    RateLimitError,
)

try:
    ...  # lời gọi LLM trong hạn tổng, mục 3.8.4
except (TimeoutError, APITimeoutError):
    raise HTTPException(504, "LLM chưa trả lời kịp. Hãy thử lại sau.")
except (RateLimitError, InternalServerError) as loi:
    cho = loi.response.headers.get("retry-after", "30")
    raise HTTPException(503, "LLM đang quá tải.", {"Retry-After": cho})
except (APIConnectionError, APIStatusError):
    raise HTTPException(502, "Không gọi được LLM. Hãy báo người phụ trách.")
```

## 3.9.2 Kiểm thử dịch vụ mà không gọi LLM thật

Tập tin `test_main.py`:

```python
import asyncio
import os
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

os.environ.update(
    API_KEY="khoa-thu", LLM_BASE_URL="http://khong-goi-toi", MODEL_NAME="gia"
)
import main  # phải đặt biến môi trường trước
```

Tập tin `test_main.py`:

```python
class LLMGia:
    """Đứng vào chỗ của AsyncOpenAI, trả câu xếp sẵn sau `tre` giây."""

    def __init__(self):
        self.tre, self.so_lan = 0, 0
        self.chat = SimpleNamespace(completions=self)

    async def create(self, **tham_so):
        self.so_lan += 1
        await asyncio.sleep(self.tre)
        return SimpleNamespace(
            choices=[SimpleNamespace(
                message=SimpleNamespace(content="Xin chào"),
                finish_reason="stop",
            )],
            usage=SimpleNamespace(prompt_tokens=3, completion_tokens=2),
        )


@pytest.fixture
def llm():
    gia = LLMGia()
    main.app.dependency_overrides[main.lay_llm] = lambda: gia
    yield gia
    main.app.dependency_overrides.clear()


client = TestClient(main.app)
```

Tập tin `test_main.py`:

```python
@pytest.mark.parametrize(
    "than", [{}, {"message": "   "}, {"message": "a" * 4001}]
)
def test_du_lieu_sai_thi_khong_goi_llm(llm, than):
    assert client.post("/chat", json=than).status_code == 422
    assert llm.so_lan == 0


def test_qua_han_thi_504(llm, monkeypatch):
    monkeypatch.setattr(main, "HAN_TONG", 0.2)
    llm.tre = 5
    phan_hoi = client.post("/chat", json={"message": "Chào bạn"})
    assert phan_hoi.status_code == 504
```

Tập tin `test_main.py`:

```python
def test_health():
    with TestClient(main.app) as c:  # with: chạy cả lifespan
        assert c.get("/health").json() == {"status": "ok"}


def test_cau_hoi_binh_thuong(llm):
    phan_hoi = client.post("/chat", json={"message": "Chào bạn"})
    assert phan_hoi.status_code == 200
    assert phan_hoi.json() == {"reply": "Xin chào"}
```

## 3.9.4 Log trả lời ba câu hỏi

Tập tin `main.py`, sau khi sửa:

```python
import time

LY_DO_DUNG = ("stop", "length", "content_filter", "tool_calls")
...
@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest, llm: LLM, request: Request):
    bat_dau, ket_qua = time.perf_counter(), "llm=hong"
    try:
        ...
        chu = lay_chu(tra_loi)  # rỗng thì dừng ở đây, log ghi llm=hong
        ly_do = tra_loi.choices[0].finish_reason
        if ly_do not in LY_DO_DUNG:  # không chép chữ lạ vào log
            ly_do = "khac"
        ket_qua = f"llm=ok ket_thuc={ly_do}"
        if dung := tra_loi.usage:  # có nhà cung cấp không trả số token
            ket_qua += f" token={dung.prompt_tokens}/{dung.completion_tokens}"
    except (TimeoutError, APITimeoutError) as loi:
        ket_qua = f"llm={type(loi).__name__}"  # cả ba khối đều thêm
        ...
    finally:
        log.info("ma=%s %s thoi_gian=%.2fs", request.state.ma, ket_qua,
                 time.perf_counter() - bat_dau)
    return ChatResponse(reply=chu)
```

## 3.12.1 Chuẩn bị trong năm phút

```bash
git clone https://github.com/cloudysman/phan-loai-van-ban-mini.git
```

```bash
pip install -r requirements.txt
cp .env.example .env
```

## 3.12.2 Dựng lại sự cố lúc 14 giờ

```bash
python cong_cu/nha_cung_cap_gia.py --su-co qua-tai   # terminal thứ nhất
uvicorn su_co.chuong_03.buoc_0:app                   # terminal thứ hai
```

```bash
curl -s -w '\nmã %{http_code}, sau %{time_total} giây\n' \
    http://127.0.0.1:8000/phan-loai \
    -H 'Content-Type: application/json' -d @du_lieu_mau/yeu_cau.json
```

## 3.12.3 Chấm điểm trước khi sửa

```bash
python cong_cu/cham_dich_vu.py su_co.chuong_03.buoc_0:app
```

## 3.12.4 Năm chỗ sửa

Tập tin `su_co/chuong_03/buoc_2.py` có sẵn trong bộ thực hành.

Tập tin `su_co/chuong_03/buoc_4.py` có sẵn trong bộ thực hành.

## 3.12.6 Đo tỉ lệ đúng: luật từ khóa và LLM

```bash
python cong_cu/do_chinh_xac.py
```

## 3.12.7 Mười phút với một sự cố chưa biết tên

```bash
python cong_cu/nha_cung_cap_gia.py --ma 2912   # terminal thứ nhất
uvicorn app.main:app                           # terminal thứ hai
```

## 3.12.8 Đem cách làm sang dịch vụ trò chuyện và nộp bài

```bash
git archive -o bai_nop.zip HEAD
unzip -l bai_nop.zip
```

## Trang tra cứu nhanh

```bash
U=http://127.0.0.1:8000/chat
J='Content-Type: application/json'
curl -s $U -H "$J" \
 -d '{"message": "Xin chào"}' \
 -w '\n%{http_code} %{time_total}\n'
```
