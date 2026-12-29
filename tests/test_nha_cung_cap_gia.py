"""Nhà cung cấp giả phải cư xử như API thật ở những chỗ người học dễ gặp."""

import json
import threading
import urllib.error
import urllib.request

import pytest

from cong_cu.nha_cung_cap_gia import MayChu, TrangThai, XuLy

MO = urllib.request.build_opener(urllib.request.ProxyHandler({}))
THAN = {"model": "gia", "messages": [{"role": "user", "content": "Xin chào các bạn"}]}


@pytest.fixture
def goi():
    """goi(than, su_co) gửi một yêu cầu tới nhà cung cấp giả, trả về mã trạng thái và thân."""
    may_chu = MayChu(("127.0.0.1", 0), XuLy)
    threading.Thread(target=may_chu.serve_forever, daemon=True).start()

    def _goi(than, su_co=(), khoa="Bearer khoa-thu", duong_dan="/v1/chat/completions"):
        XuLy.trang_thai = TrangThai(set(su_co), tre=0)
        yeu_cau = urllib.request.Request(
            f"http://127.0.0.1:{may_chu.server_port}{duong_dan}", json.dumps(than).encode(), {"Authorization": khoa}
        )
        try:
            with MO.open(yeu_cau, timeout=30) as tra_loi:
                return tra_loi.status, tra_loi.read().decode()
        except urllib.error.HTTPError as loi:
            return loi.code, loi.read().decode()

    yield _goi
    may_chu.shutdown()
    may_chu.server_close()


def test_tra_loi_dung_khuon(goi):
    ma, chu = goi(THAN)
    assert ma == 200
    assert "Xin chào" in json.loads(chu)["choices"][0]["message"]["content"]


@pytest.mark.parametrize("khoa", ["", "khoa-thu", "Bearer "], ids=["khong-co", "thieu-chu-bearer", "rong"])
def test_thieu_khoa_thi_401(goi, khoa):
    assert goi(THAN, khoa=khoa)[0] == 401


@pytest.mark.parametrize("than", [[], "chữ", {"messages": "chữ"}, {"messages": ["chữ"]}], ids="mang chu chuoi phan-tu".split())
def test_than_sai_khuon_thi_400(goi, than):
    assert goi(than)[0] == 400


def test_tung_phan_binh_thuong(goi):
    chu = goi(THAN | {"stream": True})[1]
    assert '"finish_reason": "stop"' in chu
    assert chu.endswith("data: [DONE]\n\n")


def test_tung_phan_bi_cat_thi_bao_length(goi):
    assert '"finish_reason": "length"' in goi(THAN | {"stream": True}, ["bi-cat"])[1]


def test_tung_phan_dut_giua_chung(goi):
    chu = goi(THAN | {"stream": True}, ["dut-ket-noi"])[1]
    assert '"content"' in chu
    assert "[DONE]" not in chu
