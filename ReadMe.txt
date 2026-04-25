1. Giới thiệu : Translator-Toolkit là công cụ dịch thuật đơn giản dựa trên thư viện Argos Translate



2. Các tính năng :

- Hoạt động hoàn toàn ngoại tuyến, không cần đến kết nối Internet 
- Hỗ trợ các loại tệp : văn bản/phụ đề (.srt, .ass, .txt) và tệp tài liệu (.docx, .xlsx, .pptx)
- Portable : được đóng gói sẵn, có thể đem đi bất kỳ máy tính nào, không xả rác ra ổ cứng khi sử dụng                       



3. Yêu cầu : chỉ dành cho NHÀ PHÁT TRIỂN (LẬP TRÌNH VIÊN) muốn tự xây dựng công cụ này từ mã nguồn, đối với NGƯỜI DÙNG CUỐI (SỬ DỤNG BẢN PORTABLE) có thể bỏ qua yêu cầu này. 
   
- Phải có Python, tải về : https://www.python.org
- Phải có Node.js , tải về : https://nodejs.org/



4. Cách sử dụng :

- Tải xuống tất cả các gói ngôn ngữ, để phục vụ cho việc sử dụng ngoại tuyến sau này
+ Điều hướng Terminal đến thư mục "Python_Subtitle", sau đó chạy lệnh sau : python download_all_langs.py
+ Lưu ý : nếu bỏ qua bước này, trong quá trình sử dụng  sau này, công cụ sẽ tự động tải xuống các gói ngôn ngữ khi có kết nối Internet
              
- Xây dựng 
+ Điều hướng Terminal đến thư mục "Python_Subtitle", sau đó chạy lệnh sau : python build_portable.py 
+ Lưu ý : sau khi xây dựng xong, toàn bộ những thành phần cần thiết sẽ có sẵn ở : dist/PhuDeAI/ 

- Khởi động và sử dụng
+ Tìm đến vị trí : dist/PhuDeAI/PhuDeAI.exe 
+ Click vào "PhuDeAI.exe" để khởi động, một cửa sổ Terminal sẽ hiện lên     
+ Lưu ý : không đóng cửa sổ Terminal này 

- Dùng trình duyệt web truy cập
http://127.0.0.1:8000/





