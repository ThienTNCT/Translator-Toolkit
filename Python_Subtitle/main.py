# Gọi thư viện pysubs2 mà chúng ta vừa cài đặt
import pysubs2

# 1. Tải tệp phim.srt (yêu cầu tệp srt phải nằm cùng thư mục với file main.py này)
print("Đang đọc tệp phụ đề...\n")
subs = pysubs2.load("phim.srt")

# 2. Duyệt qua từng dòng thời gian và in ra phần chữ
for i, line in enumerate(subs):
    # line.text chính là phần nội dung văn bản đã được thư viện tự động tách ra khỏi thời gian
    print(f"Câu thoại số {i + 1}: {line.text}")

print("\nĐã bóc tách thành công!")