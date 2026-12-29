"""Công cụ đo tỉ lệ đúng phải nói rõ khi dịch vụ chưa bật hoặc đang trả lỗi."""

import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

CONG_CU = "cong_cu/do_chinh_xac.py"


def do(dia_chi):
    return subprocess.run(
        [sys.executable, CONG_CU, "--dia-chi", dia_chi], capture_output=True, text=True, encoding="utf-8", timeout=60
    )


def test_dich_vu_chua_bat_thi_chi_cach_bat():
    ket_qua = do("http://127.0.0.1:1")
    assert ket_qua.returncode == 1
    assert "uvicorn app.main:app" in ket_qua.stderr
    assert "Traceback" not in ket_qua.stderr


def do_voi(ma: int, than: bytes, duoi=""):
    """Đo một dịch vụ giả lúc nào cũng trả về cùng một mã và một thân ở /phan-loai."""

    class LuonNhuVay(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            self.send_response(ma if self.path == "/phan-loai" else 404)
            self.send_header("Content-Length", str(len(than)))
            self.end_headers()
            self.wfile.write(than)

        def log_message(self, *_):
            pass

    with HTTPServer(("127.0.0.1", 0), LuonNhuVay) as may_chu:
        threading.Thread(target=may_chu.serve_forever, daemon=True).start()
        ket_qua = do(f"http://127.0.0.1:{may_chu.server_port}{duoi}")
        may_chu.shutdown()
    assert ket_qua.returncode == 0, ket_qua.stderr
    return ket_qua.stdout


def test_dich_vu_bao_loi_thi_van_do_het():
    ra = do_voi(504, b"")
    assert "lỗi 504 30" in ra
    assert "đúng  0 trên 30" in ra


def test_ban_khong_ghi_nguon_va_dia_chi_co_dau_gach_cuoi():
    ra = do_voi(200, json.dumps({"muc_khan": "thường"}).encode(), duoi="/")
    assert "không rõ 30" in ra
    assert "muc_khan       đúng 24 trên 30" in ra
