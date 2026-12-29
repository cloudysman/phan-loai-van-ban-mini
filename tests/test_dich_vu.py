import json
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import httpx2
import openai
import pytest
from pydantic import ValidationError

from app.cau_hinh import CauHinh

VAN_BAN = "TRƯỜNG ĐẠI HỌC MẪU\n\nTHÔNG BÁO\nVề lịch thi kết thúc học phần học kỳ I năm học 2026-2027"
NHAN = {
    "loai_van_ban": "thông báo",
    "phong_xu_ly": "Đào tạo",
    "muc_khan": "thường",
    "tom_tat": "Lịch thi kết thúc học phần học kỳ I.",
}
YEU_CAU = httpx2.Request("POST", "http://llm.test/v1/chat/completions")


def loi_http(lop, ma, dau=None):
    return lop("lỗi giả", response=httpx2.Response(ma, request=YEU_CAU, headers=dau or {}), body=None)


QUA_HAN = openai.APITimeoutError(request=YEU_CAU)
KHONG_NOI = openai.APIConnectionError(request=YEU_CAU)
TRANG_WEB = SimpleNamespace(choices=None)  # máy chủ trả lời 200 nhưng không phải API của LLM
KHONG_LUA_CHON = SimpleNamespace(choices=[], usage=None)
THIEU_CAU_TRA_LOI = SimpleNamespace(choices=[SimpleNamespace(message=None, finish_reason="stop")], usage=None)
THAN_HONG = json.JSONDecodeError("Expecting value", "", 0)


def gui(dich_vu, noi_dung=VAN_BAN):
    return dich_vu.post("/phan-loai", json={"noi_dung": noi_dung})


def test_health(dich_vu):
    assert dich_vu.get("/health").json() == {"status": "ok"}


def test_phan_loai_dung(dich_vu, llm):
    llm.ket_qua = [json.dumps(NHAN)]
    assert gui(dich_vu).json() == NHAN | {"nguon": "llm"}


@pytest.mark.parametrize("rao", ["```json\n{}\n```", "```JSON\n{}\n```", "```\n{}```", "\n{}\n"])
def test_bo_hang_rao_ma(dich_vu, llm, rao):
    llm.ket_qua = [rao.replace("{}", json.dumps(NHAN))]
    assert gui(dich_vu).json()["nguon"] == "llm"


@pytest.mark.parametrize("noi_dung", ["", "ngắn quá", " " * 30, "a" * 20_001], ids=["rong", "ngan", "dau-cach", "dai"])
def test_dau_vao_sai_khong_goi_llm(dich_vu, llm, noi_dung):
    assert gui(dich_vu, noi_dung).status_code == 422
    assert llm.so_lan_goi == 0


def test_loi_422_khong_chep_lai_noi_dung(dich_vu):
    tra_loi = gui(dich_vu, "CCCD 012345678901")  # ngắn hơn 20 ký tự
    assert tra_loi.status_code == 422
    assert tra_loi.json()["detail"][0]["loc"] == ["body", "noi_dung"]
    assert "012345678901" not in tra_loi.text


@pytest.mark.parametrize(
    "ket_qua",
    [
        QUA_HAN,
        KHONG_NOI,
        loi_http(openai.RateLimitError, 429),
        loi_http(openai.InternalServerError, 503),
        loi_http(openai.APIStatusError, 408),
        loi_http(openai.ConflictError, 409),
        TRANG_WEB,
        KHONG_LUA_CHON,
        THIEU_CAU_TRA_LOI,
        THAN_HONG,
        "không phải JSON",
        json.dumps(NHAN)[:40],
        json.dumps(NHAN | {"loai_van_ban": "thư mời"}),
        json.dumps(NHAN | {"tom_tat": "   "}),
    ],
    ids="qua-han mat-ket-noi 429 503 408 409 trang-web khong-lua-chon thieu-cau-tra-loi than-hong khong-phai-json bi-cat nhan-la"
    " tom-tat-rong".split(),
)
def test_hong_tam_thoi_thi_dung_du_phong(dich_vu, llm, ket_qua):
    llm.ket_qua = [ket_qua]
    tra_loi = gui(dich_vu)
    assert tra_loi.status_code == 200
    assert tra_loi.json()["nguon"] == "luat_du_phong"


@pytest.mark.parametrize(
    ("ket_qua", "ma", "thu_lai_sau"),
    [
        (QUA_HAN, 504, None),
        (KHONG_NOI, 502, None),
        ("không phải JSON", 502, None),
        (loi_http(openai.RateLimitError, 429, {"retry-after": "12"}), 503, "12"),
        (loi_http(openai.RateLimitError, 429, {"retry-after": "0"}), 503, "0"),
        (loi_http(openai.InternalServerError, 500), 503, "30"),
    ],
    ids=["qua-han", "mat-ket-noi", "khong-phai-json", "429", "429-goi-lai-ngay", "500"],
)
def test_tat_du_phong_thi_bao_loi_ro(dich_vu, llm, cau_hinh, ket_qua, ma, thu_lai_sau):
    cau_hinh.dung_du_phong = False
    llm.ket_qua = [ket_qua]
    tra_loi = gui(dich_vu)
    assert (tra_loi.status_code, tra_loi.headers.get("retry-after")) == (ma, thu_lai_sau)
    assert tra_loi.json()["ma_yeu_cau"] == tra_loi.headers["x-request-id"]


@pytest.mark.parametrize(
    "ket_qua",
    [
        loi_http(openai.BadRequestError, 400),
        loi_http(openai.AuthenticationError, 401),
        loi_http(openai.NotFoundError, 404),
    ],
    ids=["400", "401", "404"],
)
def test_loi_cau_hinh_khong_bi_che(dich_vu, llm, ket_qua):
    llm.ket_qua = [ket_qua]
    tra_loi = gui(dich_vu)
    assert tra_loi.status_code == 502
    assert "retry-after" not in tra_loi.headers


def test_mot_nguoi_cho_khong_lam_nguoi_khac_cho(dich_vu, llm):
    llm.tre, llm.ket_qua = 0.6, [json.dumps(NHAN)]
    with ThreadPoolExecutor() as nhom:
        dang_cho = nhom.submit(gui, dich_vu)
        time.sleep(0.1)
        bat_dau = time.perf_counter()
        assert dich_vu.get("/health").status_code == 200
        assert time.perf_counter() - bat_dau < 0.3
        assert dang_cho.result().status_code == 200


def test_het_han_tong_thi_thoi_cho(dich_vu, llm, cau_hinh):
    cau_hinh.han_tong = 0.2  # giây
    llm.tre = 5  # LLM giả chỉ trả lời sau 5 giây
    llm.ket_qua = [json.dumps(NHAN)]
    bat_dau = time.perf_counter()
    assert gui(dich_vu).json()["nguon"] == "luat_du_phong"
    assert time.perf_counter() - bat_dau < 1


def test_log_khong_lo_khoa_va_noi_dung(dich_vu, llm, caplog):
    llm.ket_qua = [loi_http(openai.AuthenticationError, 401)]
    caplog.set_level("INFO", logger="phan_loai")
    gui(dich_vu)
    assert "bi_tu_choi_401" in caplog.text
    assert "khoa-bi-mat" not in caplog.text
    assert "lịch thi" not in caplog.text


@pytest.mark.parametrize(
    ("ket_qua", "cho_hong"),
    [
        ("Văn bản này là một thông báo.", "json_invalid"),
        (json.dumps(NHAN | {"loai_van_ban": "thư mời", "tom_tat": ""}), "loai_van_ban/literal_error,tom_tat/string_too_short"),
    ],
    ids=["khong-phai-json", "hai-truong-hong"],
)
def test_log_noi_ro_truong_nao_hong(dich_vu, llm, caplog, ket_qua, cho_hong):
    llm.ket_qua = [ket_qua]
    gui(dich_vu)
    assert f"llm=tra_loi_sai_dang loi={cho_hong}" in caplog.text
    assert "thư mời" not in caplog.text


def test_so_token_la_chu_thi_khong_ghi_vao_log(dich_vu, llm, caplog):
    caplog.set_level("INFO", logger="phan_loai")
    lua_chon = SimpleNamespace(message=SimpleNamespace(content=json.dumps(NHAN)), finish_reason="stop")
    llm.ket_qua = [SimpleNamespace(choices=[lua_chon], usage=SimpleNamespace(prompt_tokens=VAN_BAN, completion_tokens=9))]
    assert gui(dich_vu).json()["nguon"] == "llm"
    assert "token_vao=? token_ra=9" in caplog.text
    assert "lịch thi" not in caplog.text


def test_ly_do_dung_la_thi_khong_ghi_vao_log(dich_vu, llm, caplog):
    caplog.set_level("INFO", logger="phan_loai")
    lua_chon = SimpleNamespace(message=SimpleNamespace(content=json.dumps(NHAN)), finish_reason=VAN_BAN)
    llm.ket_qua = [SimpleNamespace(choices=[lua_chon], usage=None)]
    assert gui(dich_vu).json()["nguon"] == "llm"
    assert "ket_thuc=khac" in caplog.text
    assert "lịch thi" not in caplog.text


@pytest.mark.parametrize(("muc", "gui_di"), [("", openai.omit), ("minimal", "minimal")], ids=["de-trong", "minimal"])
def test_muc_suy_nghi_chi_gui_khi_co_dat(dich_vu, llm, cau_hinh, muc, gui_di):
    cau_hinh.muc_suy_nghi = muc
    llm.ket_qua = [json.dumps(NHAN)]
    gui(dich_vu)
    assert llm.tham_so["reasoning_effort"] == gui_di


def test_loi_la_van_co_ma_de_tra(dich_vu, llm):
    llm.ket_qua = [RuntimeError("lỗi chưa ai nghĩ tới")]
    tra_loi = gui(dich_vu)
    assert tra_loi.status_code == 500
    assert tra_loi.json()["ma_yeu_cau"] == tra_loi.headers["X-Request-ID"]


@pytest.mark.parametrize(
    ("sai", "noi_ro"),
    [
        ({"thoi_gian_cho": 60, "han_tong": 12}, "HAN_TONG"),
        ({"api_key": "   "}, "api_key"),
        ({"llm_base_url": "127.0.0.1:8900/v1"}, "llm_base_url"),
    ],
    ids=["hai-dong-ho", "khoa-trong", "dia-chi-thieu-http"],
)
def test_cau_hinh_sai_thi_khong_khoi_dong_va_khong_lo_khoa(sai, noi_ro):
    with pytest.raises(ValidationError) as loi:
        CauHinh(_env_file=None, **{"api_key": "khoa-bi-mat"} | sai)
    assert noi_ro in str(loi.value)
    assert "khoa-bi-mat" not in str(loi.value)
