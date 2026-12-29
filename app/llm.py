"""Gọi mô hình ngôn ngữ lớn qua API tương thích OpenAI.

Mọi lỗi của nhà cung cấp được đổi thành LoiLLM tại đây; phần còn lại của dịch vụ
không cần biết thư viện nào đang được dùng.
"""

import asyncio
import logging
import time

import openai

from app.cau_hinh import CauHinh

log = logging.getLogger("phan_loai")
LY_DO_DUNG = ("stop", "length", "content_filter", "tool_calls")


class LoiLLM(Exception):
    """Lỗi khi gọi nhà cung cấp. tam_thoi cho biết lát nữa gọi lại có thể được hay không."""

    def __init__(self, ma: str, tam_thoi: bool, thu_lai_sau: int | None = None):
        super().__init__(ma)
        self.ma = ma
        self.tam_thoi = tam_thoi
        self.thu_lai_sau = thu_lai_sau


def tao_client(cau_hinh: CauHinh) -> openai.AsyncOpenAI:
    return openai.AsyncOpenAI(
        base_url=cau_hinh.llm_base_url,
        api_key=cau_hinh.api_key.get_secret_value(),
        timeout=cau_hinh.thoi_gian_cho,
        max_retries=cau_hinh.so_lan_thu_lai,
    )


async def goi_llm(client: openai.AsyncOpenAI, cau_hinh: CauHinh, loi_nhac: str, noi_dung: str) -> str:
    bat_dau = time.perf_counter()
    try:
        async with asyncio.timeout(cau_hinh.han_tong):
            tra_loi = await client.chat.completions.create(
                model=cau_hinh.model_name,
                messages=[
                    {"role": "system", "content": loi_nhac},
                    {"role": "user", "content": noi_dung},
                ],
                response_format={"type": "json_object"},
                reasoning_effort=cau_hinh.muc_suy_nghi or openai.omit,
            )
    except (TimeoutError, openai.APITimeoutError) as loi:
        raise _doi_loi("qua_thoi_gian", True, bat_dau) from loi
    except openai.APIConnectionError as loi:
        raise _doi_loi("khong_ket_noi", True, bat_dau) from loi
    except openai.RateLimitError as loi:
        raise _doi_loi("bi_gioi_han", True, bat_dau, _so_giay(loi.response.headers)) from loi
    except openai.InternalServerError as loi:
        raise _doi_loi("nha_cung_cap_loi", True, bat_dau, _so_giay(loi.response.headers)) from loi
    except openai.APIStatusError as loi:
        # 400, 401, 403, 404...: gọi lại bao nhiêu lần cũng vậy, phải sửa cấu hình.
        tam_thoi = loi.status_code in (408, 409)
        raise _doi_loi(f"bi_tu_choi_{loi.status_code}", tam_thoi, bat_dau) from loi
    except ValueError as loi:  # mã 200 nhưng thân không phải JSON
        raise _doi_loi("tra_loi_sai_dang", True, bat_dau) from loi

    try:
        lua_chon = tra_loi.choices[0]
        noi_dung = str(lua_chon.message.content or "")
    except (AttributeError, IndexError, TypeError) as loi:  # chẳng hạn địa chỉ trỏ nhầm vào một trang web
        raise _doi_loi("tra_loi_sai_dang", True, bat_dau) from loi
    log.info(
        "llm=ok thoi_gian=%.2fs token_vao=%s token_ra=%s ket_thuc=%s",
        time.perf_counter() - bat_dau,
        _so_token(tra_loi.usage, "prompt_tokens"),
        _so_token(tra_loi.usage, "completion_tokens"),
        lua_chon.finish_reason if lua_chon.finish_reason in LY_DO_DUNG else "khac",
    )
    return noi_dung


def _so_token(dung, ten: str) -> int | str:
    """Chỉ ghi số vào log; nhà cung cấp trả về thứ khác hoặc không trả thì ghi dấu hỏi."""
    gia_tri = getattr(dung, ten, None)
    return gia_tri if isinstance(gia_tri, int) else "?"


def _doi_loi(ma: str, tam_thoi: bool, bat_dau: float, thu_lai_sau: int | None = None) -> LoiLLM:
    muc = logging.WARNING if tam_thoi else logging.ERROR
    log.log(muc, "llm=%s thoi_gian=%.2fs", ma, time.perf_counter() - bat_dau)
    return LoiLLM(ma, tam_thoi, thu_lai_sau)


def _so_giay(headers) -> int | None:
    gia_tri = headers.get("retry-after", "")
    return int(gia_tri) if gia_tri.isdigit() else None
