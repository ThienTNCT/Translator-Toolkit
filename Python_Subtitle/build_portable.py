import os
import shutil
import subprocess
import sys

# ✅ Tự động nhận diện đúng tên lệnh theo hệ điều hành
NPM_CMD = "npm.cmd" if sys.platform == "win32" else "npm"
PYINSTALLER_CMD = "pyinstaller"


def check_requirements():
    """Kiểm tra npm và pyinstaller có sẵn trước khi chạy."""
    print("🔍 Bước 0: Kiểm tra môi trường...")

    # Kiểm tra npm
    result = subprocess.run(
        [NPM_CMD, "--version"],
        capture_output=True
    )
    if result.returncode != 0:
        print("❌ Không tìm thấy npm. Vui lòng cài Node.js tại: https://nodejs.org")
        sys.exit(1)
    print(f"   ✅ npm        : v{result.stdout.decode().strip()}")

    # Kiểm tra pyinstaller
    result = subprocess.run(
        [PYINSTALLER_CMD, "--version"],
        capture_output=True
    )
    if result.returncode != 0:
        print("❌ Không tìm thấy PyInstaller. Chạy lệnh: pip install pyinstaller")
        sys.exit(1)
    print(f"   ✅ pyinstaller: v{result.stdout.decode().strip()}")


def _force_remove_readonly(func, path, _):
    """
    Callback cho shutil.rmtree trên Windows.
    Khi gặp file bị lock hoặc read-only (thường do Ctrl+C ngắt PyInstaller),
    tự động bỏ thuộc tính read-only rồi xóa lại.
    """
    import stat
    os.chmod(path, stat.S_IWRITE)
    func(path)


def clean_old_builds(base_dir):
    """Dọn dẹp thư mục build/dist từ lần đóng gói trước."""
    print("\n🧹 Bước 1: Dọn dẹp các thư mục rác từ lần đóng gói trước...")
    
    # Cố gắng tiêu diệt tiến trình PhuDeAI.exe đang chạy ngầm (nếu có) trước khi xóa
    if sys.platform == "win32":
        try:
            subprocess.run(["taskkill", "/F", "/IM", "PhuDeAI.exe", "/T"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

    for folder in ["build", "dist"]:
        folder_path = os.path.join(base_dir, folder)
        if os.path.exists(folder_path):
            # Thêm vòng lặp kiểm tra và yêu cầu người dùng tắt tiến trình thủ công
            while True:
                try:
                    shutil.rmtree(folder_path, onexc=_force_remove_readonly)
                    print(f"   Đã xóa: {folder_path}")
                    break  # Thoát vòng lặp nếu xóa thành công
                except PermissionError as e:
                    print(f"\n⚠️  LỖI KHÓA TỆP: Không thể xóa thư mục '{folder}'")
                    print(f"   Chi tiết: {e}")
                    print("\n💡 NGUYÊN NHÂN: Có thể bạn đang mở Terminal khác chạy Server, hoặc VS Code đang khóa tệp.")
                    print("🛠️  CÁCH XỬ LÝ: Tắt các Terminal đang chạy ngầm, đóng các thư mục đang mở file này.")
                    user_input = input("👉 Nhấn [ENTER] để thử xóa lại, hoặc gõ [Q] để hủy: ")
                    if user_input.strip().upper() == 'Q':
                        print("❌ Đã hủy đóng gói.")
                        sys.exit(1)
    print("   Dọn dẹp hoàn tất.")


def build_frontend(frontend_dir):
    """Đóng gói React frontend bằng npm run build."""
    print("\n⚛️  Bước 2: Đang đóng gói Giao diện React (npm run build)...")

    # ✅ Dùng list + KHÔNG dùng shell=True → đúng trên mọi hệ điều hành
    try:
        subprocess.run(
            [NPM_CMD, "run", "build"],
            cwd=frontend_dir,
            check=True
        )
        print("   ✅ Đóng gói React thành công!")
    except FileNotFoundError:
        print(f"❌ Không tìm thấy thư mục frontend: {frontend_dir}")
        sys.exit(1)
    except subprocess.CalledProcessError:
        print("❌ Lỗi: npm run build thất bại. Kiểm tra lại mã nguồn Frontend.")
        sys.exit(1)


def build_backend(base_dir):
    """Đóng gói Python backend bằng PyInstaller."""
    print("\n🐍 Bước 3: Đang đóng gói Python bằng PyInstaller (Sẽ mất vài phút)...")

    pyinstaller_command = [
        PYINSTALLER_CMD,
        "--name", "PhuDeAI",
        "--onedir",
        "--noconfirm",
        "--hidden-import=pysubs2",
        "--hidden-import=langdetect",
        "--hidden-import=uvicorn",
        "--hidden-import=argostranslate",
        "--hidden-import=docx",
        "--hidden-import=openpyxl",
        "--hidden-import=pptx",
        "api.py"
    ]

    # ✅ Dùng list + KHÔNG dùng shell=True
    try:
        subprocess.run(
            pyinstaller_command,
            cwd=base_dir,
            check=True
        )
        print("   ✅ Đóng gói Python thành công!")
    except subprocess.CalledProcessError:
        print("❌ Lỗi: PyInstaller gặp sự cố. Xem log bên trên để biết chi tiết.")
        sys.exit(1)


def assemble_portable(base_dir, frontend_dist_source, ai_models_source, final_dist_dir):
    """Lắp ráp ai_models và frontend/dist vào thư mục thành phẩm."""
    print("\n🧩 Bước 4: Đang lắp ráp AI và Giao diện vào thư mục Portable...")

    # --- Copy ai_models ---
    if os.path.exists(ai_models_source):
        target_ai_models = os.path.join(final_dist_dir, "ai_models")
        print("   Đang copy ai_models (có thể mất vài phút do dung lượng lớn)...")
        shutil.copytree(ai_models_source, target_ai_models)
        print("   ✅ Đã copy: ai_models")
    else:
        print(f"   ⚠️  Cảnh báo: Không tìm thấy thư mục ai_models tại: {ai_models_source}")
        print("   ⚠️  Ứng dụng sẽ không có chức năng dịch offline. Tiếp tục...")

    # --- Copy frontend/dist ---
    if os.path.exists(frontend_dist_source):
        target_frontend_dist = os.path.join(final_dist_dir, "frontend", "dist")
        shutil.copytree(frontend_dist_source, target_frontend_dist)
        print("   ✅ Đã copy: frontend/dist")
    else:
        # ✅ Đây là lỗi nghiêm trọng — dừng hẳn thay vì chỉ cảnh báo
        print(f"❌ Lỗi nghiêm trọng: Không tìm thấy frontend/dist tại: {frontend_dist_source}")
        print("   Ứng dụng sẽ bị trắng trang hoàn toàn. Dừng lại!")
        sys.exit(1)


def main():
    print("=" * 60)
    print("🚀 BẮT ĐẦU QUÁ TRÌNH ĐÓNG GÓI PORTABLE (1-CLICK)...")
    print("=" * 60)

    # --- Định nghĩa các đường dẫn ---
    base_dir             = os.path.dirname(os.path.abspath(__file__))
    frontend_dir         = os.path.join(base_dir, "frontend")
    frontend_dist_source = os.path.join(frontend_dir, "dist")
    ai_models_source     = os.path.join(base_dir, "ai_models")
    final_dist_dir       = os.path.join(base_dir, "dist", "PhuDeAI")

    # --- Chạy từng bước ---
    check_requirements()
    clean_old_builds(base_dir)
    build_frontend(frontend_dir)
    build_backend(base_dir)
    assemble_portable(base_dir, frontend_dist_source, ai_models_source, final_dist_dir)

    # --- Hoàn thành ---
    print("\n" + "=" * 60)
    print("🎉 HOÀN TẤT XUẤT SẮC!")
    print(f"👉 Ứng dụng Portable của bạn nằm tại:\n   {final_dist_dir}")
    print("Chạy PhuDeAI.exe hoặc nén thành .zip để chia sẻ!")
    print("=" * 60)


if __name__ == "__main__":
    main()
