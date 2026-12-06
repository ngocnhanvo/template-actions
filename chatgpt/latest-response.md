Hoàn tất đồng bộ các cải tiến dùng chung ESC/PSE về Template.

Đã sửa regression để kiểm cả `template-astro/master` và `template-astro/github`, đồng thời sửa Visual Builder Chromium contract để chạy cả hai nhánh. Regression đã phát hiện và giúp sửa dứt điểm phần port article image còn thiếu: bổ sung helper WordPress image proxy, nối đúng `WC_URL`, hydration skeleton load/error và loại toàn bộ test/mapping PSE-specific khỏi Template.

Kết quả kiểm thử: source regression PASS cho PHP, Astro master và Astro github; Visual Builder Chromium PASS cho master và github. PR #6 đã merge vào Production source với merge commit `f510e270393434ec694ca4eb2144d236a5ea34d6`. Sau merge đã fast-forward nhánh `github`; GitHub xác nhận `github` và `master` identical, cùng SHA, không còn diff.

Không kích hoạt build/deploy production vì chế độ code hiện tại là normal; merge source không phát sinh workflow deploy tự động.

Chế độ code: normal
Cổng ghi source: bypass
Trạng thái: DONE — hoàn tất
