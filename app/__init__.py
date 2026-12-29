"""Dịch vụ phân loại văn bản. Dùng `asyncio.timeout`, nên cần Python 3.11 trở lên."""

import sys

if sys.version_info < (3, 11):
    sys.exit(f"Cần Python 3.11 trở lên, máy đang dùng Python {sys.version.split()[0]}.")
