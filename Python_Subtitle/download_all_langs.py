import os

# ✅ BƯỚC 1: Set biến môi trường TRƯỚC KHI import Argos
current_dir = os.path.dirname(os.path.abspath(__file__))
models_dir = os.path.join(current_dir, "ai_models")
os.makedirs(models_dir, exist_ok=True)
os.environ["ARGOS_PACKAGES_DIR"] = models_dir

# ✅ BƯỚC 2: Import SAU KHI đã set biến môi trường
import argostranslate.package

print("=" * 60)
print(f"📁 Thư mục lưu mô hình: {models_dir}")
print("=" * 60)

# ✅ BƯỚC 3: Cập nhật danh sách gói từ máy chủ
print("\n🔄 Đang cập nhật danh sách gói ngôn ngữ từ máy chủ...")
try:
    argostranslate.package.update_package_index()
except Exception as e:
    print(f"❌ Không thể cập nhật danh sách: {e}")
    print("⚠️  Tiếp tục với danh sách gói hiện có (nếu có)...")

# ✅ BƯỚC 4: Lấy danh sách tất cả gói có sẵn và gói đã cài
available_packages = argostranslate.package.get_available_packages()
installed_packages = argostranslate.package.get_installed_packages()

# Tạo tập hợp các cặp ngôn ngữ đã cài để kiểm tra nhanh
installed_set = {
    (pkg.from_code, pkg.to_code) for pkg in installed_packages
}

total = len(available_packages)
already_installed = sum(
    1 for pkg in available_packages
    if (pkg.from_code, pkg.to_code) in installed_set
)
need_download = total - already_installed

print(f"\n📊 Thống kê:")
print(f"   • Tổng gói có sẵn  : {total}")
print(f"   • Đã cài đặt       : {already_installed}")
print(f"   • Cần tải thêm     : {need_download}")
print("=" * 60)

if need_download == 0:
    print("\n🎉 Tất cả gói đã được cài đặt đầy đủ! Không cần tải thêm.")
    exit(0)

# ✅ BƯỚC 5: Vòng lặp tải — bỏ qua gói đã có, xử lý lỗi từng gói
success_count = 0
skip_count = 0
fail_count = 0
failed_list = []

for i, pkg in enumerate(available_packages):
    label = f"{pkg.from_name} ➔ {pkg.to_name}"

    # Bỏ qua nếu đã cài
    if (pkg.from_code, pkg.to_code) in installed_set:
        print(f"[{i+1}/{total}] ⏭️  Bỏ qua (đã có): {label}")
        skip_count += 1
        continue

    print(f"[{i+1}/{total}] ⬇️  Đang tải: {label}...")

    try:
        download_path = pkg.download()
        argostranslate.package.install_from_path(download_path)
        print(f"[{i+1}/{total}] ✅ Thành công : {label}")
        success_count += 1
    except Exception as e:
        print(f"[{i+1}/{total}] ❌ Thất bại  : {label} | Lỗi: {e}")
        fail_count += 1
        failed_list.append(label)

# ✅ BƯỚC 6: Báo cáo kết quả cuối
print("\n" + "=" * 60)
print("📋 KẾT QUẢ:")
print(f"   ✅ Tải thành công : {success_count} gói")
print(f"   ⏭️  Đã có sẵn     : {skip_count} gói")
print(f"   ❌ Thất bại       : {fail_count} gói")

if failed_list:
    print("\n⚠️  Danh sách gói tải thất bại:")
    for name in failed_list:
        print(f"   - {name}")
    print("\n💡 Gợi ý: Chạy lại script để thử tải lại các gói thất bại.")
else:
    print("\n🎉 HOÀN TẤT! Toàn bộ gói đã được cài vào thư mục dự án.")

print("=" * 60)
