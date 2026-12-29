"""Nhà cung cấp LLM giả, nói cùng giao thức với API tương thích OpenAI.

Chạy trên máy mình để học và để dựng sự cố: không cần khóa thật, không cần mạng, không tốn tiền.
Với ba mươi văn bản mẫu, nó phát lại nguyên văn câu trả lời và số token của một LLM thật đã ghi trong
du_lieu_mau/bang_ghi.json. Với nội dung khác, câu trả lời được tạo tại chỗ và số token chỉ là ước lượng.

    python cong_cu/nha_cung_cap_gia.py                    trả lời bình thường
    python cong_cu/nha_cung_cap_gia.py --su-co qua-tai    chờ 20 giây rồi báo 503
    python cong_cu/nha_cung_cap_gia.py --ma 2417          sự cố bí mật ứng với mã 2417
    python cong_cu/nha_cung_cap_gia.py --dap-an 2417      xem mã 2417 là sự cố gì
"""

import argparse
import hashlib
import json
import os
import random
import sys
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

GOC = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(GOC))
from app.du_phong import phan_loai_theo_luat  # noqa: E402

SU_CO = {
    "cham": "trả lời đúng nhưng rất chậm",
    "qua-tai": "chờ lâu rồi báo 503",
    "chap-chon": "cứ hai yêu cầu thì một yêu cầu bị báo 503 ngay",
    "gioi-han": "mỗi phút chỉ nhận ba yêu cầu, vượt thì báo 429 kèm Retry-After",
    "sai-khoa": "từ chối mọi khóa API bằng mã 401",
    "json-hong": "báo 200 nhưng nội dung không phải JSON",
    "bi-cat": "báo 200 nhưng câu trả lời bị cắt giữa chừng, finish_reason là length",
    "nho-giot": "gửi câu trả lời từng mẩu nhỏ, mỗi giây một mẩu",
    "dut-ket-noi": "đóng kết nối khi mới gửi được một nửa",
}
DUONG_DI = ("cham", "chap-chon", "gioi-han", "nho-giot")  # hỏng trên đường đi
NOI_DUNG = ("bi-cat", "json-hong")  # tới nơi nhưng nội dung hỏng


class TrangThai:
    def __init__(self, su_co: set[str], tre: float):
        self.su_co, self.tre = su_co, tre
        self.khoa = threading.Lock()
        self.so_lan = 0
        self.gan_day: deque[float] = deque()
        tep = GOC / "du_lieu_mau" / "bang_ghi.json"
        self.bang_ghi = json.loads(tep.read_text(encoding="utf-8"))["cau_tra_loi"]

    def lan_moi(self) -> int:
        with self.khoa:
            self.so_lan += 1
            return self.so_lan

    def phai_cho(self) -> int:
        """Số giây phải chờ nếu đã quá ba yêu cầu trong một phút, 0 nếu còn được gọi."""
        with self.khoa:
            bay_gio = time.monotonic()
            while self.gan_day and bay_gio - self.gan_day[0] > 60:
                self.gan_day.popleft()
            if len(self.gan_day) >= 3:
                return max(1, round(60 - (bay_gio - self.gan_day[0])))
            self.gan_day.append(bay_gio)
            return 0


def dau_van_tay(noi_dung: str) -> str:
    return hashlib.sha256(" ".join(noi_dung.split()).encode()).hexdigest()[:16]


def tra_loi_mau(tin_nhan: list[dict], bang_ghi: dict) -> tuple[str, int, int]:
    """Nội dung câu trả lời, số token vào, số token ra."""
    cau_hoi = next((t["content"] for t in reversed(tin_nhan) if t.get("role") == "user"), "")
    if not any("loai_van_ban" in str(t.get("content")) for t in tin_nhan):
        noi_dung = f"Đây là câu trả lời giả cho: {cau_hoi[:80]}"
    elif da_ghi := bang_ghi.get(dau_van_tay(cau_hoi)):
        return da_ghi["noi_dung"], da_ghi["token_vao"], da_ghi["token_ra"]
    else:
        noi_dung = json.dumps(phan_loai_theo_luat(cau_hoi), ensure_ascii=False)
    return noi_dung, sum(len(str(t.get("content", ""))) for t in tin_nhan) // 3, len(noi_dung) // 3


class XuLy(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    trang_thai: TrangThai

    def do_GET(self):
        if self.path.rstrip("/") == "/v1/models":
            self.gui(200, {"object": "list", "data": [{"id": "nha-cung-cap-gia", "object": "model"}]})
        elif self.path == "/so-lan-goi":  # công cụ chấm hỏi để biết dịch vụ có gọi LLM thật không
            self.gui(200, {"so_lan_goi": self.trang_thai.so_lan})
        else:
            self.gui(404, loi("Not found", "not_found"))

    def do_POST(self):
        tt, bat_dau = self.trang_thai, time.monotonic()
        than = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        lan = tt.lan_moi()
        try:
            ma = self.tra_loi(tt, json.loads(than or b"{}"), lan)
        except (ValueError, TypeError, AttributeError):  # không phải JSON hoặc sai khuôn
            ma = self.gui(400, loi("Invalid request body", "invalid_request"))
        except (BrokenPipeError, ConnectionError):
            ma = "bên gọi đã ngắt"
        giay = f"{time.monotonic() - bat_dau:.1f}".replace(".", ",")
        print(f"[{time.strftime('%H:%M:%S')}] lần {lan}  {self.path}  {ma}  sau {giay} giây", flush=True)

    def tra_loi(self, tt: TrangThai, than: dict, lan: int) -> int | str:
        if self.path != "/v1/chat/completions":
            return self.gui(404, loi("Not found", "not_found"))
        kieu, _, khoa = self.headers.get("Authorization", "").partition(" ")
        if kieu != "Bearer" or not khoa.strip() or "sai-khoa" in tt.su_co:
            return self.gui(401, loi("Invalid API Key", "invalid_api_key"))
        if "gioi-han" in tt.su_co and (cho := tt.phai_cho()):
            return self.gui(429, loi("Rate limit reached", "rate_limit_exceeded"), {"Retry-After": str(cho)})
        if "chap-chon" in tt.su_co and lan % 2 == 1:
            return self.gui(503, loi("The model is overloaded", "overloaded"))
        time.sleep(tt.tre if tt.su_co & {"cham", "qua-tai"} else random.uniform(0.5, 1.2))
        if "qua-tai" in tt.su_co:
            return self.gui(503, loi("The model is overloaded", "overloaded"))

        (noi_dung, vao, ra), ly_do_dung = tra_loi_mau(than.get("messages", []), tt.bang_ghi), "stop"
        if "json-hong" in tt.su_co:
            noi_dung = "Văn bản này có vẻ là một thông báo, bạn nên chuyển cho phòng phù hợp nhé."
            ra = len(noi_dung) // 3
        if "bi-cat" in tt.su_co:
            noi_dung, ra, ly_do_dung = noi_dung[: len(noi_dung) // 2], ra // 2, "length"
        if than.get("stream"):
            return self.gui_tung_phan(than, noi_dung, ly_do_dung)
        goi = goi_tra_loi(than, noi_dung, ly_do_dung, vao, ra)
        if tt.su_co & {"nho-giot", "dut-ket-noi"}:
            return self.gui_kho_khan(goi, "dut-ket-noi" in tt.su_co)
        return self.gui(200, goi)

    def gui(self, ma: int, goi: dict, dau: dict | None = None) -> int:
        du_lieu = json.dumps(goi, ensure_ascii=False).encode()
        self.send_response(ma)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(du_lieu)))
        for ten, gia_tri in (dau or {}).items():
            self.send_header(ten, gia_tri)
        self.end_headers()
        self.wfile.write(du_lieu)
        return ma

    def gui_kho_khan(self, goi: dict, dut: bool) -> str:
        """Báo đủ độ dài rồi gửi nhỏ giọt, hoặc bỏ dở giữa chừng."""
        du_lieu = json.dumps(goi, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(du_lieu)))
        self.end_headers()
        if dut:
            self.wfile.write(du_lieu[: len(du_lieu) // 2])
            self.close_connection = True
            return "200 rồi đứt"
        so_mau = max(2, round(self.trang_thai.tre))
        co = -(-len(du_lieu) // so_mau)
        for i in range(0, len(du_lieu), co):
            self.wfile.write(du_lieu[i : i + co])
            self.wfile.flush()
            time.sleep(1)
        return "200 nhỏ giọt"

    def gui_tung_phan(self, than: dict, noi_dung: str, ly_do_dung: str) -> str:
        """Gửi từng chữ theo định dạng server-sent events."""
        su_co = self.trang_thai.su_co
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        cac_phan = [{"role": "assistant"}, *({"content": c + " "} for c in noi_dung.split(" ")), {}]
        for i, phan in enumerate(cac_phan):
            if "dut-ket-noi" in su_co and i > len(cac_phan) // 2:
                return "200 rồi đứt"
            manh = {
                "id": "gia-1",
                "object": "chat.completion.chunk",
                "created": int(time.time()),
                "model": than.get("model", ""),
                "choices": [{"index": 0, "delta": phan, "finish_reason": None if phan else ly_do_dung}],
            }
            self.wfile.write(f"data: {json.dumps(manh, ensure_ascii=False)}\n\n".encode())
            self.wfile.flush()
            time.sleep(1 if "nho-giot" in su_co else 0.15 if i else 0)
        self.wfile.write(b"data: [DONE]\n\n")
        return "200 từng phần"

    def log_message(self, *_):
        pass


class MayChu(ThreadingHTTPServer):
    # Windows cho hai chương trình cùng giữ một cổng nếu bật tùy chọn này; khi đó bản bật trước vẫn trả lời.
    allow_reuse_address = os.name != "nt"


def goi_tra_loi(than: dict, noi_dung: str, ly_do_dung: str, vao: int, ra: int) -> dict:
    return {
        "id": "gia-1",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": than.get("model", ""),
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": noi_dung},
                "finish_reason": ly_do_dung,
            }
        ],
        "usage": {"prompt_tokens": vao, "completion_tokens": ra, "total_tokens": vao + ra},
    }


def loi(thong_bao: str, ma: str) -> dict:
    return {"error": {"message": thong_bao, "type": "gia_lap", "code": ma}}


def su_co_theo_ma(ma: int) -> set[str]:
    """Một mã luôn ra cùng một sự cố; khoảng một phần ba số mã có hai sự cố chồng nhau."""
    rut = random.Random(ma).random  # dãy số của random() được Python giữ nguyên qua các phiên bản

    def chon(cac_ten) -> str:
        return cac_ten[int(rut() * len(cac_ten))]

    return {chon(DUONG_DI), chon(NOI_DUNG)} if rut() < 1 / 3 else {chon(sorted(SU_CO))}


def main():
    for noi_ghi in (sys.stdout, sys.stderr):  # Git Bash trên Windows không mặc định dùng UTF-8
        noi_ghi.reconfigure(encoding="utf-8")
    doc = argparse.ArgumentParser(description="Nhà cung cấp LLM giả để học và dựng sự cố.")
    doc.add_argument("--cong", type=int, default=8900)
    doc.add_argument("--su-co", choices=sorted(SU_CO), action="append", default=[])
    doc.add_argument("--tre", type=float, default=20, help="số giây chờ của sự cố chậm và quá tải")
    doc.add_argument("--ma", type=int, help="chọn sự cố bí mật theo mã")
    doc.add_argument("--dap-an", type=int, metavar="MA", help="xem sự cố của một mã rồi thoát")
    ts = doc.parse_args()
    if ts.dap_an is not None:
        for ten in sorted(su_co_theo_ma(ts.dap_an)):
            print(f"{ten}: {SU_CO[ten]}")
        return
    su_co = su_co_theo_ma(ts.ma) if ts.ma is not None else set(ts.su_co)
    XuLy.trang_thai = TrangThai(su_co, ts.tre)
    ten = f"mã {ts.ma}" if ts.ma is not None else ", ".join(sorted(su_co)) or "không có sự cố"
    try:
        may_chu = MayChu(("127.0.0.1", ts.cong), XuLy)
    except OSError:
        sys.exit(f"Cổng {ts.cong} đang có chương trình khác dùng, thường là bản bật trước. Tắt nó rồi chạy lại.")
    print(f"Nhà cung cấp giả chạy ở http://127.0.0.1:{ts.cong}/v1 ({ten})", flush=True)
    try:
        may_chu.serve_forever()
    except KeyboardInterrupt:
        print("Đã dừng.")


if __name__ == "__main__":
    main()
