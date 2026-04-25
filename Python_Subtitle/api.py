import os
import sys
import io
import json


# ====================================================================
# BƯỚC 1: SET ĐƯỜNG DẪN & BIẾN MÔI TRƯỜNG TRƯỚC KHI IMPORT ARGOS
# ====================================================================
if getattr(sys, 'frozen', False):
    # Bản Portable: chạy từ file PhuDeAI.exe
    current_dir = os.path.dirname(sys.executable)
else:
    # Bản Dev: chạy từ lệnh python api.py
    current_dir = os.path.dirname(os.path.abspath(__file__))

models_dir = os.path.join(current_dir, "ai_models")
os.makedirs(models_dir, exist_ok=True)
os.environ["ARGOS_PACKAGES_DIR"] = models_dir
os.environ["ARGOS_DEVICE_TYPE"] = "cpu"

# ====================================================================
# BƯỚC 2: IMPORT SAU KHI ĐÃ SET BIẾN MÔI TRƯỜNG
# ====================================================================
from fastapi import FastAPI, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
import argostranslate.translate
import argostranslate.package
import pysubs2
from langdetect import detect
import uvicorn
from pydantic import BaseModel
from typing import Dict
import docx
import openpyxl
from pptx import Presentation

# ====================================================================
# BƯỚC 3: KHỞI TẠO APP
# ====================================================================
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ====================================================================
# BƯỚC 4: XÂY DỰNG CACHE NGÔN NGỮ ĐÃ CÀI — 1 LẦN KHI KHỞI ĐỘNG
# ====================================================================
# ✅ KHÔNG gọi update_package_index() ở đây.
#    Hàm đó tải file index từ internet về, ghi đè index cục bộ,
#    khiến get_installed_packages() không nhận ra các gói đã có → tải lại vô tận.
#    Chỉ gọi khi thực sự cần tải gói mới (xem ensure_package bên dưới).

def _build_installed_cache() -> set:
    """Quét thư mục ai_models 1 lần, trả về set các mã ngôn ngữ đã cài."""
    pkgs = argostranslate.package.get_installed_packages()
    langs = set()
    for pkg in pkgs:
        langs.add(pkg.from_code)
        langs.add(pkg.to_code)
    return langs

# Cache dùng chung cho toàn bộ vòng đời server
_installed_langs_cache: set = _build_installed_cache()
print(f"✅ Cache ngôn ngữ đã cài: {sorted(_installed_langs_cache)}")


# ====================================================================
# BƯỚC 5: HÀM ĐẢM BẢO GÓI NGÔN NGỮ TỒN TẠI
# ====================================================================
class TranslateRequest(BaseModel):
    texts: Dict[str, str]
    source_lang: str
    target_lang: str


def _normalize_lang(lang_code: str) -> str:
    """Chuẩn hóa mã ngôn ngữ: zh-cn / zh-tw → zh."""
    if "zh" in lang_code:
        return "zh"
    return lang_code


def ensure_package(lang_code: str):
    """
    Kiểm tra ngôn ngữ có trong cache chưa.
    Nếu chưa → update index rồi tải về → cập nhật cache.
    Nếu rồi → bỏ qua ngay, không đụng đến disk hay mạng.
    """
    global _installed_langs_cache

    if lang_code in ("en", "auto"):
        return

    lang_code = _normalize_lang(lang_code)

    # ✅ Kiểm tra cache trước — tránh scan disk mỗi request
    if lang_code in _installed_langs_cache:
        return

    # Chỉ khi THỰC SỰ thiếu mới update index và tải về
    print(f"⚠️  Ngôn ngữ '{lang_code}' chưa có. Đang cập nhật index và tải về...")
    try:
        argostranslate.package.update_package_index()
        available = argostranslate.package.get_available_packages()

        pkg1 = next((x for x in available if x.from_code == "en" and x.to_code == lang_code), None)
        pkg2 = next((x for x in available if x.from_code == lang_code and x.to_code == "en"), None)

        if not pkg1 and not pkg2:
            print(f"❌ Không tìm thấy gói ngôn ngữ '{lang_code}' trên máy chủ.")
            return

        if pkg1:
            argostranslate.package.install_from_path(pkg1.download())
        if pkg2:
            argostranslate.package.install_from_path(pkg2.download())

        print(f"✅ Đã tải xong '{lang_code}'!")

        # Xóa cache Argos nội bộ nếu có
        if hasattr(argostranslate.translate.get_installed_languages, "cache_clear"):
            argostranslate.translate.get_installed_languages.cache_clear()
        if hasattr(argostranslate.package.get_installed_packages, "cache_clear"):
            argostranslate.package.get_installed_packages.cache_clear()

        # ✅ Cập nhật lại cache của chúng ta
        _installed_langs_cache = _build_installed_cache()

    except Exception as e:
        print(f"❌ Lỗi khi tải gói '{lang_code}': {e}")


# ====================================================================
# API: LẤY DANH SÁCH NGÔN NGỮ
# ====================================================================
@app.get("/api/languages")
async def get_supported_languages():
    try:
        # ✅ Dùng installed packages thay vì available — nhanh hơn, offline hoàn toàn
        installed = argostranslate.package.get_installed_packages()
        languages_dict = {}
        for pkg in installed:
            languages_dict[pkg.from_code] = pkg.from_name
            languages_dict[pkg.to_code] = pkg.to_name

        sorted_langs = [
            {"code": k, "name": v}
            for k, v in sorted(languages_dict.items(), key=lambda item: item[1])
        ]
        return {"status": "success", "data": sorted_langs}
    except Exception as e:
        return {"status": "error", "message": str(e)}


# ====================================================================
# API: UPLOAD FILE PHỤ ĐỀ
# ====================================================================
@app.post("/api/upload")
async def process_subtitle(file: UploadFile = File(...)):
    try:
        content = await file.read()
        text_content = content.decode("utf-8")
        file_extension = file.filename.split(".")[-1].lower()
        dialogues = []

        if file_extension in ["srt", "ass"]:
            subs = pysubs2.SSAFile.from_string(text_content)
            for i, line in enumerate(subs):
                if line.text.strip():
                    dialogues.append({"id": i, "original_text": line.text})

        elif file_extension == "txt":
            valid_index = 0
            for line in text_content.splitlines():
                if line.strip():
                    dialogues.append({"id": valid_index, "original_text": line.strip()})
                    valid_index += 1
        else:
            return {"status": "error", "message": "Định dạng tệp không được hỗ trợ"}

        return {
            "status": "success",
            "filename": file.filename,
            "total_lines": len(dialogues),
            "data": dialogues,
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}


# ====================================================================
# API: EXPORT FILE PHỤ ĐỀ ĐÃ DỊCH
# ====================================================================
@app.post("/api/export")
async def export_subtitle(
    file: UploadFile = File(...),
    translations: str = Form(...),
):
    try:
        content = await file.read()
        text_content = content.decode("utf-8")
        trans_dict = json.loads(translations)
        file_extension = file.filename.split(".")[-1].lower()
        output_str = ""

        if file_extension in ["srt", "ass"]:
            subs = pysubs2.SSAFile.from_string(text_content)
            valid_index = 0
            for line in subs:
                if line.text.strip():
                    if str(valid_index) in trans_dict:
                        line.text = trans_dict[str(valid_index)]
                    valid_index += 1
            output_str = subs.to_string(format_=file_extension)

        elif file_extension == "txt":
            output_lines = []
            valid_index = 0
            for line in text_content.splitlines():
                if line.strip():
                    output_lines.append(
                        trans_dict.get(str(valid_index), line)
                    )
                    valid_index += 1
                else:
                    output_lines.append("")
            output_str = "\n".join(output_lines)

        return StreamingResponse(
            io.StringIO(output_str),
            media_type="text/plain",
            headers={
                "Content-Disposition": f"attachment; filename=translated_{file.filename}"
            },
        )
    except Exception as e:
        return {"status": "error", "message": str(e)}


# ====================================================================
# API: DỊCH TỰ ĐỘNG
# ====================================================================
@app.post("/api/auto-translate")
async def auto_translate(request: TranslateRequest):
    try:
        results = {}
        target = _normalize_lang(request.target_lang)
        ensure_package(target)

        # [MỚI] Gom văn bản để nhận diện ngôn ngữ 1 lần duy nhất
        source = request.source_lang
        if source == "auto":
            try:
                sample_texts = [t for t in request.texts.values() if len(t.strip()) > 2]
                combined_text = " ".join(sample_texts[:20]) if sample_texts else " ".join(request.texts.values())
                detected_lang = detect(combined_text) if combined_text.strip() else "en"
                detected_lang = _normalize_lang(detected_lang)
                
                # [MỚI] BỘ LỌC KIỂM DUYỆT: Kiểm tra xem ngôn ngữ AI đoán có được Argos hỗ trợ không
                if detected_lang in _installed_langs_cache or detected_lang == "en":
                    source = detected_lang
                else:
                    print(f"⚠️ Cảnh báo: AI đoán là '{detected_lang}' nhưng hệ thống không hỗ trợ! Mặc định chuyển về 'en'.")
                    source = "en"
            except Exception:
                source = "en"
        else:
            source = _normalize_lang(source)
        
        ensure_package(source)

        for sub_id, text in request.texts.items():
            try:
                results[sub_id] = argostranslate.translate.translate(text, source, target)
            except Exception:
                results[sub_id] = text  # Giữ nguyên câu gốc nếu lỗi

        return {"status": "success", "data": results}
    except Exception as e:
        return {"status": "error", "message": str(e)}


# ====================================================================
# [MỚI] API: DỊCH TÀI LIỆU NGUYÊN BẢN (WORD, EXCEL, PPTX)
# ====================================================================
@app.post("/api/translate-document")
async def translate_document(
    file: UploadFile = File(...),
    source_lang: str = Form(...),
    target_lang: str = Form(...)
):
    try:
        file_extension = file.filename.split(".")[-1].lower()
        
        # Hỗ trợ Word, Excel, PowerPoint
        if file_extension not in ["docx", "xlsx", "pptx"]:
            return {"status": "error", "message": "Định dạng tệp không được hỗ trợ. Vui lòng tải lên .docx, .xlsx hoặc .pptx"}

        # 1. Đảm bảo ngôn ngữ đích đã được tải
        target = _normalize_lang(target_lang)
        ensure_package(target)

        content = await file.read()
        output_io = io.BytesIO()
        media_type = ""

        # 2. PHÂN TÍCH TÀI LIỆU VÀO BỘ NHỚ TRƯỚC
        doc = None; wb = None; prs = None

        if file_extension == "docx":
            doc = docx.Document(io.BytesIO(content))
            media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        elif file_extension == "xlsx":
            wb = openpyxl.load_workbook(io.BytesIO(content))
            media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        elif file_extension == "pptx":
            prs = Presentation(io.BytesIO(content))
            media_type = "application/vnd.openxmlformats-officedocument.presentationml.presentation"

        # 3. LẤY MẪU TRINH SÁT: Đọc 20 ô đầu tiên để nhận diện ngôn ngữ 1 LẦN DUY NHẤT
        detected_source = source_lang
        if detected_source == "auto":
            sample_texts = []
            if doc:
                for para in doc.paragraphs:
                    if len(para.text.strip()) > 2:
                        sample_texts.append(para.text.strip())
                        if len(sample_texts) >= 20: break
            elif wb:
                for sheet in wb.worksheets:
                    for row in sheet.iter_rows(values_only=True):
                        for cell in row:
                            if cell and isinstance(cell, str) and len(cell.strip()) > 2:
                                sample_texts.append(cell.strip())
                                if len(sample_texts) >= 20: break
                        if len(sample_texts) >= 20: break
                    if len(sample_texts) >= 20: break
            elif prs:
                for slide in prs.slides:
                    for shape in slide.shapes:
                        if hasattr(shape, "text") and len(shape.text.strip()) > 2:
                            sample_texts.append(shape.text.strip())
                            if len(sample_texts) >= 20: break
                    if len(sample_texts) >= 20: break
            
            combined_text = " ".join(sample_texts)
            try:
                detected_lang = detect(combined_text) if combined_text.strip() else "en"
                detected_lang = _normalize_lang(detected_lang)
                if detected_lang in _installed_langs_cache or detected_lang == "en":
                    detected_source = detected_lang
                else:
                    print(f"⚠️ Cảnh báo: AI đoán là '{detected_lang}' nhưng hệ thống không hỗ trợ! Mặc định chuyển về 'en'.")
                    detected_source = "en"
            except Exception:
                detected_source = "en"
        else:
            detected_source = _normalize_lang(detected_source)
            
        ensure_package(detected_source)

        # 4. HÀM DỊCH LÕI (Không còn logic ngửi ngôn ngữ, chỉ làm nhiệm vụ dịch)
        def translate_text(text):
            if not text or not str(text).strip(): return text
            text_str = str(text)
            try:
                return argostranslate.translate.translate(text_str, detected_source, target)
            except:
                return text_str

        # 5. TIẾN HÀNH DỊCH VÀ LƯU TỆP
        if file_extension == "docx":
            for para in doc.paragraphs:
                if para.text.strip():
                    para.text = translate_text(para.text)
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        for para in cell.paragraphs:
                            if para.text.strip():
                                para.text = translate_text(para.text)
                                
            doc.save(output_io)

        elif file_extension == "xlsx":
            for sheet in wb.worksheets: # Lặp qua TẤT CẢ các Sheet
                for row in sheet.iter_rows():
                    for cell in row:
                        if cell.value and isinstance(cell.value, str):
                            cell.value = translate_text(cell.value)
            wb.save(output_io)

        elif file_extension == "pptx":
            for slide in prs.slides: # Lặp qua TẤT CẢ các Slide
                for shape in slide.shapes:
                    if hasattr(shape, "text") and shape.text.strip():
                        shape.text = translate_text(shape.text)
            prs.save(output_io)

        # 6. XUẤT TỆP VỀ TRÌNH DUYỆT
        output_io.seek(0)

        return StreamingResponse(
            output_io,
            media_type=media_type,
            headers={"Content-Disposition": f"attachment; filename=translated_{file.filename}"}
        )

    except Exception as e:
        return {"status": "error", "message": str(e)}


# ====================================================================
# PHỤC VỤ GIAO DIỆN REACT
# ====================================================================
frontend_dist_path = os.path.join(current_dir, "frontend", "dist")
app.mount(
    "/assets",
    StaticFiles(directory=os.path.join(frontend_dist_path, "assets")),
    name="assets",
)

@app.get("/")
async def serve_react_app():
    return FileResponse(os.path.join(frontend_dist_path, "index.html"))

# ====================================================================
# BƯỚC KHỞI CHẠY SERVER (BẮT BUỘC ĐỂ FILE .EXE HOẠT ĐỘNG)
# ====================================================================
if __name__ == "__main__":
    print("🚀 Đang khởi động Translator-Toolkit tại: http://127.0.0.1:8000")
    uvicorn.run(app, host="127.0.0.1", port=8000)
