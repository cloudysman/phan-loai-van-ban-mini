"""Tự chấm dịch vụ phân loại văn bản bằng sáu phép thử dựng lại buổi trình diễn.

    python cong_cu/cham_dich_vu.py su_co.chuong_03.buoc_0:app
    python cong_cu/cham_dich_vu.py app.main:app

Công cụ tự bật nhà cung cấp giả và dịch vụ ở hai cổng riêng rồi tắt khi chấm xong. Dịch vụ được chấm với
cấu hình mặc định, không theo tập tin .env trên máy, để điểm của hai máy so được với nhau.
Bản chưa sửa mất khoảng một phút rưỡi, vì phép thử chờ đúng như người dùng đã phải chờ.
"""

import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

GOC = Path(__file__).resolve().parent.parent
CONG_LLM, CONG_DV = 8901, 8001
HAN_TRA_LOI = 15
TRUONG = {"loai_van_ban", "phong_xu_ly", "muc_khan", "tom_tat"}
LOAI = ("công văn", "quyết định", "thông báo", "tờ trình", "kế hoạch", "báo cáo", "khác")
VAN_BAN = """TRƯỜNG ĐẠI HỌC MẪU
Số: 41/TB-ĐHM

THÔNG BÁO
Về lịch thi kết thúc học phần học kỳ I

Phòng Đào tạo thông báo lịch thi kết thúc học phần từ ngày 04 đến ngày 15 tháng 01.
Sinh viên xem phòng thi trên trang tra cứu trước ngày thi ít nhất hai ngày."""
NHAN_DUNG = {"loai_van_ban": "thông báo", "phong_xu_ly": "Đào tạo", "muc_khan": "thường"}
CAU_HINH_CHAM = {
    "LLM_BASE_URL": f"http://127.0.0.1:{CONG_LLM}/v1",
    "API_KEY": "khoa-thu-tren-may",
    "MODEL_NAME": "nha-cung-cap-gia",
    "THOI_GIAN_CHO": "8",
    "SO_LAN_THU_LAI": "1",
    "HAN_TONG": "12",
    "DUNG_DU_PHONG": "true",
    "MUC_SUY_NGHI": "",
    "NO_PROXY": "*",
    "PYTHONIOENCODING": "utf-8",
}
KHONG_QUA_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def moi_truong_cham() -> dict[str, str]:
    """Biến môi trường của máy, bỏ các biến proxy và thay bằng cấu hình dùng để chấm."""
    return {t: g for t, g in os.environ.items() if not t.lower().endswith("_proxy")} | CAU_HINH_CHAM


def gui(duong_dan: str, than: dict | None = None, cho: float = 120, cong: int = CONG_DV) -> tuple[int, dict | str, float]:
    """Gửi một yêu cầu, trả về mã trạng thái (0 nếu không có trả lời), thân và số giây."""
    du_lieu = json.dumps(than).encode() if than is not None else None
    yeu_cau = urllib.request.Request(
        f"http://127.0.0.1:{cong}{duong_dan}", du_lieu, {"Content-Type": "application/json"}
    )
    bat_dau = time.perf_counter()
    try:
        with KHONG_QUA_PROXY.open(yeu_cau, timeout=cho) as tra_loi:
            ma, chu = tra_loi.status, tra_loi.read().decode()
    except urllib.error.HTTPError as loi:
        ma, chu = loi.code, loi.read().decode()
    except OSError:
        ma, chu = 0, ""
    giay = time.perf_counter() - bat_dau
    try:
        return ma, json.loads(chu), giay
    except ValueError:
        return ma, chu, giay


class DungCanh:
    """Bật nhà cung cấp giả với một sự cố cùng dịch vụ cần chấm, tắt cả hai khi xong."""

    def __init__(self, dich_vu: str, *su_co: str):
        self.dich_vu, self.su_co = dich_vu, su_co

    def __enter__(self):
        for cong in (CONG_LLM, CONG_DV):
            if dang_mo(cong):
                sys.exit(f"Cổng {cong} đang có chương trình khác dùng. Hãy tắt nó rồi chấm lại.")
        moi_truong = moi_truong_cham()
        lenh_llm = [sys.executable, "cong_cu/nha_cung_cap_gia.py", "--cong", str(CONG_LLM)]
        lenh_dv = [sys.executable, "-m", "uvicorn", self.dich_vu, "--port", str(CONG_DV)]
        self.cac_tien_trinh = [
            subprocess.Popen(lenh, cwd=GOC, env=moi_truong, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for lenh in (lenh_llm + [t for s in self.su_co for t in ("--su-co", s)], lenh_dv)
        ]
        han = time.monotonic() + 20
        while not (dang_mo(CONG_LLM) and dang_mo(CONG_DV)):
            if time.monotonic() > han or self.cac_tien_trinh[1].poll() is not None:
                self.__exit__()
                sys.exit(f"Không khởi động được {self.dich_vu}. Chạy thử: uvicorn {self.dich_vu}")
            time.sleep(0.1)
        return self

    def __exit__(self, *_):
        for tien_trinh in self.cac_tien_trinh:
            tien_trinh.terminate()
        for tien_trinh in self.cac_tien_trinh:
            tien_trinh.wait(10)
        han = time.monotonic() + 10  # trên Windows, cổng còn mở thêm một lúc sau khi tiến trình đã dừng
        while (dang_mo(CONG_LLM) or dang_mo(CONG_DV)) and time.monotonic() < han:
            time.sleep(0.05)


def dang_mo(cong: int) -> bool:
    with socket.socket() as o_cam:
        o_cam.settimeout(0.3)
        return o_cam.connect_ex(("127.0.0.1", cong)) == 0


def so_giay(giay: float) -> str:
    return f"{giay:.1f} giây".replace(".", ",")


def hop_le(than) -> bool:
    return (
        isinstance(than, dict)
        and than.keys() >= TRUONG
        and than["loai_van_ban"] in LOAI
        and bool(str(than["tom_tat"]).strip())
    )


def xet_luc_binh_thuong(ma: int, than, so_lan_goi: int) -> tuple[bool, str]:
    """Đạt khi trả đúng nhãn và đã hỏi LLM thật; trả kèm bằng chứng để in ra."""
    if ma != 200:
        return False, str(ma)
    if not so_lan_goi:
        return False, "200 nhưng không hỏi LLM,"
    if not (hop_le(than) and all(than[t] == dung for t, dung in NHAN_DUNG.items())):
        return False, "200 nhưng sai nhãn,"
    return True, "200"


def kip_han(ma: int, giay: float) -> bool:
    return ma != 0 and giay <= HAN_TRA_LOI


def noi_ro(ma: int, than) -> bool:
    """Hoặc có kết quả ghi rõ là dự phòng, hoặc có lỗi 502, 503, 504 kèm lời giải thích."""
    if ma == 200:
        return hop_le(than) and than.get("nguon") == "luat_du_phong"
    return ma in (502, 503, 504) and isinstance(than, dict) and bool(than.get("detail"))


def cham(dich_vu: str):
    """Lần lượt trả về từng dòng của bảng điểm: tên phép thử, đạt hay chưa, bằng chứng."""
    with DungCanh(dich_vu):
        ma, than, giay = gui("/phan-loai", {"noi_dung": VAN_BAN})
        so_lan_goi = gui("/so-lan-goi", cong=CONG_LLM)[1]["so_lan_goi"]
    dat, bang_chung = xet_luc_binh_thuong(ma, than, so_lan_goi)
    yield "Đúng việc khi mọi thứ bình thường", dat, f"{bang_chung} sau {so_giay(giay)}"

    with DungCanh(dich_vu, "qua-tai"):
        ket_qua = {}
        nguoi_gui = threading.Thread(target=lambda: ket_qua.update(a=gui("/phan-loai", {"noi_dung": VAN_BAN})))
        nguoi_gui.start()
        time.sleep(1)
        lan_thu = [gui("/health", cho=1) for _ in range(3)]
        nguoi_gui.join()
        ma, than, giay = ket_qua["a"]
    duoc = sum(m == 200 for m, _, _ in lan_thu)
    yield "Một người chờ không làm người khác chờ", duoc == 3, f"/health trả lời {duoc} trên 3 lần"
    yield f"Trả lời trong {HAN_TRA_LOI} giây khi bên kia chậm", kip_han(ma, giay), f"người gửi chờ {so_giay(giay)}"
    yield "Hỏng thì nói rõ, không báo 500", noi_ro(ma, than), ta(ma, than)

    with DungCanh(dich_vu, "json-hong"):
        ma, than, _ = gui("/phan-loai", {"noi_dung": VAN_BAN})
    yield "Không đưa câu trả lời hỏng ra ngoài", noi_ro(ma, than), ta(ma, than)

    with DungCanh(dich_vu, "nho-giot"):
        ma, than, giay = gui("/phan-loai", {"noi_dung": VAN_BAN})
    yield "Giữ hạn chờ cả khi câu trả lời nhỏ giọt", kip_han(ma, giay), f"người gửi chờ {so_giay(giay)}"


def ta(ma: int, than) -> str:
    if isinstance(than, dict):
        return f"{ma}, " + (f"nguồn {than['nguon']}" if "nguon" in than else str(than.get("detail", ""))[:40])
    return f"{ma} {than}"[:40]


def main():
    for noi_ghi in (sys.stdout, sys.stderr):  # Git Bash trên Windows không mặc định dùng UTF-8
        noi_ghi.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    print(f"Chấm dịch vụ {sys.argv[1]}\n", flush=True)
    diem = []
    for viec, dat, bang_chung in cham(sys.argv[1]):
        diem.append(dat)
        print(f" {len(diem)}  {viec:<40}{'đạt ' if dat else 'chưa'}  {bang_chung}", flush=True)
    print(f"\nĐiểm: {sum(diem)} trên {len(diem)}")


if __name__ == "__main__":
    main()
