import argostranslate.package

print("1. Đang cập nhật danh sách ngôn ngữ AI...")
argostranslate.package.update_package_index()
available_packages = argostranslate.package.get_available_packages()

print("2. Đang tìm mô hình dịch Tiếng Anh -> Tiếng Việt...")
# Lọc tìm gói có mã 'en' (English) sang 'vi' (Vietnamese)
en_vi_package = next(
    filter(
        lambda x: x.from_code == "en" and x.to_code == "vi",
        available_packages
    ),
    None
)

if en_vi_package:
    print(f"3. Đang tải xuống và cài đặt (Tên gói: {en_vi_package})... Vui lòng đợi vài phút!")
    # Lệnh này sẽ tải tệp từ internet về và lưu vào ổ cứng của bạn
    argostranslate.package.install_from_path(en_vi_package.download())
    print("\n🎉 Xong! Não bộ AI Tiếng Việt đã được cài đặt thành công. Từ giờ bạn có thể rút dây mạng ra được rồi!")
else:
    print("❌ Lỗi: Không tìm thấy gói ngôn ngữ. Hãy kiểm tra lại kết nối mạng.")