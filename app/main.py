"""Dịch vụ phân loại văn bản: GET /health, POST /phan-loai và một trang web để thử."""

import logging
import uuid
from contextlib import asynccontextmanager
from contextvars import ContextVar
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from app.cau_hinh import CauHinh
from app.llm import LoiLLM, tao_client
from app.phan_loai import KetQua, phan_loai_van_ban

TRANG_WEB = Path(__file__).parent.parent / "web" / "index.html"
ma_yeu_cau: ContextVar[str] = ContextVar("ma_yeu_cau", default="-")


class ThemMa(logging.Filter):
    """Gắn mã yêu cầu vào mọi dòng log, để lần theo một lượt gọi từ đầu đến cuối."""

    def filter(self, ban_ghi: logging.LogRecord) -> bool:
        ban_ghi.ma = ma_yeu_cau.get()
        return True


def dat_log() -> logging.Logger:
    log = logging.getLogger("phan_loai")
    if not log.handlers:
        noi_ghi = logging.StreamHandler()
        noi_ghi.setFormatter(logging.Formatter("%(asctime)s %(levelname)s ma=%(ma)s %(message)s"))
        noi_ghi.addFilter(ThemMa())
        log.addHandler(noi_ghi)
        log.setLevel(logging.INFO)
    return log


log = dat_log()


@asynccontextmanager
async def vong_doi(app: FastAPI):
    # Thiếu API_KEY thì dịch vụ dừng ngay lúc khởi động, không đợi tới yêu cầu đầu tiên.
    app.state.cau_hinh = CauHinh()
    app.state.client = tao_client(app.state.cau_hinh)
    yield
    await app.state.client.close()


app = FastAPI(title="Phân loại văn bản", version="0.3.0", lifespan=vong_doi)


class YeuCau(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    noi_dung: str = Field(
        min_length=20,
        max_length=20_000,
        description="Toàn văn văn bản",
        examples=["THÔNG BÁO\nVề lịch thi kết thúc học phần học kỳ I"],
    )


class BaoLoi(BaseModel):
    detail: str
    ma_yeu_cau: str


LOI_LA = "Dịch vụ gặp lỗi. Hãy báo người phụ trách kèm mã yêu cầu."


@app.middleware("http")
async def gan_ma_yeu_cau(yeu_cau: Request, xu_ly_tiep):
    ma = uuid.uuid4().hex[:8]
    ma_yeu_cau.set(ma)
    try:
        tra_loi = await xu_ly_tiep(yeu_cau)
    except Exception:  # lỗi mà chưa chỗ nào xử lý: vẫn ghi log và trả mã để tra
        log.exception("loi_chua_xu_ly")
        tra_loi = JSONResponse({"detail": LOI_LA, "ma_yeu_cau": ma}, status_code=500)
    tra_loi.headers["X-Request-ID"] = ma
    return tra_loi


@app.exception_handler(RequestValidationError)
async def bao_du_lieu_sai(yeu_cau: Request, loi: RequestValidationError) -> JSONResponse:
    # Phản hồi có sẵn của FastAPI chép lại cả giá trị bị từ chối, mà văn bản có thể chứa dữ liệu cá nhân.
    cho_sai = [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in loi.errors()]
    return JSONResponse({"detail": cho_sai}, status_code=422)


# Lỗi nào không có trong bảng: tạm thời thì 503, còn lại là sai cấu hình nên 502.
BAO_LOI = {
    "qua_thoi_gian": (504, "LLM trả lời quá lâu. Hãy thử lại sau ít phút."),
    "khong_ket_noi": (502, "Không kết nối được với LLM. Hãy thử lại sau ít phút."),
    "tra_loi_sai_dang": (502, "LLM trả lời sai định dạng. Hãy thử lại."),
}
QUA_TAI = (503, "LLM đang quá tải. Hãy thử lại sau ít phút.")
SAI_CAU_HINH = (502, "Không gọi được LLM vì cấu hình sai. Hãy báo người phụ trách kèm mã yêu cầu.")


@app.exception_handler(LoiLLM)
async def bao_loi_llm(yeu_cau: Request, loi: LoiLLM) -> JSONResponse:
    ma_http, thong_bao = BAO_LOI.get(loi.ma, QUA_TAI if loi.tam_thoi else SAI_CAU_HINH)
    cho = 30 if loi.thu_lai_sau is None else loi.thu_lai_sau
    dau = {"Retry-After": str(cho)} if ma_http == 503 else {}
    return JSONResponse(
        {"detail": thong_bao, "ma_yeu_cau": ma_yeu_cau.get()}, status_code=ma_http, headers=dau
    )


@app.get("/", include_in_schema=False)
async def trang_web() -> FileResponse:
    return FileResponse(TRANG_WEB)


@app.get("/health", summary="Dịch vụ còn trả lời không")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post(
    "/phan-loai",
    summary="Phân loại một văn bản",
    responses={ma: {"model": BaoLoi} for ma in (502, 503, 504)},
)
async def phan_loai(yeu_cau: YeuCau, goc: Request) -> KetQua:
    ket_qua = await phan_loai_van_ban(yeu_cau.noi_dung, goc.app.state.client, goc.app.state.cau_hinh)
    log.info("phan_loai nguon=%s loai=%s so_ky_tu=%d", ket_qua.nguon, ket_qua.loai_van_ban, len(yeu_cau.noi_dung))
    return ket_qua
