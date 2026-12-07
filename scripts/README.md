# scripts/

Công cụ chạy tay, không phải phần của ứng dụng.

## `probe_meta.py` — F-5B-01

Đo thực tế Graph API trước khi code Module 5B, vì tài liệu của Meta tự mâu thuẫn
ở vài chỗ và chỉ đo mới biết đúng.

```bash
cp .env.example .env            # điền FB_APP_ID / FB_APP_SECRET / token
# Nạp biến môi trường rồi chạy (script chỉ đọc os.environ, không tự đọc .env):
set -a && . ./.env && set +a
python probe_meta.py
```

**Mặc định chỉ ĐỌC.** Hai thao tác có ghi lên Meta phải bật tường minh bằng
`ALLOW_WRITE=1` — để trống thì script không đụng gì vào tài khoản thật.

Kết quả của script này quyết định cách làm F-5B-02..08 (token source, System User,
claim BM). Chưa chạy nó thì phần Graph API vẫn là code chưa được đối chứng với
thực tế — xem cột tình trạng trong [`../docs/FEATURES.md`](../docs/FEATURES.md).
