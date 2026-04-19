# TÀI LIỆU HỆ THỐNG TTTN CHATBOT NỘI BỘ

---

## 1. TỔNG QUAN HỆ THỐNG

### 1.1 Mô tả
TTTN Chatbot Nội Bộ là hệ thống hỏi đáp thông minh sử dụng kỹ thuật RAG (Retrieval-Augmented Generation), cho phép nhân viên công ty tra cứu thông tin từ tài liệu nội bộ và danh mục sản phẩm thông qua giao diện chat tự nhiên bằng ngôn ngữ tiếng Việt.

### 1.2 Công nghệ sử dụng

| Thành phần | Công nghệ |
|---|---|
| Frontend | React 18, Vite, TailwindCSS, Zustand, Axios |
| Backend API | Node.js, Express.js, JWT Authentication |
| Cơ sở dữ liệu | MongoDB Atlas (NoSQL) |
| Vector Database | ChromaDB |
| Embedding Model | OpenAI text-embedding-3-small |
| Language Model | OpenAI GPT-3.5-turbo |
| Đọc tài liệu | pdf-parse, mammoth, xlsx |
| Authentication | JWT Access Token (15 phút) + Refresh Token (7 ngày) |

---

## 2. LUỒNG XỬ LÝ HỆ THỐNG

### 2.1 Luồng RAG Pipeline

```
╔══════════════════════════════════════════════════════════════╗
║                    LUỒNG INDEXING TÀI LIỆU                   ║
╠══════════════════════════════════════════════════════════════╣
║                                                              ║
║  Manager/Admin Upload File                                   ║
║         │                                                    ║
║         ▼                                                    ║
║  [Multer] Lưu file → uploads/knowledge/                      ║
║         │                                                    ║
║         ▼                                                    ║
║  [MongoDB] Tạo KnowledgeDocument {status: "pending"}         ║
║         │                                                    ║
║         ▼                                                    ║
║  [ragService.extractText()]                                  ║
║  PDF → pdf-parse | DOCX → mammoth | XLSX → xlsx              ║
║         │                                                    ║
║         ▼                                                    ║
║  [ragService.chunkText()]                                    ║
║  Chia nhỏ 800 ký tự, overlap 150 ký tự                       ║
║         │                                                    ║
║         ▼                                                    ║
║  [OpenAI] text-embedding-3-small                             ║
║  Chuyển mỗi chunk → vector 1536 chiều                        ║
║         │                                                    ║
║         ▼                                                    ║
║  [ChromaDB] Lưu vào collection theo phòng ban                ║
║  tttn_hr_docs | tttn_it_docs | tttn_sales_docs               ║
║         │                                                    ║
║         ▼                                                    ║
║  [MongoDB] Update status: "indexed", chunkCount: N           ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝

╔══════════════════════════════════════════════════════════════╗
║                    LUỒNG HỎI ĐÁP (RAG)                      ║
╠══════════════════════════════════════════════════════════════╣
║                                                              ║
║  Người dùng gửi câu hỏi                                      ║
║         │                                                    ║
║         ▼                                                    ║
║  [OpenAI] Embed câu hỏi → vector 1536 chiều                  ║
║         │                                                    ║
║         ▼                                                    ║
║  [ChromaDB] Tìm kiếm cosine similarity                       ║
║  → Top 5 chunks gần nhất (distance < 1.5)                    ║
║         │                                                    ║
║         ├─── Tìm trong collection phòng ban                  ║
║         └─── Tìm trong tttn_products (sản phẩm)              ║
║         │                                                    ║
║         ▼                                                    ║
║  [GPT-3.5-turbo] Sinh câu trả lời                            ║
║  System prompt: "CHỈ trả lời từ tài liệu nội bộ"             ║
║  Temperature: 0.1 (bám sát tài liệu)                         ║
║         │                                                    ║
║         ▼                                                    ║
║  Trả về: answer + sources (tên tài liệu nguồn)               ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
```

### 2.2 Luồng xác thực

```
Đăng nhập → POST /api/auth/login
     │
     ▼
Backend kiểm tra email + bcrypt.compare(password)
     │
     ▼
Tạo Access Token (JWT, 15 phút)
Tạo Refresh Token (JWT, 7 ngày)
Lưu Refresh Token vào User.refreshTokens[]
     │
     ▼
Frontend lưu vào sessionStorage (mỗi tab độc lập)
     │
     ▼
Mỗi request gửi kèm Authorization: Bearer {accessToken}
     │
     ├── Token hợp lệ → xử lý request
     │
     └── Token hết hạn (401 + TOKEN_EXPIRED)
              │
              ▼
         Axios interceptor tự gọi POST /api/auth/refresh
              │
              ▼
         Cấp Access Token mới, rotate Refresh Token
```

---

## 3. SƠ ĐỒ USE CASE

```
╔══════════════════════════════════════════════════════════════╗
║                    USE CASE DIAGRAM                          ║
╠══════════════════════════════════════════════════════════════╣
║                                                              ║
║  ┌─────────────┐      ┌──────────────────────────────┐      ║
║  │             │      │         HỆ THỐNG             │      ║
║  │   NHÂN VIÊN │──────┤ UC01: Đăng nhập / Đăng ký    │      ║
║  │  (Employee) │      │ UC02: Đổi mật khẩu           │      ║
║  │             │──────┤ UC03: Chat AI (phòng ban mình)│      ║
║  │             │──────┤ UC04: Xem tài liệu            │      ║
║  │             │──────┤ UC05: Upload tài liệu (chờ   │      ║
║  │             │      │       duyệt)                  │      ║
║  │             │──────┤ UC06: Xem sản phẩm            │      ║
║  └─────────────┘      └──────────────────────────────┘      ║
║                                                              ║
║  ┌─────────────┐      ┌──────────────────────────────┐      ║
║  │             │      │ UC01-UC06 (kế thừa)           │      ║
║  │   QUẢN LÝ   │──────┤ UC07: Duyệt/từ chối tài liệu │      ║
║  │  (Manager)  │──────┤ UC08: Upload tài liệu (ngay) │      ║
║  │             │──────┤ UC09: Quản lý người dùng      │      ║
║  │             │──────┤ UC10: Thêm/sửa sản phẩm       │      ║
║  │             │──────┤ UC11: Xem Dashboard           │      ║
║  │             │──────┤ UC12: Chat AI (phòng ban mình)│      ║
║  └─────────────┘      └──────────────────────────────┘      ║
║                                                              ║
║  ┌─────────────┐      ┌──────────────────────────────┐      ║
║  │   MASTER    │      │ UC01-UC12 (kế thừa)           │      ║
║  │    ADMIN    │──────┤ UC13: Chat toàn hệ thống      │      ║
║  │             │──────┤ UC14: Upload cho tất cả PB    │      ║
║  │             │──────┤ UC15: Cấu hình phòng ban      │      ║
║  │             │──────┤ UC16: Xem Audit Log           │      ║
║  │             │──────┤ UC17: Quản lý tất cả users    │      ║
║  └─────────────┘      └──────────────────────────────┘      ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
```

---

## 4. ERD (ENTITY RELATIONSHIP DIAGRAM)

```
╔══════════════════════════════════════════════════════════════╗
║                         ERD                                  ║
╠══════════════════════════════════════════════════════════════╣
║                                                              ║
║  ┌──────────────┐         ┌──────────────────┐              ║
║  │   DEPARTMENT │         │       USER        │              ║
║  ├──────────────┤         ├──────────────────┤              ║
║  │ _id (PK)     │◄────────│ _id (PK)          │              ║
║  │ name         │  N:1    │ name              │              ║
║  │ code         │         │ email (unique)    │              ║
║  │ description  │         │ password (hashed) │              ║
║  │ color        │         │ role              │              ║
║  │ welcomeMsg   │         │ department (FK)   │              ║
║  │ aiPrompt     │         │ isActive          │              ║
║  │ isActive     │         │ refreshTokens[]   │              ║
║  └──────────────┘         │ lastLogin         │              ║
║         │                 └──────────────────┘              ║
║         │                          │                         ║
║         │                          │ 1:N                     ║
║         │                          ▼                         ║
║         │                 ┌──────────────────┐              ║
║         │                 │   CHAT_SESSION   │              ║
║         │ 1:N             ├──────────────────┤              ║
║         └────────────────►│ _id (PK)         │              ║
║                           │ user (FK)        │              ║
║                           │ department (FK)  │              ║
║                           │ title            │              ║
║                           │ isGlobal         │              ║
║                           │ messages[]       │              ║
║                           │ totalTokens      │              ║
║                           │ rating           │              ║
║                           └──────────────────┘              ║
║                                                              ║
║  ┌──────────────────┐      ┌──────────────────┐             ║
║  │ KNOWLEDGE_DOC    │      │     PRODUCT       │             ║
║  ├──────────────────┤      ├──────────────────┤             ║
║  │ _id (PK)         │      │ _id (PK)          │             ║
║  │ name             │      │ name              │             ║
║  │ originalName     │      │ sku (unique)      │             ║
║  │ filePath         │      │ category          │             ║
║  │ fileType         │      │ brand             │             ║
║  │ fileSize         │      │ price             │             ║
║  │ department (FK)  │      │ stock             │             ║
║  │ uploadedBy (FK)  │      │ images[]          │             ║
║  │ approvalStatus   │      │ description       │             ║
║  │ approvedBy (FK)  │      │ isActive          │             ║
║  │ status (index)   │      │ createdBy (FK)    │             ║
║  │ chunkCount       │      └──────────────────┘             ║
║  │ chromaCollId     │                                        ║
║  │ tags[]           │      ┌──────────────────┐             ║
║  └──────────────────┘      │    AUDIT_LOG      │             ║
║                            ├──────────────────┤             ║
║  ┌──────────────────┐      │ _id (PK)          │             ║
║  │  NOTIFICATION    │      │ actor (FK)        │             ║
║  ├──────────────────┤      │ actorName         │             ║
║  │ _id (PK)         │      │ action            │             ║
║  │ recipient (FK)   │      │ targetType        │             ║
║  │ type             │      │ targetId          │             ║
║  │ title            │      │ details (JSON)    │             ║
║  │ message          │      │ ipAddress         │             ║
║  │ read             │      └──────────────────┘             ║
║  └──────────────────┘                                        ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
```

---

## 5. SƠ ĐỒ HOẠT ĐỘNG (ACTIVITY DIAGRAM)

### 5.1 Upload và Index tài liệu

```
[Người dùng] ──► Chọn file + điền thông tin
                        │
                        ▼
              Role = Employee ?
              ├── Có ──► Tạo doc {approvalStatus: "pending_approval"}
              │                │
              │                ▼
              │          Gửi thông báo cho Manager
              │                │
              │                ▼
              │          Manager xem xét
              │          ├── Duyệt ──► triggerIndex()
              │          └── Từ chối ──► Thông báo nhân viên
              │
              └── Không (Manager/Admin) ──► Tạo doc {approved}
                                                  │
                                                  ▼
                                          triggerIndex() [async]
                                                  │
                                          extractText() → chunkText()
                                                  │
                                          embedTexts() [OpenAI]
                                                  │
                                          ChromaDB.add()
                                                  │
                                          status = "indexed"
```

### 5.2 Chat AI với RAG

```
[Người dùng] ──► Gửi câu hỏi
                      │
                      ▼
            Lưu userMessage vào session
                      │
                      ▼
            Xác định phạm vi tìm kiếm:
            ├── Master Admin + isGlobal ──► retrieveAllChunks() (tất cả PB)
            └── Employee/Manager ──────────► retrieveChunks(departmentCode)
                      │
                      ▼
            Embed câu hỏi [OpenAI Embedding]
                      │
                      ▼
            ChromaDB cosine similarity search
            (filter: distance < 1.5)
                      │
                      ▼
            Lấy thêm relevant products từ tttn_products
                      │
                      ▼
            Merge: doc chunks + product chunks
                      │
                      ▼
            GPT-3.5-turbo với strict prompt:
            "Chỉ trả lời từ tài liệu nội bộ"
                      │
                      ▼
            Trả về answer + sources
                      │
                      ▼
            Lưu assistantMessage vào session
                      │
                      ▼
            Hiển thị câu trả lời + badge nguồn
```

---

## 6. SƠ ĐỒ TUẦN TỰ (SEQUENCE DIAGRAM)

### 6.1 Đăng nhập

```
User        Frontend        Backend         MongoDB
 │               │               │               │
 │──login form──►│               │               │
 │               │──POST /login─►│               │
 │               │               │──findOne─────►│
 │               │               │◄──user────────│
 │               │               │──comparePass  │
 │               │               │──generateJWT  │
 │               │               │──push Token──►│
 │               │◄──{token,user}│               │
 │               │──sessionStorage               │
 │◄──redirect───►│               │               │
```

### 6.2 Gửi tin nhắn Chat

```
User     Frontend    Backend    ChromaDB    OpenAI    MongoDB
 │           │           │           │          │          │
 │─message──►│           │           │          │          │
 │           │─POST msg─►│           │          │          │
 │           │           │─embed Q──────────────►          │
 │           │           │◄─vector───────────────          │
 │           │           │─query────►│          │          │
 │           │           │◄─chunks───│          │          │
 │           │           │─generate──────────────►         │
 │           │           │◄─answer───────────────          │
 │           │           │─save session──────────────────►  │
 │           │◄─response─│           │          │          │
 │◄─display──│           │           │          │          │
```

---

## 7. SƠ ĐỒ TRIỂN KHAI (DEPLOYMENT DIAGRAM)

```
╔══════════════════════════════════════════════════════════════╗
║                   DEPLOYMENT DIAGRAM                         ║
╠══════════════════════════════════════════════════════════════╣
║                                                              ║
║  ┌─────────────────┐                                        ║
║  │  TRÌNH DUYỆT    │                                        ║
║  │  (Client)       │                                        ║
║  │                 │                                        ║
║  │  React App      │                                        ║
║  │  sessionStorage │                                        ║
║  └────────┬────────┘                                        ║
║           │  HTTPS                                          ║
║           ▼                                                  ║
║  ┌─────────────────────────────────────────┐               ║
║  │            LOCAL / RAILWAY              │               ║
║  │                                         │               ║
║  │  ┌─────────────────┐                   │               ║
║  │  │  Express.js     │◄──── JWT Auth      │               ║
║  │  │  (port 5000)    │                   │               ║
║  │  │                 │──► ragService.js   │               ║
║  │  └────────┬────────┘         │          │               ║
║  │           │                  │          │               ║
║  │    ┌──────┼──────┐           │          │               ║
║  │    ▼      ▼      ▼           ▼          │               ║
║  │  MongoDB ChromaDB  OpenAI API           │               ║
║  │  Atlas  (Docker)  (External)            │               ║
║  │  (Cloud) port:8000                      │               ║
║  │                                         │               ║
║  └─────────────────────────────────────────┘               ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
```

---

## 8. MÔ TẢ CÁC MODULE

### 8.1 Module Authentication
- **Đăng nhập**: Email + password, trả về JWT
- **Đăng ký**: Tạo tài khoản role=employee, chọn phòng ban
- **Token refresh**: Tự động khi access token hết hạn
- **Session isolation**: Dùng `sessionStorage` — mỗi tab trình duyệt có session riêng

### 8.2 Module RAG (ragService.js)
| Hàm | Mô tả |
|---|---|
| `extractText()` | Trích xuất text từ PDF/DOCX/XLSX/TXT/CSV/MD |
| `chunkText()` | Chia text thành chunks 800 ký tự, overlap 150 |
| `embedTexts()` | Gọi OpenAI embedding API, batch 50 texts |
| `indexDocument()` | Pipeline đầy đủ: extract→chunk→embed→lưu ChromaDB |
| `retrieveChunks()` | Tìm chunks theo phòng ban, filter distance < 1.5 |
| `retrieveAllChunks()` | Tìm trong TẤT CẢ collections (master_admin) |
| `retrieveProducts()` | Tìm sản phẩm trong collection `tttn_products` |
| `generateAnswer()` | Gọi GPT với strict prompt, trả về answer + sources |
| `ragQuery()` | Orchestrate toàn bộ pipeline retrieve + generate |
| `indexProduct()` | Index sản phẩm vào ChromaDB khi thêm/sửa |

### 8.3 Module Knowledge (Tài liệu nội bộ)
- **Upload**: Tất cả roles được upload; Employee cần duyệt, Manager/Admin tự động index
- **Upload cho tất cả PB**: Master Admin có thể upload 1 file vào tất cả phòng ban cùng lúc
- **Approval flow**: `pending_approval` → Duyệt → `processing` → `indexed`
- **Reindex**: Xóa chunks cũ trong ChromaDB, index lại từ file gốc

### 8.4 Module Chat
- **Session**: Mỗi cuộc hội thoại gắn với 1 phòng ban
- **Global session**: Master Admin có thể tạo session `isGlobal=true`, RAG tìm trong tất cả phòng ban
- **History**: Giữ 10 messages gần nhất làm context cho GPT
- **Sources**: Hiển thị tên tài liệu/sản phẩm nguồn dưới mỗi câu trả lời

### 8.5 Module Products
- CRUD sản phẩm với upload ảnh (JPG/PNG/WEBP, max 5MB)
- **Auto-index**: Khi thêm/sửa sản phẩm → tự động index vào ChromaDB collection `tttn_products`
- Chatbot có thể trả lời câu hỏi về giá, tồn kho, thông số sản phẩm

---

## 9. PHÂN QUYỀN

| Chức năng | Employee | Manager | Master Admin |
|---|:---:|:---:|:---:|
| Đăng nhập/Đăng ký | ✅ | ✅ | ✅ |
| Chat AI (phòng ban mình) | ✅ | ✅ | ✅ |
| Chat toàn hệ thống | ❌ | ❌ | ✅ |
| Xem tài liệu (phòng ban mình) | ✅ | ✅ | ✅ |
| Upload tài liệu (chờ duyệt) | ✅ | ✅ | ✅ |
| Upload cho tất cả phòng ban | ❌ | ❌ | ✅ |
| Duyệt/từ chối tài liệu | ❌ | ✅ | ✅ |
| Xem sản phẩm | ✅ | ✅ | ✅ |
| Thêm/sửa sản phẩm | ❌ | ✅ | ✅ |
| Quản lý người dùng | ❌ | ✅ (phòng ban) | ✅ (tất cả) |
| Xem/sửa Master Admin | ❌ | ❌ | ✅ (chỉ chính mình) |
| Cấu hình phòng ban | ❌ | ❌ | ✅ |
| Dashboard & thống kê | ❌ | ✅ | ✅ |
| Audit Log | ❌ | ❌ | ✅ |

---

## 10. CẤU TRÚC DỮ LIỆU VECTOR (ChromaDB)

```
ChromaDB Collections:
├── tttn_hr_docs          ← Tài liệu phòng Nhân Sự
├── tttn_it_docs          ← Tài liệu phòng Công Nghệ Thông Tin
├── tttn_sales_docs       ← Tài liệu phòng Kinh Doanh
├── tttn_accounting_docs  ← Tài liệu phòng Kế Toán
└── tttn_products         ← Danh mục sản phẩm

Mỗi document trong collection:
{
  id: "{documentId}_chunk_{index}",
  embedding: [float × 1536],   ← vector 1536 chiều
  document: "nội dung chunk",
  metadata: {
    document_id: "...",
    document_name: "Chiến lược tiếp thị.docx",
    department_code: "SALES",
    chunk_index: 3
  }
}
```

---

## 11. API ENDPOINTS

### Authentication
```
POST /api/auth/login          → Đăng nhập
POST /api/auth/register       → Đăng ký
POST /api/auth/refresh        → Làm mới token
POST /api/auth/logout         → Đăng xuất
GET  /api/auth/me             → Thông tin user hiện tại
```

### Chat (RAG)
```
GET  /api/chat/sessions                    → Danh sách session
POST /api/chat/sessions                    → Tạo session mới
GET  /api/chat/sessions/:id               → Chi tiết + messages
POST /api/chat/sessions/:id/message       → Gửi tin nhắn → RAG
DELETE /api/chat/sessions/:id             → Xóa session
GET  /api/chat/sessions/:id/export        → Export .txt
POST /api/chat/sessions/:id/rating        → Đánh giá
```

### Knowledge
```
GET  /api/knowledge                       → Danh sách tài liệu
POST /api/knowledge/upload                → Upload file
POST /api/knowledge/:id/approve           → Duyệt tài liệu
POST /api/knowledge/:id/reject            → Từ chối tài liệu
DELETE /api/knowledge/:id                 → Xóa tài liệu
POST /api/knowledge/:id/reindex           → Index lại
```

### Products
```
GET  /api/products                        → Danh sách
POST /api/products                        → Tạo (+ tự index ChromaDB)
PUT  /api/products/:id                    → Sửa (+ re-index ChromaDB)
DELETE /api/products/:id                  → Xóa (+ xóa khỏi ChromaDB)
```
