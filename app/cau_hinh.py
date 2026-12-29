"""Cấu hình của dịch vụ, đọc từ biến môi trường và tập tin .env."""

from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class CauHinh(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        str_strip_whitespace=True,
        hide_input_in_errors=True,  # không có dòng này, thông báo lỗi cấu hình in kèm cả khóa API
    )

    llm_base_url: str = Field(default="http://127.0.0.1:8900/v1", pattern=r"^https?://[^\s/]")
    api_key: SecretStr = Field(min_length=1)
    model_name: str = "nha-cung-cap-gia"
    muc_suy_nghi: Literal["", "minimal", "low", "medium", "high", "xhigh"] = ""  # để trống thì không gửi
    thoi_gian_cho: float = Field(default=8, gt=0, le=60)  # giây, cho mỗi bước mạng của một lần gọi
    so_lan_thu_lai: int = Field(default=1, ge=0, le=5)
    han_tong: float = Field(default=12, gt=0, le=120)  # giây, cho cả lần gọi lại và thời gian nghỉ
    dung_du_phong: bool = True

    @model_validator(mode="after")
    def hai_dong_ho_phai_hop_nhau(self) -> "CauHinh":
        if self.thoi_gian_cho > self.han_tong:
            raise ValueError("THOI_GIAN_CHO không được lớn hơn HAN_TONG: hạn tổng sẽ cắt ngay lần gọi đầu")
        return self
