"""Công cụ chấm không được cho điểm dịch vụ chỉ trả về một câu soạn sẵn."""

import pytest

from cong_cu.cham_dich_vu import moi_truong_cham, xet_luc_binh_thuong

DUNG = {"loai_van_ban": "thông báo", "phong_xu_ly": "Đào tạo", "muc_khan": "thường", "tom_tat": "Lịch thi học kỳ I."}


@pytest.mark.parametrize(
    ("ma", "than", "so_lan_goi", "dat"),
    [
        (200, DUNG, 1, True),
        (200, DUNG | {"nguon": "llm"}, 1, True),
        (200, DUNG, 0, False),
        (200, DUNG | {"phong_xu_ly": "Tài chính"}, 1, False),
        (200, DUNG | {"tom_tat": " "}, 1, False),
        (200, DUNG | {"loai_van_ban": ["thông báo"]}, 1, False),
        (200, "xin chào", 1, False),
        (500, "Internal Server Error", 1, False),
    ],
    ids="dung co-nguon khong-hoi-llm sai-phong tom-tat-rong sai-kieu khong-phai-json loi-500".split(),
)
def test_xet_luc_binh_thuong(ma, than, so_lan_goi, dat):
    assert xet_luc_binh_thuong(ma, than, so_lan_goi)[0] is dat


def test_cham_khong_phu_thuoc_cau_hinh_cua_may(monkeypatch):
    for ten, gia_tri in {"THOI_GIAN_CHO": "30", "DUNG_DU_PHONG": "false", "ALL_PROXY": "socks5://127.0.0.1:9"}.items():
        monkeypatch.setenv(ten, gia_tri)
    moi_truong = moi_truong_cham()
    assert (moi_truong["THOI_GIAN_CHO"], moi_truong["DUNG_DU_PHONG"]) == ("8", "true")
    assert "ALL_PROXY" not in moi_truong
    assert moi_truong["NO_PROXY"] == "*"
