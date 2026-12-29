"""Ghép prompt, gọi LLM, kiểm tra câu trả lời, chuyển sang dự phòng khi cần."""

import logging
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.cau_hinh import CauHinh
from app.du_phong import phan_loai_theo_luat
from app.llm import LoiLLM, goi_llm

log = logging.getLogger("phan_loai")
LOI_NHAC = (Path(__file__).parent / "loi_nhac.txt").read_text(encoding="utf-8")


class NhanVanBan(BaseModel):
    """Bốn trường mà LLM phải trả về. Giá trị ngoài danh sách bị từ chối."""

    model_config = ConfigDict(str_strip_whitespace=True)

    loai_van_ban: Literal[
        "công văn", "quyết định", "thông báo", "tờ trình", "kế hoạch", "báo cáo", "khác"
    ]
    phong_xu_ly: Literal[
        "Hành chính", "Đào tạo", "Tài chính", "Công tác sinh viên", "Khoa học công nghệ"
    ]
    muc_khan: Literal["thường", "khẩn", "thượng khẩn", "hỏa tốc"]
    tom_tat: str = Field(min_length=1, max_length=400)


class KetQua(NhanVanBan):
    """Câu trả lời của dịch vụ: bốn trường trên và nguồn của chúng. Nguồn nào cũng cần người duyệt."""

    nguon: Literal["llm", "luat_du_phong"]


async def phan_loai_van_ban(noi_dung: str, client, cau_hinh: CauHinh) -> KetQua:
    try:
        tra_loi = await goi_llm(client, cau_hinh, LOI_NHAC, noi_dung)
        nhan = NhanVanBan.model_validate_json(_bo_vo_boc(tra_loi))
    except LoiLLM as loi:
        # Lỗi cấu hình (sai khóa, sai tên mô hình) phải lộ ra để có người sửa, không che bằng dự phòng.
        if not (loi.tam_thoi and cau_hinh.dung_du_phong):
            raise
        return _ket_qua_du_phong(noi_dung)
    except ValidationError as loi:
        cho_hong = ",".join("/".join(map(str, (*e["loc"], e["type"]))) for e in loi.errors())
        log.warning("llm=tra_loi_sai_dang loi=%s", cho_hong)
        if not cau_hinh.dung_du_phong:
            raise LoiLLM("tra_loi_sai_dang", tam_thoi=True) from loi
        return _ket_qua_du_phong(noi_dung)
    return KetQua(**nhan.model_dump(), nguon="llm")


def _ket_qua_du_phong(noi_dung: str) -> KetQua:
    return KetQua(**phan_loai_theo_luat(noi_dung), nguon="luat_du_phong")


def _bo_vo_boc(tra_loi: str) -> str:
    """Bỏ hàng rào ```json mà nhiều mô hình tự thêm quanh JSON."""
    khop = re.fullmatch(r"\s*```\w*(.*)```\s*", tra_loi, re.DOTALL)
    return khop[1] if khop else tra_loi
