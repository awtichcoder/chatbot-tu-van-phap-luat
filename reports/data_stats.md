# Thống kê dữ liệu (Giai đoạn 1)

## 1. Kho luật `undertheseanlp/UTS_VLC` split `2026`

- Số văn bản: **307** — dùng: 305 — loại qua config: 2
- Số điều: **19,880** — số chunk (khoản): **71,276** — chunk không có khoản: 3.9%
- Kiểm tra toàn vẹn: không có văn bản trùng nội dung; Luật Dân số 113/2025/QH15: 1 bản; 13 tiêu đề đã sửa, 12 luật mang tiêu đề cũ đang thiếu

### Văn bản bổ sung/thay thế từ nguồn khác

Thứ tự nguồn đã thử: UTS_VLC split 2021 → 2023 → `tmquan/thuvienphapluat-vn-vbpl`. Điều kiện đạt (build kiểm tra lại mỗi lần): có số hiệu trong nội dung, đủ Điều 1..N liên tục, đủ số chương, Điều 1 đúng tiêu đề.

| id | title | source | n_articles | n_chunks | effective_date |
|---|---|---|---|---|---|
| 45/2019/QH14 | Bộ luật Lao động | undertheseanlp/UTS_VLC:2021/bo-luat-lao-dong | 220.0 | 677.0 | 2021-01-01 |
| 38/2019/QH14 | Luật Quản lý thuế | undertheseanlp/UTS_VLC:2021/luat-quan-ly-thue | 152.0 | 608.0 | 2020-07-01 |
| 54/2019/QH14 | Luật Chứng khoán | undertheseanlp/UTS_VLC:2021/luat-chung-khoan | 135.0 | 520.0 | 2021-01-01 |
| 64/2006/QH11 | Luật Phòng, chống HIV/AIDS | undertheseanlp/UTS_VLC:2021/luat-phong-chong-nhiem-virus-gay-ra-hoi-chung-suy-giam-mien-dich-mac-phai-o-nguoi-hiv-aids | 50.0 | 170.0 | 2007-01-01 |
| 46/2019/QH14 | Luật Thư viện | undertheseanlp/UTS_VLC:2023/Luat-Thu-vien-2019-398157 | 52.0 | 196.0 | 2020-07-01 |
| 20/2017/QH14 | Luật Quản lý nợ công | undertheseanlp/UTS_VLC:2023/Luat-Quan-ly-no-cong-337165 | 63.0 | 246.0 | 2018-07-01 |
| 113/2025/QH15 | Luật Dân số | undertheseanlp/UTS_VLC:2026/64/2006/QH11 | 30.0 | 122.0 | 2026-07-01 |

### Tiêu đề sai đã sửa (title_overrides)

Số hiệu khớp nội dung nhưng tiêu đề trong dataset là tên luật khác. Tiêu đề mới lấy từ câu "Quốc hội ban hành ..." trong chính văn bản (build kiểm tra lại). Cột cuối: luật mang tiêu đề cũ đã có bản đúng trong kho chưa.

| id | tiêu đề cũ (sai) | tiêu đề mới (từ thân văn bản) | luật mang tiêu đề cũ trong kho |
|---|---|---|---|
| 35/2018/QH14 | Luật Đơn vị hành chính - kinh tế đặc biệt | Luật sửa đổi, bổ sung một số điều có liên quan đến quy hoạch của Luật Giao thông đường bộ | THIẾU — kho không có văn bản nào tên này |
| 52/2024/QH15 | Luật Nhà ở xã hội | Luật sửa đổi, bổ sung một số điều của Luật Sĩ quan Quân đội nhân dân Việt Nam | THIẾU — kho không có văn bản nào tên này |
| 57/2024/QH15 | Luật Thuế thu nhập doanh nghiệp (sửa đổi) | Luật sửa đổi, bổ sung một số điều của Luật Quy hoạch | đã có: 14/2008/QH12 (2008), 67/2025/QH15 (2025) |
| 64/2025/QH15 | Luật Hàng hải (sửa đổi) | Luật Ban hành văn bản quy phạm pháp luật | THIẾU bản sửa đổi 2025 — kho chỉ có: 95/2015/QH13 (2015) |
| 66/2025/QH15 | Luật Kiểm toán nhà nước (sửa đổi) | Luật Thuế tiêu thụ đặc biệt | THIẾU bản sửa đổi 2025 — kho chỉ có: 81/2015/QH13 (2015) |
| 72/2025/QH15 | Luật Lưu trữ (sửa đổi) | Luật Tổ chức chính quyền địa phương | THIẾU bản sửa đổi 2025 — kho chỉ có: 33/2024/QH15 (2024) |
| 83/2025/QH15 | Luật Người cao tuổi (sửa đổi) | Luật sửa đổi, bổ sung một số điều của Luật Bầu cử đại biểu Quốc hội và đại biểu Hội đồng nhân dân | THIẾU bản sửa đổi 2025 — kho chỉ có: 39/2009/QH12 (2009) |
| 73/2025/QH15 | Luật Nhập cảnh, xuất cảnh, quá cảnh của người nước ngoài (sửa đổi) | Luật Nhà giáo | THIẾU — kho không có văn bản nào tên này |
| 85/2025/QH15 | Luật Phòng, chống bạo lực gia đình (sửa đổi) | Luật sửa đổi, bổ sung một số điều của Bộ luật Tố tụng dân sự | THIẾU bản sửa đổi 2025 — kho chỉ có: 13/2022/QH15 (2022) |
| 68/2025/QH15 | Luật Thể dục, thể thao (sửa đổi) | Luật Quản lý và đầu tư vốn nhà nước tại doanh nghiệp | THIẾU bản sửa đổi 2025 — kho chỉ có: 77/2006/QH11 (2006) |
| 67/2025/QH15 | Luật Thống kê (sửa đổi) | Luật Thuế thu nhập doanh nghiệp | THIẾU bản sửa đổi 2025 — kho chỉ có: 89/2015/QH13 (2015) |
| 81/2025/QH15 | Luật Trẻ em (sửa đổi) | Luật sửa đổi, bổ sung một số điều của Luật Tổ chức Tòa án nhân dân | THIẾU bản sửa đổi 2025 — kho chỉ có: 102/2016/QH13 (2016) |
| 76/2025/QH15 | Luật Trợ giúp pháp lý (sửa đổi) | Luật sửa đổi, bổ sung một số điều của Luật Doanh nghiệp | THIẾU bản sửa đổi 2025 — kho chỉ có: 11/2017/QH14 (2017) |

### Văn bản bị loại vì chưa tìm được bản đúng

| id | title | reason |
|---|---|---|
| 67/2020/QH14 | Luật Thừa phát lại | số hiệu trong thân: 113/2025/QH15; nội dung trùng với: 21/2023/QH15, 113/2025/QH15 |
| 21/2023/QH15 | Luật Phòng bệnh | số hiệu trong thân: 113/2025/QH15; nội dung trùng với: 67/2020/QH14, 113/2025/QH15 |

### Kiểm tra số hiệu / tiêu đề so với nội dung

So số hiệu và tên ở tiêu đề/metadata với ~2.000 ký tự đầu của phần thân văn bản (bỏ khối metadata `**Số hiệu:**`). Tiêu chí: số hiệu tự khai (`Luật số:`, `Số:`) khác id; không thấy cả số hiệu lẫn tên luật; tiêu đề khác tên luật trong câu "ban hành"; nội dung trùng hệt văn bản khác đang dùng. (Kiểm tra sau khi đã áp dụng bổ sung và sửa tiêu đề.)

Kết quả: **305 khớp**, **2 không khớp**.

| id | title | body_says | reason | loai_qua_config |
|---|---|---|---|---|
| 67/2020/QH14 | Luật Thừa phát lại | Luật Dân số | số hiệu trong thân: 113/2025/QH15; nội dung trùng với: 21/2023/QH15, 113/2025/QH15 | có |
| 21/2023/QH15 | Luật Phòng bệnh | Luật Dân số | số hiệu trong thân: 113/2025/QH15; nội dung trùng với: 67/2020/QH14, 113/2025/QH15 | có |

### Theo loại văn bản

| type | count |
|---|---|
| law | 300 |
| code | 6 |
| constitution | 1 |

### Theo năm ban hành

| năm | count |
|---|---|
| 1999 | 2 |
| 2000 | 1 |
| 2003 | 1 |
| 2004 | 1 |
| 2005 | 4 |
| 2006 | 11 |
| 2007 | 5 |
| 2008 | 10 |
| 2009 | 6 |
| 2010 | 13 |
| 2011 | 5 |
| 2012 | 14 |
| 2013 | 11 |
| 2014 | 15 |
| 2015 | 23 |
| 2016 | 8 |
| 2017 | 15 |
| 2018 | 16 |
| 2019 | 15 |
| 2020 | 15 |
| 2021 | 3 |
| 2022 | 11 |
| 2023 | 16 |
| 2024 | 29 |
| 2025 | 56 |
| 2026 | 1 |

### Độ dài chunk (ký tự)

| thống kê | ký tự |
|---|---|
| p5 | 53 |
| p25 | 127 |
| p50 | 211 |
| p75 | 367 |
| p95 | 911 |
| p99 | 1800 |
| mean | 321 |
| max | 38525 |

### Văn bản tách được < 90% số điều (80)

Phần lớn là luật sửa đổi (các điều nằm trong phần trích dẫn) hoặc văn bản bị mất chữ trong dataset.

| id | title | max_article_in_text | n_articles |
|---|---|---|---|
| 20/2012/QH13 | Luật Luật sư | 92 | 2.0 |
| 35/2018/QH14 | Luật sửa đổi, bổ sung một số điều có liên quan đến quy hoạch của Luật Giao thông đường bộ | 121 | 48.0 |
| 67/2020/QH14 | Luật Thừa phát lại | 30 | nan |
| 13/2022/QH15 | Luật Phòng, chống bạo lực gia đình | 135 | 56.0 |
| 21/2023/QH15 | Luật Phòng bệnh | 30 | nan |
| 52/2024/QH15 | Luật sửa đổi, bổ sung một số điều của Luật Sĩ quan Quân đội nhân dân Việt Nam | 38 | 3.0 |
| 46/2014/QH13 | Luật sửa đổi Luật Bảo hiểm y tế | 49 | 14.0 |
| 57/2024/QH15 | Luật sửa đổi, bổ sung một số điều của Luật Quy hoạch | 86 | 6.0 |
| 69/2025/QH15 | Luật Hóa chất | 48 | 17.0 |
| 77/2025/QH15 | Luật Luật sư (sửa đổi) | 43 | 3.0 |
| 83/2025/QH15 | Luật sửa đổi, bổ sung một số điều của Luật Bầu cử đại biểu Quốc hội và đại biểu Hội đồng nhân dân | 66 | 3.0 |
| 85/2025/QH15 | Luật sửa đổi, bổ sung một số điều của Bộ luật Tố tụng dân sự | 435 | 6.0 |
| 98/2025/QH15 | Luật sửa đổi 11 Luật về quân sự, quốc phòng | 47 | 25.0 |
| 81/2025/QH15 | Luật sửa đổi, bổ sung một số điều của Luật Tổ chức Tòa án nhân dân | 170 | 10.0 |
| 76/2025/QH15 | Luật sửa đổi, bổ sung một số điều của Luật Doanh nghiệp | 25 | 3.0 |
| 01/2007/QH12 | Luật Sửa đổi, bổ sung một số điều của Luật phòng,chống tham nhũng | 74 | 1.0 |
| 02/2021/QH15 | Luật sửa đổi, bổ sung một số điều của Bộ luật Tố tụng hình sự | 44 | 2.0 |
| 03/2022/QH15 | Luật sửa đổi, bổ sung một số điều của Luật Đầu tư công, Luật Đầu tư theo phương thức đối tác công tư, Luật Đầu tư, Luật Nhà ở, Luật Đấu thầu, Luật Điện lực, Luật Doanh nghiệp, Luật Thuế tiêu thụ đặc biệt và Luật Thi hành án dân sự. | 57 | 11.0 |
| 07/2022/QH15 | Luật Sửa đổi, bổ sung một số điều của Luật Sở hữu trí tuệ | 214 | 26.0 |
| 09/2022/QH15 | Luật sửa đổi, bổ sung một số điều của Luật Tần số vô tuyến điện | 31 | 6.0 |
| 11/2008/QH12 | Luật Hoạt động chữ thập đỏ | 39 | 34.0 |
| 119/2025/QH15 | LUẬT
SỬA ĐỔI, BỔ SUNG MỘT SỐ ĐIỀU CỦA LUẬT CÔNG NGHIỆP 
QUỐC PHÒNG, AN NINH VÀ ĐỘNG VIÊN CÔNG NGHIỆP | 45 | 6.0 |
| 12/2017/QH14 | Luật Sửa đổi, bổ sung một số điều của Bộ luật Hình sự số 100/2015/QH13 | 391 | 3.0 |
| 123/2025/QH15 | Luật sửa đổi, bổ sung một số điều của Luật Giáo dục số 43/2019/QH14. | 110 | 3.0 |
| 131/2025/QH15 | Luật sửa đổi, bổ sung một số điều của Luật Sở hữu trí tuệ | 198 | 3.0 |
| 137/2025/QH15 | Luật sửa đổi, bổ sung một số điều của Luật Điều ước quốc tế | 73 | 3.0 |
| 139/2025/QH15 | Luật sửa đổi, bổ sung một số điều của Luật Kinh doanh bảo hiểm | 154 | 3.0 |
| 144/2025/QH15 | Luật sửa đổi, bổ sung một số điều của Luật Quy hoạch đô thị và nông thôn | 30 | 4.0 |
| 146/2025/QH15 | Luật Sửa đổi, bổ sung một số điều của 15 luật trong lĩnh vực nông nghiệp và môi trường | 160 | 17.0 |
| 147/2025/QH15 | Luật Sửa đổi, bổ sung một số điều của Luật Địa chất và khoáng sản | 85 | 8.0 |
| 15/2008/QH12 | Luật Trưng mua, trưng dụng tài sản | 55 | 42.0 |
| 16/2008/QH12 | Luật Sửa đổi, bổ sung một số điều của Luật Phòng, chống ma túy | 42 | 2.0 |
| 17/1999/QH10 | Luật Sửa đổi, bổ sung một số điều của Luật thuế chuyển quyền sử dụng đất | 4 | 2.0 |
| 19/2008/QH12 | Luật Sửa đổi, bổ sung một số điều của Luật Sĩ quan quân đội nhân dân Việt Nam | 44 | 2.0 |
| 19/2017/QH14 | Luật sửa đổi, bổ sung một số điều của Luật Cơ quan đại diện nước Cộng hòa xã hội chủ nghĩa Việt Nam ở nước ngoài. | 34 | 2.0 |
| 21/2012/QH13 | Luật Sửa đổi, bổ sung một số điều của Luật Quản lý thuế | 110 | 2.0 |
| 23/2023/QH15 | Luật Sửa đổi, bổ sung một số điều của Luật Xuất cảnh, nhập cảnh của công dân Việt Nam và Luật Nhập cảnh, xuất cảnh, quá cảnh, cư trú của người nước ngoài tại Việt Nam | 45 | 3.0 |
| 26/2012/QH13 | Luật Sửa đổi, bổ sung một số Điều của Luật Thuế thu nhập cá nhân | 24 | 1.0 |
| 26/2018/QH14 | Luật Sửa đổi, bổ sung một số điều của Luật Thể dục, thể thao | 67 | 3.0 |
| 27/2012/QH13 | Luật Sửa đổi, bổ sung một số điều của Luật Phòng, chống tham nhũng | 77 | 2.0 |
| 28/2018/QH14 | Luật sửa đổi, bổ sung một số điều của 11 luật có liên quan đến quy hoạch | 57 | 12.0 |
| 32/2009/QH12 | Luật Sửa đổi, bổ sung một số điều của Luật Di sản văn hóa | 65 | 4.0 |
| 32/2013/QH13 | Luật Sửa đổi, bổ sung một số điều của Luật Thuế thu nhập doanh nghiệp | 18 | 2.0 |
| 34/2018/QH14 | Luật sửa đổi, bổ sung một số điều của Luật Giáo dục đại học | 69 | 3.0 |
| 36/2009/QH12 | Luật Sửa đổi, bổ sung một số điều của Luật Sở hữu trí tuệ | 220 | 3.0 |
| 36/2013/QH13 | Luật Sửa đổi, bổ sung một số điều của Luật Cư trú | 20 | 2.0 |
| 37/2024/QH15 | Luật Sửa đổi, bổ sung một số điều của Luật Đấu giá tài sản | 73 | 5.0 |
| 40/2024/QH15 | Luật Sửa đổi, bổ sung một số điều của Luật Cảnh vệ | 20 | 2.0 |
| 42/2019/QH14 | Luật sửa đổi, bổ sung một số điều của Luật kinh doanh bảo hiểm, Luật sở hữu trí tuệ | 148 | 6.0 |
| 44/2024/QH15 | Luật Dược sửa đổi 2024 | 113 | 3.0 |
| 51/2019/QH14 | Luật sửa đổi, bổ sung một số điều của Luật nhập cảnh, xuất cảnh, quá cảnh, cư trú của người nước ngoài tại Việt Nam | 38 | 3.0 |
| 52/2010/QH12 | Luật Nuôi con nuôi | 109 | 52.0 |
| 55/2019/QH14 | Luật sửa đổi, bổ sung một số điều của Luật kiểm toán nhà nước | 69 | 3.0 |
| 56/2014/QH13 | Luật Sửa đổi, bổ sung một số điều của Luật Quốc tịch Việt Nam | 13 | 2.0 |
| 56/2020/QH14 | Luật sửa đổi, bổ sung một số điều của Luật Giám định tư pháp | 41 | 2.0 |
| 57/2005/QH11 | Luật sửa đổi, bổ sung một số điều của Luật Thuế tiêu thụ đặc biệt và Luật Thuế giá trị gia tăng | 6 | 2.0 |
| 60/2020/QH14 | Luật Sửa đổi, bổ sung một số điều của Luật phòng, chống thiên tai và Luật đê điều | 39 | 3.0 |
| 61/2010/QH12 | Luật Sửa đổi, bổ sung một số điều của Luật Kinh doanh bảo hiểm | 122 | 2.0 |
| 61/2014/QH13 | Luật Sửa đổi, bổ sung một số điều của Luật Hàng không dân dụng Việt Nam | 197 | 3.0 |
| 62/2010/QH12 | Luật Sửa đổi, bổ sung một số điều của Luật Chứng khoán | 136 | 1.0 |
| 62/2020/QH14 | Luật sửa đổi, bổ sung một số điều của Luật Xây dựng | 161 | 3.0 |
| 62/2025/QH15 | Luật Sửa đổi, bổ sung một số điều của Luật Tổ chức Quốc hội | 101 | 2.0 |
| 64/2014/QH13 | Luật Sửa đổi, bổ sung một số điều của Luật thi hành án dân sự | 174 | 4.0 |
| 65/2020/QH14 | Luật Sửa đổi, bổ sung một số điều của Luật Tổ chức Quốc hội | 59 | 2.0 |
| 70/2025/QH15 | Luật Sửa đổi, bổ sung một số điều của Luật Tiêu chuẩn và Quy chuẩn kỹ thuật | 57 | 21.0 |
| 71/2020/QH14 | Luật Sửa đổi, bổ sung một số điều của Luật Phòng, chống nhiễm vi rút gây ra hội chứng suy giảm miễn dịch mắc phải ở người (HIV/AIDS) | 45 | 2.0 |
| 72/2014/QH13 | Luật Sửa đổi, bổ sung một số điều của Luật Sĩ quan Quân đội nhân dân Việt Nam | 25 | 3.0 |
| 75/2025/QH15 | Luật sửa đổi, bổ sung một số điều của Luật Quảng cáo | 38 | 3.0 |
| 78/2025/QH15 | Luật sửa đổi, bổ sung một số điều của Luật Chất lượng sản phẩm, hàng hóa | 62 | 24.0 |
| 79/2025/QH15 | Luật Sửa đổi, bổ sung một số điều của Luật Quốc tịch Việt Nam | 41 | 4.0 |
| 82/2025/QH15 | LUẬT
SỬA ĐỔI, BỔ SUNG MỘT SỐ ĐIỀU
CỦA LUẬT TỔ CHỨC VIỆN KIỂM SÁT NHÂN DÂN | 97 | 2.0 |
| 83/2007/QH11 | Luật Sửa đổi, bổ sung một số điều của Luật tổ chức Quốc hội | 34 | 1.0 |
| 86/2025/QH15 | Luật Sửa đổi, bổ sung một số điều của Bộ Luật hình sự | 256 | 16.0 |
| 87/2025/QH15 | Luật Sửa đổi, bổ sung một số điều của luật ban hành văn bản quy phạm pháp luật | 22 | 3.0 |
| 88/2025/QH15 | Luật Sửa đổi, bổ sung một số điều của Luật Xử lý vi phạm hành chính | 104 | 3.0 |
| 90/2025/QH15 | Luật Sửa đổi, bổ sung một số điều của Luật Đấu thầu, Luật Đầu tư theo phương thức đối tác công tư, Luật Hải quan, Luật Thuế giá trị gia tăng, Luật Thuế xuất khẩu, thuế nhập khẩu, Luật Đầu tư, Luật Đầu tư công, Luật Quản lý, sử dụng tài sản công | 117 | 11.0 |
| 96/2025/QH15 | Luật Sửa đổi, bổ sung một số điều của Luật Các tổ chức tín dụng | 198 | 5.0 |
| 97/2025/QH15 | Luật sửa đổi, bổ sung một số điều của Luật Mặt trận Tổ quốc Việt Nam, Luật Công đoàn, Luật Thanh niên  và Luật Thực hiện dân chủ ở cơ sở | 62 | 5.0 |
| 51/2024/QH15 | Luật Bảo hiểm y tế sửa đổi 2024 số Luật | 49 | 4.0 |
| 99/2025/QH15 | Luật sửa đổi, bổ sung một số điều của Bộ luật Tố tụng hình sự số | 506 | 2.0 |

## 2. Hỏi đáp `tmquan/thuvienphapluat-vn-hdpl` config `documents`

- Số dòng: **109,543** — câu hỏi khác nhau: 109,234
- Dòng bị gắn cờ quảng cáo (has_ad): 2.0%
- Dòng không có trích dẫn nào: 26.4%

### Theo lĩnh vực (area)

| area | count |
|---|---|
| Bộ máy hành chính | 21293 |
| Giáo dục | 14712 |
| Thuế - Phí - Lệ phí | 9360 |
| Lao động - Tiền lương | 7334 |
| Doanh nghiệp | 4687 |
| Bất động sản | 4424 |
| Tài nguyên - Môi trường | 4300 |
| Bảo hiểm | 3507 |
| Thương mại | 3298 |
| Giao thông - Vận tải | 3272 |
| Quyền dân sự | 3092 |
| Trách nhiệm hình sự | 3056 |
| Văn hóa - Xã hội | 2951 |
| Đầu tư | 2940 |
| Vi phạm hành chính | 2439 |
| Thể thao - Y tế | 2414 |
| Kế toán - Kiểm toán | 2226 |
| Công nghệ thông tin | 2218 |
| Tiền tệ - Ngân hàng | 2052 |
| Xây dựng - Đô thị | 1925 |
| Lĩnh vực khác | 1809 |
| Thủ tục tố tụng | 1744 |
| Dịch vụ pháp lý | 1319 |
| Tài chính nhà nước | 1227 |
| Xuất nhập khẩu | 961 |
| Chứng khoán | 499 |
| Sở hữu trí tuệ | 423 |
| (trống) | 61 |

### Theo năm đăng

| năm | count |
|---|---|
| 2016 | 8894 |
| 2017 | 902 |
| 2018 | 52 |
| 2019 | 11 |
| 2021 | 14 |
| 2022 | 1 |
| 2023 | 15482 |
| 2024 | 24204 |
| 2025 | 34807 |
| 2026 | 25176 |

### Độ dài câu trả lời

| thống kê | ký tự | từ | từ (câu hỏi) |
|---|---|---|---|
| p5 | 1129 | 249 | 16 |
| p25 | 4055 | 893 | 23 |
| p50 | 4611 | 1016 | 30 |
| p75 | 5379 | 1185 | 36 |
| p95 | 7500 | 1649 | 51 |
| p99 | 11000 | 2414 | 150 |
| mean | 4766 | 1049 | 33 |
| max | 63719 | 15660 | 1357 |

## 3. Bộ đánh giá (question → điều luật)

### Phễu ghép trích dẫn

| bước | số lượng |
|---|---|
| provision_cits | 67868 |
| law_level | 38902 |
| name_from_answer | 6458 |
| year_known | 10315 |
| no_name | 13637 |
| no_match | 10285 |
| matched | 14980 |
| pairs_matched | 14980 |
| pairs_article_exists | 14938 |
| clause_not_found_set_null | 249 |
| questions_before_dedup | 10959 |
| questions_after_dedup | 10941 |
| pairs_train | 11547 |
| pairs_test | 2738 |

### Tách train/test theo điều luật

| chỉ số | giá trị |
|---|---|
| articles_total | 3597.0 |
| articles_test_only | 432.0 |
| articles_test_only_frac | 0.1201 |
| articles_in_test_total | 933.0 |
| questions_train | 9308.0 |
| questions_test | 1633.0 |
| pairs_train | 11547.0 |
| pairs_test | 2738.0 |
| laws_in_eval | 208.0 |

### Câu hỏi theo lĩnh vực trong bộ đánh giá (train + test)

| area | số câu hỏi |
|---|---|
| Thuế - Phí - Lệ phí | 1538 |
| Lao động - Tiền lương | 1141 |
| Bộ máy hành chính | 1085 |
| Quyền dân sự | 696 |
| Bất động sản | 663 |
| Doanh nghiệp | 638 |
| Trách nhiệm hình sự | 555 |
| Đầu tư | 528 |
| Thủ tục tố tụng | 454 |
| Bảo hiểm | 383 |
| Thương mại | 376 |
| Vi phạm hành chính | 371 |
| Văn hóa - Xã hội | 271 |
| Thể thao - Y tế | 263 |
| Dịch vụ pháp lý | 251 |

### Văn bản được trích nhiều nhất trong bộ đánh giá

| văn bản | số câu hỏi |
|---|---|
| Bộ luật Lao động | 1485 |
| Luật Quản lý thuế | 841 |
| Luật Đất đai | 491 |
| Bộ luật Hình sự | 457 |
| Luật Xử lý vi phạm hành chính (sửa đổi) | 406 |
| Luật Thuế thu nhập doanh nghiệp | 371 |
| Luật Đấu thầu | 323 |
| Luật Hôn nhân và gia đình | 295 |
| Luật Thuế giá trị gia tăng | 285 |
| Luật Doanh nghiệp | 257 |
| Bộ Luật dân sự | 244 |
| Bộ luật Tố tụng dân sự | 221 |
| Luật Kế toán | 196 |
| Luật Nhà ở | 165 |
| Luật Xây dựng | 155 |
| Luật sư | 147 |
| Luật Hộ tịch | 140 |
| Bộ luật Tố tụng Hình sự | 135 |
| Luật Sở hữu trí tuệ (sửa đổi) | 133 |
| Luật Tổ chức chính quyền địa phương | 133 |

### Lĩnh vực trong tập test

| area | số câu hỏi |
|---|---|
| Lao động - Tiền lương | 156 |
| Đầu tư | 155 |
| Bộ máy hành chính | 139 |
| Thuế - Phí - Lệ phí | 128 |
| Doanh nghiệp | 118 |
| Bất động sản | 115 |
| Quyền dân sự | 108 |
| Trách nhiệm hình sự | 104 |
| Thương mại | 88 |
| Vi phạm hành chính | 83 |
| Thủ tục tố tụng | 80 |
| Văn hóa - Xã hội | 38 |
| Xây dựng - Đô thị | 38 |
| Thể thao - Y tế | 34 |
| Tài nguyên - Môi trường | 34 |
