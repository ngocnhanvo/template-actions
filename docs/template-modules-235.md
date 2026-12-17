# Template · bộ kiểm thử và module dùng chung

Phạm vi: QA Visual Builder, AI biên tập trong WordPress, và quan sát build.
Không mang dữ liệu, key, tài khoản, branding, URL hoặc cách phát hành của ESC.vn
sang website được clone. Giữ phân tách giữa code/CI, WordPress staging và
production.

## 2 · Visual Builder

Kiểm thử chính sách tương tác và giao diện trên fixture cô lập. Các ca cần
chạy trên một bản WordPress staging được xác nhận trước khi nghiệm thu:

1. Chọn header/footer, ảnh và item; kiểm tra đúng Page, section, nguồn và field.
2. Lưu một thay đổi nhỏ trên fixture, đọc lại bằng nguồn độc lập, mở Preview
   và kiểm tra chỉ cell dự kiến đổi. Kiểm tra cả thao tác Hủy.
3. Đổi thứ tự: kiểm tra hai card, thứ tự sau refresh và version conflict;
   thử dữ liệu API chỉ đọc không được biến thành nguồn có thể ghi.
4. Thử desktop/mobile, chọn nhanh giữa hai nguồn và đảm bảo trạng thái tải
   không đưa panel cũ vào lựa chọn mới. Không ghi dữ liệu thực để lấy nonce
   hay sinh log build. Nếu tạo fixture staging, ghi ID và xác minh cleanup.

Fixture CI không phải bằng chứng WordPress đã lưu hay Preview staging đã đổi.

## 3 · AI biên tập WordPress (tùy chọn)

Mặc định không kích hoạt. Chỉ bật `TEMPLATE_EDITORIAL_AI_ENABLED` trong cấu
hình riêng của một instance đã được phê duyệt và QA. Không đặt key trong Git,
trình duyệt, bài viết, log, hay trong ngữ cảnh hội thoại. Xem [cấu hình và giới hạn của AI biên tập](https://github.com/ngocnhanvo/template-php/blob/master/docs/template-editorial-ai.md). Module AI biên tập
không thay thế Agent Chatbox khách hàng. Tài khoản WordPress, quyền và dữ liệu
của mỗi site độc lập. Kiểm tra cả trường hợp tắt tính năng: route, menu và
thao tác AI biên tập không được đăng ký.

- Chỉ thử với tài khoản Editor thử nghiệm và bài nháp/fixture riêng.
- Xác minh trước khi bật rằng chỉ admin cấu hình provider; người biên tập chỉ
  sửa được bài mà WordPress cho phép. Kiểm tra từ chối token hết hạn,
  khác tài khoản hoặc đã dùng, và không để attachment tạm nằm ở public URL.
- Những nghiệp vụ chưa có bằng chứng (như Publish, Trash, Page/ESC Table,
  MCP/OAuth nếu không được mang sang) phải nằm ngoài phạm vi. Không coi
  việc bật công tắc là quyền ghi hoặc quyền triển khai.

## 5 · Số liệu build và phụ thuộc Mini

Quan sát dữ liệu build đã có; thiếu dữ liệu phải báo không đủ mẫu. Không
dùng số liệu để kích hoạt build, chặn release hoặc thay đường phát hành.
Các khai báo Product/Post, nếu được mang sang, chỉ giúp chẩn đoán nguồn
phụ thuộc và không đủ để bỏ qua Full Build. Mini/SKIP, nếu có nghiên cứu về
sau, phải qua kiểm chứng đủ nguồn/route, phiên bản, activation/rollback và
sự kiện đồng thời trên staging riêng. Không bật Mini hoặc thay Full Build
trong phạm vi triển khai này. Xem [chẩn đoán và khai báo nguồn](https://github.com/ngocnhanvo/template-php/blob/master/docs/template-build-diagnostics.md).
Muốn dùng trên một website thật cần có gói PHP được duyệt chứa các module mới;
gói phát hành hiện tại không bị mở rộng trong thay đổi này. Gói QA được duyệt
phải có loader `wp-content/mu-plugins/template-editorial-ai.php` **và toàn bộ**
`wp-content/mu-plugins/template-editorial-ai/` trước khi bật AI; kiểm tra đủ
hai helper chẩn đoán theo tài liệu PHP. Không bật tính năng khi thiếu file.

## Handoff

Đọc cấu hình Template trước (mode/đích/nhánh/cổng ghi), kiểm tra Git HEAD,
sau đó dùng checkpoint `template-modules-235`. CI có thể chạy với fixture
và không cần đụng WordPress, provider hay production. Không tuyên bố live
PASS dựa trên source CI.
