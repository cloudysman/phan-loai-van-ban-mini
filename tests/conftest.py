"""Dịch vụ được kiểm thử với một client LLM giả ngay trong bộ nhớ: không mạng, không khóa."""

import asyncio
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import main
from app.cau_hinh import CauHinh

MAC_DINH = {ten: truong.default for ten, truong in CauHinh.model_fields.items() if ten != "api_key"}


class LLMGia:
    """Trả lần lượt các kết quả đã xếp sẵn: chuỗi là nội dung câu trả lời, ngoại lệ thì ném ra."""

    def __init__(self):
        self.ket_qua = []
        self.so_lan_goi = 0
        self.tham_so = {}  # của lần gọi gần nhất
        self.tre = 0.0
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._tao))

    async def _tao(self, **tham_so):
        self.so_lan_goi += 1
        self.tham_so = tham_so
        await asyncio.sleep(self.tre)
        ket_qua = self.ket_qua.pop(0)
        if isinstance(ket_qua, Exception):
            raise ket_qua
        if not isinstance(ket_qua, str):
            return ket_qua
        lua_chon = SimpleNamespace(message=SimpleNamespace(content=ket_qua), finish_reason="stop")
        return SimpleNamespace(choices=[lua_chon], usage=None)

    async def close(self):
        pass


@pytest.fixture
def llm(monkeypatch):
    gia = LLMGia()
    monkeypatch.setattr(main, "tao_client", lambda cau_hinh: gia)
    return gia


@pytest.fixture
def cau_hinh(monkeypatch):
    # Khai đủ mọi giá trị, để biến môi trường của máy đang chạy không làm đổi kết quả kiểm thử.
    ch = CauHinh(_env_file=None, **MAC_DINH | {"api_key": "khoa-bi-mat-trong-kiem-thu", "so_lan_thu_lai": 0})
    monkeypatch.setattr(main, "CauHinh", lambda: ch)
    return ch


@pytest.fixture
def dich_vu(llm, cau_hinh):
    with TestClient(main.app) as client:
        yield client
