# Product Brief — K-Shop (Luxury Watch E-Commerce)

## 1. Tóm tắt dự án (Executive Summary)

**K-Shop** là một ứng dụng web thương mại điện tử 3 trang, tập trung vào trải nghiệm duyệt và quản lý giỏ hàng cho các sản phẩm đồng hồ xa xỉ. Ứng dụng được xây dựng với kiến trúc tách biệt Frontend (Next.js + Tailwind CSS) và Backend (FastAPI + SQLModel + SQLite), hướng đến giao diện sang trọng với tông màu vàng gold trên nền tối, phù hợp với phân khúc sản phẩm cao cấp.

Phạm vi MVP: Trang chủ hiển thị danh sách sản phẩm, trang chi tiết sản phẩm, và trang giỏ hàng. Không bao gồm xác thực người dùng, thanh toán, lịch sử đơn hàng, hay tìm kiếm/lọc.

---

## 2. Vấn đề cần giải quyết (Problem Statement)

Dự án cần một **showcase e-commerce đơn giản** để trình diễn danh mục đồng hồ xa xỉ với trải nghiệm duyệt sản phẩm mượt mà và quản lý giỏ hàng cơ bản. Đây là nền tảng MVP/demo có thể mở rộng thêm tính năng thanh toán, xác thực, và quản lý đơn hàng trong tương lai.

Cụ thể:
- Cần một giao diện trưng bày sản phẩm cao cấp với thiết kế dark-theme sang trọng
- Người dùng cần có khả năng xem chi tiết từng sản phẩm (thông số kỹ thuật, hình ảnh nhiều góc, mô tả)
- Người dùng cần quản lý giỏ hàng (thêm, tăng/giảm số lượng, xóa sản phẩm)

---

## 3. Đối tượng người dùng & Personas

### Persona 1: Khách duyệt sản phẩm (Browser)
- **Mục tiêu:** Xem danh mục đồng hồ xa xỉ, tìm hiểu chi tiết từng sản phẩm
- **Hành vi:** Vào trang chủ → duyệt grid sản phẩm → click vào sản phẩm → xem thông số kỹ thuật, hình ảnh, giá
- **Thiết bị:** Desktop và mobile

### Persona 2: Khách mua hàng (Shopper)
- **Mục tiêu:** Chọn sản phẩm vào giỏ hàng, xem lại giỏ hàng trước khi mua
- **Hành vi:** Duyệt sản phẩm → "Add to Cart" → vào trang giỏ hàng → điều chỉnh số lượng → xem tổng tiền
- **Thiết bị:** Desktop và mobile

> **Lưu ý:** Vì không có xác thực, giỏ hàng được quản lý ở client-side (session/localStorage) hoặc qua API không cần đăng nhập.

---

## 4. Bối cảnh thị trường (Market Context)

- Đây là dự án **demo/portfolio/MVP**, không cạnh tranh trực tiếp với các nền tảng e-commerce lớn (Chrono24, Hodinkee Shop)
- Phù hợp làm **template khởi điểm** cho các cửa hàng đồng hồ xa xỉ muốn có mặt online
- Tech stack hiện đại (Next.js + FastAPI) cho phép mở rộng nhanh khi cần thêm tính năng production
- SQLite phù hợp cho demo/dev; dễ dàng migrate sang PostgreSQL khi cần production

---

## 5. Giá trị cốt lõi (Core Value Proposition)

**Trải nghiệm duyệt sản phẩm đồng hồ xa xỉ với giao diện sang trọng, tải nhanh, responsive trên mọi thiết bị** — đặt nền tảng kỹ thuật vững chắc để mở rộng thành hệ thống e-commerce hoàn chỉnh.

---

## 6. Yêu cầu cấp cao (High-Level Requirements)

### 6.1 Yêu cầu chức năng (Functional Requirements)

#### FR-01: Trang chủ — Danh sách sản phẩm
- Hiển thị hero banner giới thiệu bộ sưu tập (theo mockup: hình ảnh lớn với headline "TIMELESS PRECISION", nút "EXPLORE COLLECTION")
- Grid sản phẩm dạng 4 cột (desktop) / 2 cột (tablet) / 1 cột (mobile), mỗi card gồm:
  - Hình ảnh sản phẩm tỉ lệ 3:4 với hiệu ứng zoom khi hover
  - Tên sản phẩm (font serif)
  - Giá bán (hiển thị format USD)
  - Nút "QUICK VIEW" xuất hiện khi hover overlay
- Nút "VIEW ALL TIMEPIECES" ở cuối grid
- Header sticky với logo, navigation links, icon giỏ hàng (shopping_bag)

#### FR-02: Trang chi tiết sản phẩm
- Layout 2 cột: gallery ảnh (trái) + thông tin sản phẩm (phải)
- Gallery ảnh: 1 ảnh chính lớn (tỉ lệ 4:5) + 4 thumbnail grid bên dưới, click thumbnail để đổi ảnh chính
- Thông tin sản phẩm bao gồm:
  - Badge (ví dụ: "Limited Edition • 001/100")
  - Tên sản phẩm (font display, cỡ lớn)
  - Subtitle/tagline mô tả ngắn
  - Giá bán nổi bật (màu primary gold)
  - Mô tả chi tiết (paragraph text)
  - Bảng thông số kỹ thuật dạng grid 2 cột: Movement, Case Diameter, Material, Strap, Water Resistance, Power Reserve
  - Nút **"Add to Cart"** (primary, nổi bật) và nút "Inquire Now" (secondary)
  - Thông tin bảo hành & vận chuyển (Lifetime Warranty, Worldwide Delivery)
- Section "Uncompromising Craftsmanship" với 3 feature cards (icon + title + description)

#### FR-03: Trang giỏ hàng
- Danh sách sản phẩm trong giỏ, mỗi item gồm:
  - Hình ảnh thumbnail (128x128px)
  - Tên sản phẩm + mô tả ngắn
  - Nút xóa (icon delete)
  - Bộ điều chỉnh số lượng (+/- buttons với số lượng ở giữa)
  - Giá theo dòng sản phẩm
- Badge số lượng trên icon giỏ hàng ở header (ví dụ: "2")
- Panel **Order Summary** (sticky trên desktop), bao gồm:
  - Subtotal
  - Shipping (hiển thị "Complimentary")
  - Estimated Tax
  - **Total** (nổi bật, font lớn, màu primary)
  - Nút "Secure Checkout" (disabled/placeholder vì payment ngoài phạm vi)
- Link "Continue Shopping" quay lại trang chủ
- Thông tin "Authenticity Guaranteed" ở cuối summary

#### FR-04: Seed Data
- Tự động tạo dữ liệu mẫu khi khởi chạy lần đầu
- Tối thiểu 4 sản phẩm mẫu (theo mockup): The Sovereign Gold ($42,000), Midnight Chrono ($38,500), Imperial Tourbillon ($125,000), Heritage Skeleton ($55,000)
- Mỗi sản phẩm cần: tên, giá, mô tả, thông số kỹ thuật, URL hình ảnh (có thể dùng placeholder images)

#### FR-05: API Backend
- `GET /api/products` — danh sách tất cả sản phẩm
- `GET /api/products/{id}` — chi tiết 1 sản phẩm
- `POST /api/cart` — thêm sản phẩm vào giỏ
- `GET /api/cart` — lấy giỏ hàng hiện tại
- `PUT /api/cart/{item_id}` — cập nhật số lượng
- `DELETE /api/cart/{item_id}` — xóa sản phẩm khỏi giỏ

### 6.2 Yêu cầu phi chức năng (Non-Functional Requirements)

| ID | Yêu cầu | Tiêu chí |
|----|----------|----------|
| NFR-01 | Responsive | Layout hoạt động tốt trên mobile (≥375px), tablet (≥768px), desktop (≥1024px) |
| NFR-02 | Hiệu suất | Thời gian tải trang < 1 giây trên môi trường local dev |
| NFR-03 | Seed Data | Database tự động seed dữ liệu mẫu khi khởi chạy lần đầu |
| NFR-04 | Design System | Dark theme mặc định, bảng màu: primary (#eebd2b), background-dark (#1a160d / #221d10), soft-gold (#c9bb92), neutral-gold (#483f23) |
| NFR-05 | Typography | Font display: Noto Serif; Font body: Noto Sans |
| NFR-06 | Khả năng bảo trì | Tách biệt Frontend/Backend, API RESTful rõ ràng |

---

## 7. Ràng buộc & Giả định (Constraints & Assumptions)

### Ràng buộc
- **Tech stack cố định:** Next.js + Tailwind CSS (Frontend), FastAPI + SQLModel + SQLite (Backend)
- **Không có xác thực:** Giỏ hàng phải hoạt động mà không cần user login (session-based hoặc localStorage)
- **Không có thanh toán thực:** Nút "Secure Checkout" chỉ là placeholder
- **Không có search/filter:** Trang chủ hiển thị tất cả sản phẩm, không có tính năng tìm kiếm hay lọc
- **Không có order history:** Không lưu lịch sử đơn hàng
- **SQLite:** Chỉ phù hợp cho development/demo, không dùng cho production multi-user

### Giả định
- Dự án chạy trên môi trường local development
- Số lượng sản phẩm nhỏ (< 20 items), không cần pagination
- Hình ảnh sản phẩm được lưu dưới dạng URL (external hoặc static assets), không cần upload
- Giỏ hàng không cần persist qua server restart (có thể dùng in-memory hoặc SQLite)
- Đây là MVP, có thể mở rộng thêm tính năng sau

---

## 8. Chỉ số thành công (Success Metrics)

| Chỉ số | Mục tiêu | Cách đo |
|--------|----------|---------|
| Tải trang | < 1 giây trên local dev | Lighthouse / DevTools Network tab |
| Responsive | Không bị vỡ layout trên 3 breakpoint chính | Manual testing trên Chrome DevTools responsive mode |
| Seed data | 4+ sản phẩm mẫu sẵn sàng khi khởi chạy | Kiểm tra `GET /api/products` trả về ≥ 4 items |
| CRUD giỏ hàng | Thêm/sửa/xóa hoạt động đúng | Test thủ công: add → update quantity → delete → verify total |
| API response | Tất cả endpoint trả về đúng format JSON | Test với curl/Postman, status 200 cho happy path |
| Code quality | Frontend và Backend chạy độc lập, không lỗi | `npm run dev` và `uvicorn` chạy thành công không error |
