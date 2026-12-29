"""Phân loại bằng luật từ khóa, dùng khi không gọi được LLM.

Chỉ nhận ra cách viết đã khai trong các bảng dưới đây, bù lại chạy tại chỗ, không cần mạng
và cho kết quả ngay. Phần tóm tắt là đoạn đầu của văn bản.
"""

from textwrap import shorten

LOAI_CO_TEN = ("quyết định", "tờ trình", "kế hoạch", "báo cáo", "thông báo")
DAU_HIEU_CONG_VAN = ("v/v", "kính gửi")
PHONG = [
    ("Tài chính", ("kinh phí", "thanh toán", "học phí", "dự toán", "tạm ứng")),
    ("Khoa học công nghệ", ("đề tài", "nghiên cứu", "hội thảo khoa học", "sáng chế")),
    ("Công tác sinh viên", ("học bổng", "ký túc xá", "rèn luyện", "tình nguyện")),
    ("Đào tạo", ("lịch thi", "tuyển sinh", "chương trình đào tạo", "tốt nghiệp", "giảng dạy")),
]
MUC_KHAN = ("hỏa tốc", "thượng khẩn", "khẩn")


def phan_loai_theo_luat(noi_dung: str) -> dict:
    chu = noi_dung.lower()
    dong = [d.strip() for d in chu.splitlines() if d.strip()]
    return {
        "loai_van_ban": _tim_loai(dong),
        "phong_xu_ly": _tim(PHONG, chu, "Hành chính"),
        # Dấu mức khẩn đứng một mình một dòng; chữ "khẩn trương" trong câu không tính.
        "muc_khan": next((m for m in MUC_KHAN if m in dong), "thường"),
        "tom_tat": shorten(noi_dung, 160, placeholder="…"),
    }


def _tim_loai(dong: list[str]) -> str:
    # Tên loại đứng đầu một dòng riêng; công văn thì không ghi tên loại.
    for ten in LOAI_CO_TEN:
        if any(d == ten or d.startswith(ten + " về") for d in dong):
            return ten
    return "công văn" if any(d.startswith(DAU_HIEU_CONG_VAN) for d in dong) else "khác"


def _tim(bang, chu: str, mac_dinh: str) -> str:
    diem = {ten: sum(chu.count(tu) for tu in cac_tu) for ten, cac_tu in bang}
    ten = max(diem, key=diem.get)
    return ten if diem[ten] else mac_dinh
