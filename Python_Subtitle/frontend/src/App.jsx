import { useState, useEffect, memo } from 'react';
import './App.css';

// ====================================================================
// [MỚI] TẠO COMPONENT CON: QUẢN LÝ TỪNG DÒNG RIÊNG BIỆT
// React.memo giúp Component này KHÔNG BỊ VẼ LẠI nếu dữ liệu không đổi
// ====================================================================
const SubtitleRow = memo(({ sub, initialTranslation, onTranslationChange, isActive, onFocus }) => {
  // Bộ nhớ cục bộ: Chỉ phục vụ cho ô nhập liệu này để gõ mượt mà
  const [localText, setLocalText] = useState(initialTranslation || '');

  // Nếu có dữ liệu mới từ AI hoặc tải tệp khác, cập nhật lại bộ nhớ cục bộ
  useEffect(() => {
    setLocalText(initialTranslation || '');
  }, [initialTranslation]);

  // KỸ THUẬT DEBOUNCE: Chờ ngừng gõ 500ms mới báo về Tổng bộ (App)
  useEffect(() => {
    // Nếu text cục bộ giống hệt text ở Tổng bộ thì không cần báo
    if (localText === (initialTranslation || '')) return;

    const timer = setTimeout(() => {
      onTranslationChange(sub.id, localText);
    }, 500);

    // Xóa bộ đếm cũ nếu người dùng tiếp tục gõ trước 500ms
    return () => clearTimeout(timer);
  }, [localText, sub.id, initialTranslation, onTranslationChange]);

  return (
    <div 
      className={`subtitle-row ${isActive ? 'active' : ''}`}
      onClick={() => onFocus(sub.id)}
    >
      <div className="sub-cell original">
        <span className="sub-id">{sub.id}</span>
        <div className="sub-text">{sub.original_text}</div>
      </div>
      <div className="sub-cell translate">
        <span className="sub-id">{sub.id}</span>
        <textarea 
          placeholder="Nhập bản dịch..." 
          className="translate-input"
          value={localText}
          onChange={(e) => setLocalText(e.target.value)}
          onFocus={() => onFocus(sub.id)}
        />
      </div>
    </div>
  );
});
// ====================================================================



function App() {
  const [subtitles, setSubtitles] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [activeId, setActiveId] = useState(null);
  const [translations, setTranslations] = useState({});
  const [originalFile, setOriginalFile] = useState(null);
  const [isTranslating, setIsTranslating] = useState(false);
  
  // --- [MỚI] BIẾN TRẠNG THÁI PHÂN TRANG ---
  const [currentPage, setCurrentPage] = useState(1);
  const [itemsPerPage, setItemsPerPage] = useState(50); // Mặc định 50 dòng/trang

  // [MỚI] Trạng thái ngôn ngữ
  const [sourceLang, setSourceLang] = useState('auto');
  const [targetLang, setTargetLang] = useState('vi');

  // [MỚI] Biến chứa danh sách tất cả ngôn ngữ
  const [availableLanguages, setAvailableLanguages] = useState([]);

  // [MỚI] Chạy 1 lần duy nhất khi mở trang web: Gọi API lấy danh sách ngôn ngữ
  useEffect(() => {
    const fetchLanguages = async () => {
      try {
        const response = await fetch('http://127.0.0.1:8000/api/languages');
        const result = await response.json();
        if (result.status === 'success') {
          setAvailableLanguages(result.data);
        }
      } catch (error) {
        console.error('Không thể lấy danh sách ngôn ngữ từ máy chủ', error);
      }
    };
    fetchLanguages();
  }, []);

  // --- [MỚI] BIẾN QUẢN LÝ CHẾ ĐỘ VÀ DỊCH TỰ DO ---
  const [appMode, setAppMode] = useState('text'); // 'text' (Văn bản) hoặc 'file' (Phụ đề/Tệp)
  const [freeTextSource, setFreeTextSource] = useState('');
  const [freeTextTarget, setFreeTextTarget] = useState('');

  // [MỚI] Trạng thái dịch tài liệu
  const [isTranslatingDoc, setIsTranslatingDoc] = useState(false);



  // 1. Hàm tải tệp lên
  // --- HÀM XỬ LÝ TẢI TỆP (CẬP NHẬT PHÂN LOẠI 2 NHÁNH) ---
  const handleFileUpload = async (event) => {
    const file = event.target.files[0];
    if (!file) return;

    const fileExt = file.name.split('.').pop().toLowerCase();
    setOriginalFile(file); // Lưu lại tệp dù là loại nào

    // NHÁNH 1: Tệp phụ đề / Text thuần (Cần bóc tách thành 2 cột)
    if (['srt', 'ass', 'txt'].includes(fileExt)) {
      setIsLoading(true);
      const formData = new FormData();
      formData.append('file', file);

      try {
        const response = await fetch('/api/upload', { method: 'POST', body: formData });
        const result = await response.json();
        if (result.status === 'success') {
          setSubtitles(result.data);
          setTranslations({});
          setActiveId(null);
          setCurrentPage(1);
          setAppMode('file'); // Nhảy sang Tab Biên Tập Phụ Đề
        } else alert('Lỗi: ' + result.message);
      } catch (error) {
        alert('Không kết nối được API Python!');
      } finally {
        setIsLoading(false);
      }
    } 
    // NHÁNH 2: Tài liệu nguyên bản (Giữ nguyên định dạng, không bóc tách)
    else if (['docx', 'xlsx', 'pptx'].includes(fileExt)) {
      setAppMode('document'); // Nhảy sang Tab Dịch Tài Liệu
    } 
    else {
      alert('Định dạng tệp không được hỗ trợ!');
    }
  };


  // 2. Hàm lưu bản dịch vào bộ nhớ
  const handleTranslationChange = (id, newText) => {
    setTranslations(prev => ({ ...prev, [id]: newText }));
  };


  // 3. Hàm gọi AI dịch tự động
  const handleAutoTranslate = async () => {
    if (subtitles.length === 0) return;
    setIsTranslating(true);
    
    const textData = {};
    subtitles.forEach(sub => { textData[sub.id] = sub.original_text; });

    try {
      const response = await fetch('/api/auto-translate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ 
          texts: textData,
          source_lang: sourceLang, // Gửi ngôn ngữ đầu vào
          target_lang: targetLang  // Gửi ngôn ngữ đầu ra
        })
      });
      const result = await response.json();
      if (result.status === 'success') {
        setTranslations(result.data);
      } else {
        alert('Lỗi dịch thuật: ' + result.message);
      }
    } catch (error) {
      alert('Không kết nối được với AI Python!');
    } finally {
      setIsTranslating(false);
    }
  };


  // 4. [MỚI] Hàm chuyển đổi chế độ giữa chỉnh sửa tệp và dịch văn bản tự do
  // --- [MỚI] HÀM DỊCH VĂN BẢN TỰ DO ---
  const handleFreeTextTranslate = async () => {
    if (!freeTextSource.trim()) return;
    
    setIsTranslating(true);
    try {
      // Gửi nguyên đoạn văn bản vào biến "0"
      const response = await fetch('/api/auto-translate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ 
          texts: { "0": freeTextSource },
          source_lang: sourceLang, 
          target_lang: targetLang 
        })
      });
      const result = await response.json();
      if (result.status === 'success') {
        setFreeTextTarget(result.data["0"]); // Lấy kết quả đổ vào ô bên phải
      } else {
        alert('Lỗi dịch thuật: ' + result.message);
      }
    } catch (error) {
      alert('Không kết nối được API Python!');
    } finally {
      setIsTranslating(false);
    }
  };

  // --- [MỚI] HÀM GỬI TÀI LIỆU CHO PYTHON DỊCH ---
  const handleTranslateDocument = async () => {
    if (!originalFile) return;
    
    setIsTranslatingDoc(true);
    const formData = new FormData();
    formData.append('file', originalFile);
    formData.append('source_lang', sourceLang);
    formData.append('target_lang', targetLang);

    try {
      const response = await fetch('/api/translate-document', {
        method: 'POST',
        body: formData
      });

      // Kiểm tra nếu Python báo lỗi thay vì trả về file
      const contentType = response.headers.get("content-type");
      if (contentType && contentType.indexOf("application/json") !== -1) {
        const result = await response.json();
        alert("Lỗi: " + result.message);
        setIsTranslatingDoc(false);
        return;
      }

      // Xử lý tải file về giống hệt lúc xuất file phụ đề
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `translated_${originalFile.name}`);
      document.body.appendChild(link);
      link.click();
      link.parentNode.removeChild(link);
      window.URL.revokeObjectURL(url);
      
    } catch (error) {
      alert('Có lỗi xảy ra khi dịch tài liệu!');
    } finally {
      setIsTranslatingDoc(false);
    }
  };


  // 5. Hàm xuất tệp
  const handleExport = async () => {
    if (!originalFile) return;
    const formData = new FormData();
    formData.append('file', originalFile);
    formData.append('translations', JSON.stringify(translations));

    try {
      const response = await fetch('/api/export', {
        method: 'POST', body: formData,
      });
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `translated_${originalFile.name}`);
      document.body.appendChild(link);
      link.click();
      link.parentNode.removeChild(link);
      window.URL.revokeObjectURL(url);
    } catch (error) {
      alert('Có lỗi xảy ra khi xuất tệp!');
    }
  };

  // --- [MỚI] LOGIC PHÂN TRANG ---
  const indexOfLastItem = currentPage * itemsPerPage;
  const indexOfFirstItem = indexOfLastItem - itemsPerPage;
  // Đây là danh sách các câu sẽ hiển thị trên màn hình hiện tại
  const currentSubtitles = subtitles.slice(indexOfFirstItem, indexOfLastItem);
  const totalPages = Math.ceil(subtitles.length / itemsPerPage);

  const changePage = (pageNumber) => {
    setCurrentPage(pageNumber);
    // Cuộn lên đầu danh sách khi chuyển trang
    document.querySelector('.subtitle-list').scrollTop = 0; 
  };


  return (
    <div className="app-container">
      {/* HEADER ĐÃ ĐƯỢC CHỈNH LẠI CẤU TRÚC */}
      <header className="header">
        <a href="/" style={{ textDecoration: 'none', color: 'inherit' }} title="Về trang chủ">
          <h1>Translator-Toolkit</h1>
        </a>
        <div className="header-actions">
          <input type="file" accept=".srt,.ass,.txt,.docx,.xlsx,.pptx" onChange={handleFileUpload} />
          
          {/* [MỚI] KHU VỰC CHỌN NGÔN NGỮ */}
          {/* KHU VỰC CHỌN NGÔN NGỮ ĐÃ ĐƯỢC TỰ ĐỘNG HÓA */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '5px', background: 'rgba(255,255,255,0.2)', padding: '5px 10px', borderRadius: '4px' }}>
            {/* NGÔN NGỮ ĐẦU VÀO */}
            <select 
              value={sourceLang} 
              onChange={(e) => setSourceLang(e.target.value)}
              style={{ padding: '6px', borderRadius: '4px', border: 'none', outline: 'none', maxWidth: '150px' }}
            >
              <option value="auto">🔍 Tự động phát hiện</option>
              {availableLanguages.map((lang) => (
                <option key={`src-${lang.code}`} value={lang.code}>
                  {lang.name}
                </option>
              ))}
            </select>
            
            <span style={{ fontWeight: 'bold' }}>➔</span>
            
            {/* NGÔN NGỮ ĐẦU RA */}
            <select 
              value={targetLang} 
              onChange={(e) => setTargetLang(e.target.value)}
              style={{ padding: '6px', borderRadius: '4px', border: 'none', outline: 'none', maxWidth: '150px' }}
            >
              {availableLanguages.map((lang) => (
                <option key={`tgt-${lang.code}`} value={lang.code}>
                  {lang.name}
                </option>
              ))}
            </select>
          </div>

          {/* NÚT BẤM LINH HOẠT TRÊN HEADER */}
          {subtitles.length > 0 || (appMode === 'document' && originalFile) ? (
            <>
              <button 
                className="btn btn-warning" 
                // Nếu ở Tab Tài Liệu thì gọi hàm dịch Document, ngược lại gọi hàm dịch Text/Subtitle
                onClick={appMode === 'document' ? handleTranslateDocument : handleAutoTranslate} 
                disabled={isTranslating || isTranslatingDoc}
              >
                {isTranslating || isTranslatingDoc 
                  ? '⏳ Đang xử lý...' 
                  : (appMode === 'document' ? '🚀 Dịch Tài Liệu' : '🤖 Dịch Tự Động')
                }
              </button>

              {/* Chỉ hiện nút Xuất Tệp ở Tab Phụ đề (Vì Tab Tài liệu dịch xong nó tự tải về luôn rồi) */}
              {appMode !== 'document' && (
                <button className="btn btn-success" onClick={handleExport}>
                  📥 Xuất Tệp
                </button>
              )}
            </>
          ) : null}
        </div>
      </header>

      {/* KHU VỰC LÀM VIỆC MỚI (CẤU TRÚC HÀNG NGANG) */}
      <main className="editor-container" style={{ position: 'relative' }}>
        
        {/* NÚT CHUYỂN ĐỔI CHẾ ĐỘ THỦ CÔNG (TABS) */}
        <div style={{ position: 'absolute', top: '-45px', right: '20px', display: 'flex' }}>
           <button 
             onClick={() => setAppMode('text')} 
             style={{ padding: '8px 15px', cursor: 'pointer', background: appMode === 'text' ? '#fff' : '#ddd', border: 'none', borderRadius: '4px 0 0 0', fontWeight: 'bold' }}
           >
             📝 Dịch Văn Bản
           </button>
           <button 
             onClick={() => setAppMode('file')} 
             disabled={subtitles.length === 0} 
             style={{ padding: '8px 15px', cursor: subtitles.length === 0 ? 'not-allowed' : 'pointer', background: appMode === 'file' ? '#fff' : '#ddd', border: 'none', fontWeight: 'bold' }}
           >
             🛠️ Biên Tập Tệp
           </button>
           <button 
             onClick={() => setAppMode('document')} 
             disabled={!originalFile || !['docx', 'xlsx', 'pptx'].includes(originalFile.name.split('.').pop().toLowerCase())} 
             style={{ padding: '8px 15px', cursor: (!originalFile || !['docx', 'xlsx', 'pptx'].includes(originalFile.name.split('.').pop().toLowerCase())) ? 'not-allowed' : 'pointer', background: appMode === 'document' ? '#fff' : '#ddd', border: 'none', borderRadius: '0 4px 0 0', fontWeight: 'bold' }}
           >
             📄 Dịch Tài Liệu
           </button>
        </div>

        {isLoading ? (
          <p style={{ padding: '20px', textAlign: 'center' }}>Đang tải dữ liệu...</p>
        ) : (
          <>
            {/* ========================================= */}
            {/* CHẾ ĐỘ 1: DỊCH VĂN BẢN TỰ DO (GIỐNG GOOGLE) */}
            {/* ========================================= */}
            {appMode === 'text' && (
              <div style={{ display: 'flex', gap: '20px', padding: '20px', height: '100%', flexDirection: 'column' }}>
                <div style={{ display: 'flex', gap: '20px', flex: 1 }}>
                  {/* Ô nhập văn bản gốc */}
                  <textarea 
                    style={{ flex: 1, padding: '20px', fontSize: '18px', borderRadius: '8px', border: '1px solid #ccc', resize: 'none', outline: 'none' }}
                    placeholder="Nhập hoặc dán văn bản cần dịch vào đây..."
                    value={freeTextSource}
                    onChange={(e) => setFreeTextSource(e.target.value)}
                  />
                  
                  {/* Ô hiển thị bản dịch (Chỉ đọc) */}
                  <textarea 
                    style={{ flex: 1, padding: '20px', fontSize: '18px', borderRadius: '8px', border: '1px solid #ccc', resize: 'none', backgroundColor: '#f9f9f9', outline: 'none' }}
                    placeholder="Bản dịch sẽ xuất hiện ở đây..."
                    value={freeTextTarget}
                    readOnly
                  />
                </div>
                
                {/* Nút bấm dịch cho chế độ Văn bản */}
                <div style={{ textAlign: 'center' }}>
                  <button 
                    onClick={handleFreeTextTranslate}
                    disabled={isTranslating || !freeTextSource.trim()}
                    className="btn btn-warning"
                    style={{ padding: '12px 30px', fontSize: '16px' }}
                  >
                    {isTranslating ? '🤖 Đang dịch...' : '🤖 Dịch Ngay'}
                  </button>
                </div>
              </div>
            )}

            {/* ========================================= */}
            {/* CHẾ ĐỘ 2: BIÊN TẬP TỆP (GIAO DIỆN CŨ)       */}
            {/* ========================================= */}
            {appMode === 'file' && subtitles.length > 0 && (
              <div style={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
                <div className="workspace-header">
                  <div>Văn Bản Gốc</div>
                  <div>Bản Dịch</div>
                </div>

                <div className="subtitle-list">
                  {currentSubtitles.map((sub) => (
                    // [MỚI] SỬ DỤNG COMPONENT CON ĐÃ ĐƯỢC TỐI ƯU
                    <SubtitleRow 
                      key={sub.id}
                      sub={sub}
                      initialTranslation={translations[sub.id]}
                      onTranslationChange={handleTranslationChange}
                      isActive={activeId === sub.id}
                      onFocus={setActiveId}
                    />
                  ))}
                </div>

                {/* THANH ĐIỀU HƯỚNG PHÂN TRANG (Giữ nguyên như cũ) */}
                <div className="pagination-controls" style={{
                  display: 'flex', justifyContent: 'space-between', alignItems: 'center', 
                  padding: '10px 15px', background: '#eee', borderTop: '1px solid #ddd'
                }}>
                  {/* ... Nội dung thanh phân trang giữ nguyên ... */}
                  <div>
                    Hiển thị: 
                    <select 
                      value={itemsPerPage} 
                      onChange={(e) => { setItemsPerPage(Number(e.target.value)); setCurrentPage(1); }}
                      style={{ marginLeft: '10px', padding: '5px' }}
                    >
                      <option value={50}>50 dòng/trang</option>
                      <option value={100}>100 dòng/trang</option>
                      <option value={200}>200 dòng/trang</option>
                    </select>
                  </div>
                  
                  <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
                    <button disabled={currentPage === 1} onClick={() => changePage(currentPage - 1)} className="btn">◀ Trước</button>
                    <span style={{ fontWeight: 'bold' }}>Trang {currentPage} / {totalPages}</span>
                    <button disabled={currentPage === totalPages} onClick={() => changePage(currentPage + 1)} className="btn">Sau ▶</button>
                  </div>
                </div>
              </div>
            )}

            {/* ========================================= */}
            {/* CHẾ ĐỘ 3: DỊCH TÀI LIỆU (GIỮ NGUYÊN ĐỊNH DẠNG) */}
            {/* ========================================= */}
            {appMode === 'document' && originalFile && (
              <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: '100%', backgroundColor: '#f9f9f9' }}>
                <div style={{ padding: '40px', textAlign: 'center', backgroundColor: '#fff', borderRadius: '12px', boxShadow: '0 4px 20px rgba(0,0,0,0.08)', maxWidth: '600px', width: '100%' }}>
                  <h2 style={{ marginBottom: '15px', color: '#1a73e8' }}>Dịch Thuật Tài Liệu Chuyên Nghiệp</h2>
                  <p style={{ fontSize: '18px', marginBottom: '30px', color: '#333' }}>
                    Đã tải lên: <strong style={{ color: '#d93025' }}>{originalFile.name}</strong>
                  </p>
                  
                  <div style={{ marginBottom: '30px', padding: '20px', backgroundColor: '#e8f0fe', borderRadius: '8px' }}>
                    <p style={{ color: '#1a73e8', marginBottom: '15px', fontWeight: 'bold' }}>
                      Cài đặt Ngôn ngữ:
                    </p>
                    <p style={{ color: '#555', marginBottom: '20px' }}>
                      Xin hãy đảm bảo bạn đã chọn cặp ngôn ngữ Đầu vào ➔ Đầu ra ở thanh công cụ phía trên trước khi bắt đầu.
                    </p>

                    {/* CẬP NHẬT NÚT BẤM NÀY */}
                    <button 
                      onClick={handleTranslateDocument}
                      disabled={isTranslatingDoc}
                      className="btn btn-warning"
                      style={{ padding: '15px 40px', fontSize: '18px', borderRadius: '8px', boxShadow: '0 2px 5px rgba(0,0,0,0.2)', cursor: isTranslatingDoc ? 'not-allowed' : 'pointer', opacity: isTranslatingDoc ? 0.7 : 1 }}
                    >
                      {isTranslatingDoc ? '⏳ Đang Dịch Tài Liệu (Có thể mất vài phút)...' : '🚀 Bắt Đầu Dịch Toàn Bộ'}
                    </button>
                  </div>
                  
                  <div style={{ color: '#666', fontSize: '14px', lineHeight: '1.6' }}>
                    <p>✔️ Hỗ trợ dịch tự động cho Word, Excel, PowerPoint.</p>
                    <p>✔️ Bảo toàn tuyệt đối lề, font chữ, bảng biểu và hình ảnh.</p>
                    <p>✔️ Hoạt động hoàn toàn Ngoại tuyến (Offline).</p>
                  </div>
                </div>
              </div>
            )}
          </>
        )}
      </main>

    </div>
  );
}

export default App;