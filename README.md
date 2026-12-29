# Phân loại văn bản mini

Dịch vụ nhỏ nhận một văn bản hành chính, nhờ mô hình ngôn ngữ lớn (LLM) xác định loại văn bản, phòng xử lý và mức khẩn, rồi trả về JSON.

Dự án dùng để học triển khai và vận hành. Trong đó có sẵn một nhà cung cấp LLM giả, các bản dịch vụ đang hỏng và một công cụ tự chấm, nên có thể dựng lại sự cố rồi sửa ngay trên máy cá nhân: không cần khóa API, không cần mạng, không tốn tiền.

Mã nguồn được viết từ đầu cho khóa học Triển khai và vận hành hệ thống AI của Trung tâm Đào tạo AI Chuyên sâu (CAAITE), Học viện Công nghệ Bưu chính Viễn thông. Ba mươi văn bản mẫu đều do người soạn khóa học viết ra; tên đơn vị, tên người và số liệu trong đó không có thật. Học liệu đi kèm là chương 3, ở Buổi 3 của khóa học trên courses.ptitai.org.

## Cài đặt

Cần Python 3.11 trở lên; xem bản đang có bằng `python --version` hoặc `python3 --version`. Tạo và kích hoạt môi trường ảo; WSL thì theo bản Ubuntu chạy trong đó:

| Máy | Cài trước nếu chưa có | Tạo | Kích hoạt |
|---|---|---|---|
| Ubuntu 24.04 | `sudo apt install python3-venv` | `python3 -m venv .venv` | `source .venv/bin/activate` |
| Ubuntu 22.04 | `sudo apt install python3.11-venv` | `python3.11 -m venv .venv` | `source .venv/bin/activate` |
| macOS | Python 3.11 trở lên | `python3 -m venv .venv` | `source .venv/bin/activate` |
| Windows, Git Bash | Python 3.11 trở lên | `python -m venv .venv` | `source .venv/Scripts/activate` |

Kích hoạt xong thì cài thư viện và tạo tập tin cấu hình:

```bash
pip install -r requirements.txt
cp .env.example .env
```

Muốn chạy cả kiểm thử thì cài `requirements-dev.txt` thay cho `requirements.txt` ngay từ đầu, khi máy còn mạng. Cài xong, phần thực hành chạy được khi không có mạng; chỉ trang `/docs` cần mạng để tải phần hiển thị.

Trên Windows, trong mỗi terminal Git Bash gõ thêm hai dòng sau. Dòng đầu để Python in đúng tiếng Việt; dòng sau để dùng `curl` của Windows, vì bản đi kèm Git Bash làm hỏng chữ có dấu gõ trên dòng lệnh.

```bash
export PYTHONUTF8=1
alias curl=/c/Windows/System32/curl.exe
```

Máy đi ra ngoài qua proxy của cơ quan thì lời gọi tới 127.0.0.1 cũng bị đưa qua proxy. Dấu hiệu: nhà cung cấp giả đang chạy mà log của dịch vụ ghi `llm=khong_ket_noi`, hoặc dịch vụ không khởi động vì `Using SOCKS proxy, but the 'socksio' package is not installed`. Khi thực hành với nhà cung cấp giả, gõ `export NO_PROXY='*' no_proxy='*'` trong mỗi terminal; khi gọi mô hình thật ở ngoài thì gõ `unset NO_PROXY no_proxy`. Phải khai cả hai cách viết, vì có máy đã đặt sẵn biến chữ thường và biến đó được ưu tiên.

Lệnh trong học liệu và trong tập tin này viết cho bash. Nếu dùng PowerShell thì đổi như sau:

| Việc | Git Bash | PowerShell |
|---|---|---|
| Kích hoạt môi trường ảo | `source .venv/Scripts/activate` | `.venv\Scripts\Activate.ps1` |
| In đúng tiếng Việt | `export PYTHONUTF8=1` | `$env:PYTHONUTF8 = 1` |
| Gọi HTTP | `curl …` | `curl.exe …` |
| Đặt biến cho một lệnh | `TIMEOUT_S=5 python cau_hinh.py` | `$env:TIMEOUT_S = 5; python cau_hinh.py; Remove-Item Env:TIMEOUT_S` |
| Lọc dòng | `grep qua_thoi_gian` | `Select-String qua_thoi_gian` |
| Không đi qua proxy | `export NO_PROXY='*' no_proxy='*'` | `$env:NO_PROXY = '*'` |

PowerShell báo không được phép chạy `Activate.ps1` thì chuyển sang Git Bash, không cần đổi thiết lập bảo mật của máy.

Các lệnh và đoạn mã của chương 3 nằm trong `lenh_va_ma_chuong_03.md`, xếp theo số mục. Nên chép từ tập tin đó, vì chữ chép từ PDF hay kèm dấu cách thừa làm hỏng lệnh nhiều dòng.

Các lệnh trong tập tin này đã chạy đúng trên Ubuntu 22.04, Ubuntu 24.04, Windows 11 và các bản Python từ 3.11 tới 3.14. Chưa thử trên macOS.

## Chạy thử

Mở hai cửa sổ dòng lệnh (terminal), cả hai đều đã kích hoạt `.venv`:

```bash
python cong_cu/nha_cung_cap_gia.py     # terminal thứ nhất: nhà cung cấp giả, cổng 8900
uvicorn app.main:app                   # terminal thứ hai: dịch vụ, cổng 8000
```

Trang thử nằm ở http://127.0.0.1:8000. Nội dung gửi vào phải ở dạng chữ, dài từ 20 đến 20.000 ký tự; với tập tin PDF hay Word thì lấy chữ ra trước. Kết quả nào cũng ghi nguồn (`llm` hoặc `luat_du_phong`) và đều cần người duyệt trước khi chuyển văn bản đi. Tài liệu của API ở http://127.0.0.1:8000/docs.

## Dựng lại sự cố

```bash
python cong_cu/nha_cung_cap_gia.py --su-co qua-tai     # terminal thứ nhất
uvicorn su_co.chuong_03.buoc_0:app                     # terminal thứ hai
```

Mở http://127.0.0.1:8000, dán nội dung `du_lieu_mau/yeu_cau.txt`, bấm Phân loại, rồi mở thêm một thẻ trình duyệt tới cùng địa chỉ. Thư mục `su_co/chuong_03` có năm bản của dịch vụ, từ bản hỏng `buoc_0` đến `buoc_4`; mỗi bản sửa thêm một chỗ. Bản hoàn chỉnh nằm trong `app`. Năm bản này không đọc `.env`: nếu đổi cổng của nhà cung cấp giả thì gõ `export LLM_BASE_URL=http://127.0.0.1:<cổng>/v1` trước khi chạy.

Với ba mươi văn bản mẫu, nhà cung cấp giả phát lại câu trả lời đã ghi của một LLM thật (Gemma 4 E2B, tháng 12/2026). Với văn bản khác, câu trả lời được tạo từ luật từ khóa.

Nhà cung cấp giả có chín sự cố. Lệnh `--ma 2417` chọn một sự cố theo mã mà không nói ra tên, `--dap-an 2417` cho biết đáp án.

## Tự chấm

Công cụ chấm tự bật nhà cung cấp giả và dịch vụ ở cổng 8901 và 8001, không đụng tới hai chương trình ở trên:

```bash
python cong_cu/cham_dich_vu.py su_co.chuong_03.buoc_0:app
python cong_cu/cham_dich_vu.py app.main:app
```

Công cụ chấm dùng cấu hình mặc định, không đọc `.env`, nên điểm của hai máy so được với nhau. Bản hỏng đạt 1 trên 6, bản hoàn chỉnh đạt 6 trên 6. Bản hỏng mất khoảng một phút rưỡi vì phép thử chờ đúng như người dùng đã phải chờ.

## Gọi mô hình thật

Dịch vụ dùng API tương thích OpenAI, nên chỉ cần đổi `API_KEY` và ba dòng sau trong `.env` (tên mô hình đúng vào tháng 12/2026):

| Nhà cung cấp | LLM_BASE_URL | MODEL_NAME | MUC_SUY_NGHI |
|---|---|---|---|
| Google Gemini | https://generativelanguage.googleapis.com/v1beta/openai/ | gemini-helium | minimal |
| Groq | https://api.groq.com/openai/v1 | openai/gpt-oss-20b | low |
| llama.cpp trên máy mình | http://127.0.0.1:8080/v1 | tên bất kỳ | để trống |

Nhiều mô hình mới suy nghĩ trước khi trả lời, nên chậm hơn và tốn token ra hơn. Để trống `MUC_SUY_NGHI` thì `gemini-helium` suy nghĩ ở mức cao, `openai/gpt-oss-20b` ở mức vừa; việc phân loại chỉ cần mức thấp nhất. Mỗi mô hình chỉ nhận một số mức, gửi mức khác thì nhà cung cấp trả mã 400.

Bản này đã chạy thử với nhà cung cấp giả và llama.cpp, chưa thử bằng khóa thật của Gemini hay Groq. Nếu log ghi `llm=bi_tu_choi_400` dù khóa đúng thì trong `app/llm.py`, xóa dòng `reasoning_effort` rồi tới dòng `response_format`, thử lại sau mỗi lần xóa: có thể nhà cung cấp không nhận một trong hai tham số. Bước kiểm tra câu trả lời vẫn chặn được JSON sai.

`API_KEY` là khóa lấy từ trang quản trị của nhà cung cấp; với llama.cpp chạy không đặt khóa thì điền chữ gì cũng được, nhưng không để trống. Khi đã trỏ ra ngoài, nội dung văn bản được gửi tới máy chủ của họ: chỉ dùng văn bản mẫu, không gửi văn bản thật của đơn vị.

Mô hình chạy bằng CPU có thể cần hơn 8 giây cho một văn bản. Khi đó tăng `THOI_GIAN_CHO` và `HAN_TONG` trong `.env`, ví dụ 30 và 45.

Bản này chưa kiểm tra bên gọi là ai và chưa giới hạn số lượt gọi, nên chỉ chạy ở 127.0.0.1. Trước khi chạy với `--host 0.0.0.0` và khóa thật, cần thêm khóa cho từng bên gọi và giới hạn tần suất theo mục 3.6.4 và 3.8.8 của học liệu; thiếu hai phần đó, ai vào được cổng 8000 cũng tiêu được tiền của khóa.

Đo tỉ lệ đúng trên bộ văn bản mẫu (dịch vụ phải đang chạy):

```bash
python cong_cu/do_chinh_xac.py
```

## Cấu hình

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| API_KEY | không có, bắt buộc | khóa của nhà cung cấp |
| LLM_BASE_URL | http://127.0.0.1:8900/v1 | địa chỉ API |
| MODEL_NAME | nha-cung-cap-gia | tên mô hình |
| MUC_SUY_NGHI | để trống | mức suy nghĩ của mô hình trước khi trả lời: minimal, low, medium, high hoặc xhigh; để trống thì không gửi đi |
| THOI_GIAN_CHO | 8 | số giây chờ tối đa cho mỗi bước mạng của một lần gọi, nhiều nhất 60; việc cần lâu hơn thì nên nhận trước, trả kết quả sau (mục 3.14.1 của học liệu) |
| SO_LAN_THU_LAI | 1 | số lần gọi lại khi lỗi tạm thời |
| HAN_TONG | 12 | số giây tối đa cho cả lượt, tính cả gọi lại và nghỉ; nhiều nhất 120 và không nhỏ hơn THOI_GIAN_CHO |
| DUNG_DU_PHONG | true | dùng luật từ khóa khi LLM không trả lời được |

## Cấu trúc

```text
app/            dịch vụ hoàn chỉnh
cong_cu/        nhà cung cấp giả, công cụ tự chấm, công cụ đo tỉ lệ đúng
su_co/          các bản dịch vụ đang hỏng, xếp theo chương của học liệu
du_lieu_mau/    30 văn bản mẫu và nhãn đúng
tests/          kiểm thử, chạy không cần mạng
web/            trang web để thử

lenh_va_ma_chuong_03.md    lệnh và đoạn mã của chương 3, để chép
dong_vai_chuong_03.md      phiếu vai cho phần đóng vai cuối chương 3
```

## Kiểm thử

```bash
pip install -r requirements-dev.txt
pytest
```

## Giấy phép

MIT, xem tập tin LICENSE.
