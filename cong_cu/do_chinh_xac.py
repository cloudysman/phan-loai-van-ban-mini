"""Đo tỉ lệ đúng của dịch vụ đang chạy trên bộ văn bản mẫu.

    uvicorn app.main:app                     (terminal thứ nhất)
    python cong_cu/do_chinh_xac.py           (terminal thứ hai)
"""

import argparse
import csv
import json
import statistics
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

MAU = Path(__file__).resolve().parent.parent / "du_lieu_mau"
TRUONG = ("loai_van_ban", "phong_xu_ly", "muc_khan")


def phan_loai(dia_chi: str, noi_dung: str) -> tuple[dict, float]:
    yeu_cau = urllib.request.Request(
        f"{dia_chi.rstrip('/')}/phan-loai",
        json.dumps({"noi_dung": noi_dung}).encode(),
        {"Content-Type": "application/json"},
    )
    bat_dau = time.perf_counter()
    try:
        with urllib.request.urlopen(yeu_cau, timeout=150) as tra_loi:
            ket_qua = json.load(tra_loi)
    except urllib.error.HTTPError as loi:  # văn bản này không có kết quả, tính là nhầm rồi đo tiếp
        ket_qua = {"nguon": f"lỗi {loi.code}"}
    except OSError as loi:
        sys.exit(
            f"Không gọi được {dia_chi}: {loi}\n"
            "Mở một terminal khác, kích hoạt môi trường ảo rồi chạy: uvicorn app.main:app"
        )
    return ket_qua, time.perf_counter() - bat_dau


def main():
    doc = argparse.ArgumentParser(description="Đo tỉ lệ đúng trên bộ văn bản mẫu.")
    doc.add_argument("--dia-chi", default="http://127.0.0.1:8000")
    ts = doc.parse_args()
    for noi_ghi in (sys.stdout, sys.stderr):
        noi_ghi.reconfigure(encoding="utf-8")

    with open(MAU / "nhan.csv", encoding="utf-8-sig", newline="") as tep:
        cac_nhan = list(csv.DictReader(tep))
    dung, nham, nguon, giay = Counter(), [], Counter(), []
    for nhan in cac_nhan:
        noi_dung = (MAU / "van_ban" / f"{nhan['ma']}.txt").read_text(encoding="utf-8")
        ket_qua, mat = phan_loai(ts.dia_chi, noi_dung)
        nguon[ket_qua.get("nguon", "không rõ")] += 1
        giay.append(mat)
        for truong in TRUONG:
            tra_ve = ket_qua.get(truong, "không có kết quả")
            if tra_ve == nhan[truong]:
                dung[truong] += 1
            else:
                nham.append(f"{nhan['ma']}  {truong}: {tra_ve} (đúng là {nhan[truong]})")

    so = len(cac_nhan)
    print(f"Số văn bản: {so}. Nguồn kết quả: " + ", ".join(f"{t} {n}" for t, n in nguon.items()))
    for truong in TRUONG:
        print(f"{truong:<14} đúng {dung[truong]:>2} trên {so}  ({dung[truong] / so:.0%})")
    trung_vi, lau_nhat = (f"{g:.2f}".replace(".", ",") for g in (statistics.median(giay), max(giay)))
    print(f"Thời gian một văn bản: trung vị {trung_vi} giây, lâu nhất {lau_nhat} giây")
    print(f"\nCác chỗ nhầm ({len(nham)}):")
    print("\n".join(nham) or "không có")


if __name__ == "__main__":
    main()
