# Changelog

本檔記錄 `sticker-forge` 的版本變更。專案方向、使用方式與路線圖見 [`README.md`](README.md)；架構與打包流程見 [`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md)。

## Unreleased

### 修正

- CLI 的圖片指令（`split`、`export`、`big`、`stickers`、`emoji`、`message`、`preview`、`cleanup` 等）遇到檔案不存在、不是圖片、grid 太小或無法讀寫時，改印一行依語系的錯誤並以結束碼 1 結束，不再丟出 Python traceback。
- `validate`（靜態貼圖）檢查每張圖的 1 MB 上限（LINE Creators Market 規格）。

## v1.0.0

第一個正式版。`docs/WINDOWS_VALIDATION.md` 第四節的 GUI 驗收清單在 `main` 上全部跑完（v1.0.0 驗收紀錄）；LINE Creators Market 手動上傳依 2026-11-03 維護者決定不擋正式版，改為等正式貼圖的獨立項目（`ROADMAP.md`）。

### 新增

- **`--grid 4x4`（16 張、每張 370x320）**：CLI 的 `split`／`export` 與 GUI 的格數下拉都可選 4x4；預設仍是 3x3／8 張，不選就與改版前相同。GUI 選 4x4 時，「選取一組」按鈕與匯入後的預設勾選改用所選格數的張數（16），狀態列顯示「已選前 N 張」。未知的 `grid` 值回傳 `{"error": ...}`（繁中 GUI 顯示中文），不再噴 KeyError。

### 變更

- **`validate`（`validate_line_zip`）新增內容檢查，預設 3x3 的包也適用**：除了尺寸與格式，現在還會擋下空白貼圖、純色／假透明背景、以及 90% 以上為淺色中性色（白、淺灰）的貼圖。已知誤判：全白角色（例如白色小幽靈）會被當成淺色中性內容擋下；遇到時請確認是否真的是全白角色。
- 動態貼圖、pop-up、effect 的影格數錯誤，在繁中 GUI 顯示為中文。
- `examples/slice_line_stickers.py` 改為薄薄一層相容包裝，實作移到 `sticker_forge.grid_tool`。

### 修正

- **匯入損壞或不是圖片的檔案時，GUI 改顯示看得懂的錯誤**：原本狀態列直接顯示 `UnidentifiedImageError: cannot identify image file <_io.BytesIO object at …>`。匯入格線圖、動態貼圖、畫面動畫三個入口都改為依 GUI 語系顯示「無法讀取圖片：檔案已損壞，或不是支援的圖片格式」。
- **存檔失敗（沒有寫入權限、檔案被其他程式鎖住）時，GUI 改顯示看得懂的錯誤**：原本顯示 `PermissionError: [Errno 13] …`；所有匯出按鈕與單張 PNG 存檔都改為依語系說明原因與檔案路徑，並建議改存其他資料夾或關閉佔用檔案的程式。
- **英文介面下，每張貼圖的文字／動作欄位與放大預覽的關閉鈕，無障礙名稱改跟著語系切換**：原本固定是中文「文字」「動作」與英文「close」，螢幕閱讀器與 UI 自動化讀到的語言和畫面不一致。

## v0.23.0

### 新增

- **多幕色與自訂幕色（概念移植上游 `line-sticker-studio` #81）**：幕色從綠／洋紅擴成綠、洋紅、藍、青、黃五支具名色，另可指定自訂 `#RRGGBB`。去背分數不再為每個顏色各寫一段，改為「key 佔的通道裡最弱的一支 − 其餘通道裡最強的一支」，純度判準與去溢色照同一組通道展開；綠幕與洋紅幕輸出與改版前逐像素相同（有釘住輸出的回歸測試）。
  - CLI：所有 `--chroma-key`／`--key-name` 接受具名色或 `#RRGGBB`。
  - GUI：背景色下拉新增藍、青、黃與「Custom…」（旁邊出現色碼欄位）。
  - 黑、白、灰與不夠飽和（其他通道太亮）的自訂色會被擋下並說明原因，避免選了卻什麼都沒去背。
  - 不移植上游的瀏覽器端匯入偵測／補邊／Worker prompt 部分（本專案無對應層）。

### 修正

- `#RRGGBB` 解析拒絕正負號與空白：`#-1FF00` 先前會被當成自訂幕色放行，色碼原樣寫進 prompt；`parse_hex_color("-1-1-1")` 也會回傳負值 RGB。
- `validate`（含 `--emoji`／`--signal`／`--big`／`--popup`／`--effect`）遇到非 ZIP 檔、損毀圖片、或 `signal_manifest.json` 不是 JSON 物件時，改為回報錯誤並 exit 1，不再噴 traceback。
- 動態貼圖、pop-up、effect 匯出時，若連續相同影格被 Pillow 合併到不足 5 格（例如 5 格輸入中有 4 格相同），改為丟出明確錯誤；先前會成功輸出 LINE 會退件的 APNG。
- GUI 匯入動態貼圖／畫面動畫時套用「白色描邊」選項（先前被略過，CLI 有套用）。
- GUI 自訂幕色未填滿 6 碼時清空 prompt 面板，空白 prompt 不複製，避免拿舊色碼的 prompt 去生圖。
- GUI 自訂幕色被擋下時（例如灰色 `#808080`）也清空 prompt 面板；先前錯誤訊息出現了，面板卻還留著上一個顏色的 prompt 可以複製。輸入已不可能成為色碼（例如 `#-1FF00`、少了 `#` 的 `FF8000`）時改為說明正確格式，不再沿用前一則錯誤；改回可用的色碼後，錯誤訊息會清掉。較慢回來的舊 prompt 不再蓋過較新的輸入。
- `validate` 遇到不存在或打不開的檔案時回報 `cannot open ZIP file` 並 exit 1，不再噴 traceback。
- GUI 先匯入 grid、之後才換背景色再去背時，每張貼圖左右兩側會留下不透明色條（顏色是匯入當下選的背景色）。原因是切圖把格子補到 LINE 尺寸時用匯入當下的色鍵補邊，之後換色去背就去不掉。改用透明補邊；CLI 切圖與去背用同一個色鍵，不受影響。

### 維護

- 依賴宣告跟上現行版：`setuptools>=84.0.0`、`wheel>=0.48.0`、`packaging>=26.3`、
  `pyinstaller>=6.22.2`。每月依賴檢查自 8/15 起因這四筆落後而紅燈，本次補上後轉綠；
  121 個測試在本機通過，EXE 打包由 CI 的 Windows EXE job 驗證。
- 開發依賴 `pytest>=9.2.0`：每月依賴檢查 11/1 因 pytest 9.2.0 未審而紅燈；在乾淨 venv 以
  9.2.0 跑全部測試（把 `PytestDeprecationWarning` 當錯誤）253 個通過。只影響測試環境，不進打包。

## v0.22.0

- **GUI 進階去背調整**：「去背強度」下方新增摺疊的「進階去背調整」面板，可個別調 `hard`／`soft`／`minKey`／`maxOther`／`dominance`／`erode`，並即時顯示換算出的去溢色力度。**預設收合且未啟用**，要勾「使用自訂參數」才生效，一般使用者不會碰到。
  - 這也讓 v0.20.0 移植進來的 `make_chroma_tune()` 與漸層去溢色**第一次能從打包好的程式使用**——先前只有 Python API 進得去，等於是 binary 裡的死碼。
  - 滑桿預設值由 Python core 經 `bootstrap().tuneProfiles` 提供，preset 數值仍只定義在 `spec`，不在 JS 複製一份。
  - `soft` 不得大於 `hard`（會讓 alpha 漸層反向），超過會自動夾住並提示。
  - 「重設為目前強度」把滑桿拉回目前選的 preset。
- **bridge**：`webapi._tune_option()` 接受 preset 名稱或 GUI 傳來的 camelCase 自訂 profile，轉成 Python core 的欄位名。
- **測試**：`pytest` 121 passed，新增自訂 profile 轉換、`bootstrap` preset 輸出、自訂參數確實改變去背結果，以及 GUI 面板契約（預設收合／未啟用、preset 來自 core、soft 夾住）。

## v0.21.0

- **上游更新自動排程檢查**：新增 `tools/check_upstream_commits.py` 與每週一 11:00（Asia/Taipei）執行的 `upstream-check` workflow。本 repo 與上游 `yazelin/line-sticker-studio` **沒有共同 git history**（概念上的 fork、Python 重寫），無法直接 merge，因此檢查器只回答「有沒有還沒看過的上游 commit」，不代為判斷是否該移植——那是人的決定。已看過的進度記在 `tools/upstream_baseline.json`。
  - 全部落在 Worker／PWA shell／行銷素材等本專案依規則不可能有的區域的 commit 會歸類為 known-irrelevant 收在摺疊區，降低雜訊；只要有需要 review 的 commit 就讓 workflow 失敗，避免被忽略。
- **白色描邊與陰影（移植上游 `applyOutlineAndShadow`）**：新增 `decorate.apply_outline_and_shadow()`，提供 `none`／`simple`（白邊）／`fancy`（白邊＋羽化＋陰影）。白色描邊是聊天貼圖的經典外觀，也讓深色角色在 LINE 深色聊天主題下仍清楚可見。先前只能在 prompt 裡請 AI「畫白色描邊」，結果不可靠；改在本機後製處理。
  - CLI：所有產生貼圖的指令新增 `--outline {none,simple,fancy}`（預設 `none`，不改變既有行為）。
  - GUI：新增「白色描邊」下拉，中英文皆有。
- **測試**：`pytest` 116 passed，新增描邊幾何／羽化／陰影方向／參數驗證，以及上游檢查器的分類、報告、GITHUB_OUTPUT 與 workflow 契約測試。

## v0.20.0

- **去背 tune 系統完整化（移植上游 `line-sticker-studio` 1b94d69）**：`ChromaTuneProfile` 補上 `mode`（`strict`／`continuous`）與 `erode`，新增 **`continuous` 連續清理 preset**（不看 pure-key、只依 key score 判定，專治 AI 生圖那種帶光暈／褪色的不純綠幕——`strict` 會整片留下來變成 LINE 退件主因），`aggressive` 依上游改為 `erode=1`。
- **邊緣侵蝕（erode）**：對「接觸全透明鄰居的半透明像素」做侵蝕，只有 `aggressive` 與自訂 profile 會啟用；其餘 preset 保留半透明邊緣，避免鋸齒狀輪廓。
- **自訂 tune profile**：新增 `make_chroma_tune()`（可只覆寫部分欄位，其餘沿用 preset；含 soft≤hard／erode≥0／mode 合法性驗證）與 `chroma_despill_strength()`。
- **漸層去溢色（despillStrength）**：比 `balanced` 更保守的**自訂** profile 會自動降低去溢色力度（最低 0.65），避免「保守的 matte 卻仍粗暴改寫邊緣顏色」。四個 preset 一律 1.0（與上游一致）。
- **來源透明度修正**：去背後的 alpha 改為 `key_alpha × 來源 alpha`，半透明來源（例如 APNG 影格）不會再被去背變得比原本更不透明。
- **CLI／GUI**：所有 `--tune` 選項改由 `CHROMA_TUNE_NAMES` 產生（自動含 `continuous`）；GUI「去背強度」下拉補上「連續清理（背景優先）」，中英文皆有。
- **測試**：`pytest` 98 passed，新增 strict vs continuous、來源 alpha 合成、erode 侵蝕、自訂 profile 去溢色力度與驗證錯誤等回歸測試。

## v0.19.0

- **去背去溢色修正（移植上游 `line-sticker-studio` 1b94d69）**：先前 despill 會套用到**每一個**保留下來的像素，導致藍色、紅色等不偏 key 色的前景被硬拉綠／洋紅通道（藍→帶綠、紅→橘、藍在洋紅底下→黑）。改為只對「確實偏向 key 色」的像素（`_key_score > 0`，即綠／洋紅溢色邊緣）去溢色，非 key 前景維持原色；背景去除行為不變。新增前景保色回歸測試，`pytest` 93 passed。
- **依賴維護自動化**：新增每週 Dependabot（pip／GitHub Actions）、每月直接依賴 freshness 檢查，以及 Python 3.11–3.14／Windows exe CI。
- **低風險自動合併**：`pytest`／`packaging`／`setuptools`／`wheel` 與 GitHub Actions minor／patch 經 trusted-base 分類、綁定 head SHA 政策 check、完整 CI、序列化 rebase gate 後自動核准並 squash merge；`Pillow`／`pywebview`／`PyInstaller`、未知範圍與所有 major 維持人工審查。
- **依賴基線更新**：以最新穩定版 Pillow 12.3.0、pytest 9.1.1、packaging 26.2、pywebview 6.2.1、PyInstaller 6.21.0、setuptools 83.0.0、wheel 0.47.0 完成本機 92 tests、PyInstaller 與 exe smoke。
- **Windows CLI code page 修正**：非 UTF-8 Windows console 輸出繁中 help 時不再因 `UnicodeEncodeError` 閃退；保留目前 code page 並替換無法表示的字元，英文可用 `--lang en` 完整顯示。
- **GUI 英文啟動修正**：修正 `sticker-forge.exe --lang en` 仍被前端預設值覆蓋成繁中的問題；初始語系改以 Python bridge 為準並補回歸測試。
- **GUI 版面修正**：匯出工具列改為自動換行，移除一般 Windows 視窗寬度下的水平溢位。
- **Windows 實機驗收**：新增 `docs/WINDOWS_VALIDATION.md`，定義 GitHub Release 資產、Computer Use GUI、檔案匯出與 LINE Creators Market 的 `PASS`／`FAIL`／`BLOCKED` 流程。
- **LINE 抽驗包產生器**：新增 `examples/create_line_trial_packs.py`，用非侵權範例素材一次產生靜態、Big、emoji、訊息、動態、pop-up、effect 的 LINE ZIP，並跑本機 validator，方便後續手動上傳 LINE Creators Market 抽驗。
- **送審文件補齊**：`docs/LINE_SUBMISSION.md` 補上 Big、pop-up、effect 類型與抽驗包流程。

## v0.18.0

- **Pop-up / effect GUI**：桌面 GUI 新增「匯入畫面動畫」、「匯出 pop-up」、「匯出 effect」，可用靜態 3x3 grid 搭配同數量 480x480 APNG 畫面動畫輸出 LINE pop-up / effect stickers。
- **Webview bridge**：新增 `prepare_screen_animations()`、`export_popup()`、`export_effect()`，GUI 與 CLI 共用同一套 Python exporter。
- **GUI 驗證狀態**：預覽區會顯示畫面動畫數量；只有選取 8/16/24 張靜態貼圖且動畫數量相同時才允許匯出 pop-up / effect。
- **測試**：`python -m pytest` 更新為 73 passed，涵蓋 screen animation APNG 準備與 GUI bridge pop-up / effect ZIP。

## v0.17.0

- **LINE pop-up stickers**：新增 `popup` CLI 指令，使用靜態 3x3 grid 搭配 8/16/24 個動態 GIF/APNG，輸出靜態貼圖、480x480 APNG pop-up images、`popup-main.png`、`main.png`、`tab.png` 與 README。
- **LINE effect stickers**：新增 `effect` CLI 指令，輸出 480x480 APNG effect images 與同套靜態貼圖結構。
- **Pop-up / effect validator**：新增 `validate --popup` 與 `validate --effect`，檢查張數、檔名、尺寸、APNG 影格數、透明背景與 ZIP 結構。
- **正式版門檻**：文件明確把 `v1.0.0` 留給手動 LINE 上傳抽驗、GUI smoke、Windows exe 發行檢查與文件一致性覆核完成後。

## v0.16.0

- **LINE Big Stickers**：新增 `big` CLI 指令與 GUI「匯出 Big Stickers」按鈕，輸出 396x660 貼圖圖檔、main.png、tab.png 與 README。
- **Big Sticker validator**：`validate --big` 以 LINE Big Stickers 尺寸檢查 ZIP。
- **官方規格依據**：依 LINE Creators Market Big Stickers guideline 補文件與決策紀錄；pop-up / effect stickers 留待下一輪 APNG 規格實作。

## v0.15.0

- **Signal manifest pack**：`platform --target signal` 會輸出 512x512 PNG、`cover.png`、`signal_manifest.json` 與 README，manifest 含 title、author、cover、每張貼圖檔名與 emoji 指派。
- **Signal validator**：`validate --signal` 檢查 Signal ZIP 的 manifest、cover、貼圖尺寸、透明背景、檔名與 emoji 指派。
- **CLI metadata**：`platform` 新增 `--title`、`--author`、`--emoji`；GUI 多平台匯出會沿用套組標題與作者欄位。

## v0.14.0

- **使用者指南**：新增 [`docs/USER_GUIDE.md`](docs/USER_GUIDE.md)，整理 exe 啟動、LINE 靜態貼圖、emoji、訊息貼圖、動態貼圖、多平台匯出、常見問題與手動送審邊界。
- **可重現範例素材**：新增 [`examples/create_sample_assets.py`](examples/create_sample_assets.py)，本機產生非侵權 3x3 grid 與 8 個 GIF 測試素材；`examples/generated/` 與輸出 ZIP 不進版控。
- **範例 CLI 流程**：[`examples/README.md`](examples/README.md) 補齊 export、emoji、message、animated 與 validate 指令。

## v0.13.1

- **GUI 匯出錯誤顯示**：pywebview bridge 回傳 `error` 時，HTML GUI 會顯示錯誤訊息，不再停在「匯出中」。
- **文件同步**：README、README.en、NOTICE、DEVELOPMENT、REVIEW 與 agent 指引同步到 v0.13.1 現況。
- **Source cleanup**：移除不再使用的 upstream vendored reference source；保留 MIT attribution、外部 fork 連結與 git history。

## v0.13.0

- **動態貼圖改為「匯入多個動態 GIF」＋GUI**：匯入 8／16／24 個動態 GIF/APNG（每個一張），逐格去背、resize 到 <=320x270（一邊 >=270），轉 APNG（5-20 影格），外加動畫 main 240x240 與靜態 tab 96x74。
- GUI 新增「匯入動態貼圖」與「匯出動態貼圖」；動態模式下會擋下靜態匯出。
- CLI：`sticker-forge animated a.gif b.gif ... -o out.zip`。

## v0.12.0

- **LINE 動態貼圖匯出（CLI 首版）**：依官方規格產出 APNG 動態貼圖包（<=320x270、5-20 影格、動畫 main + 靜態 tab）。

## v0.11.0

- **LINE 訊息貼圖匯出**：支援 8／16／24 張、貼圖 max 370x320、不預留邊距、main 240x240 + tab 96x74。
- GUI 新增「匯出訊息貼圖」；CLI：`sticker-forge message <grid...> -o out.zip`。

## v0.10.0

- **LINE 原創貼圖 emoji 匯出**：8-40 張、180x180 PNG 透明、檔名 `001.png...`，外加 96x74 聊天縮圖。
- GUI 新增「匯出 LINE emoji」；CLI：`sticker-forge emoji <grid...> -o out.zip --thumb 1`、`validate --emoji`。

## v0.9.0

- **主題預設包**：提供療癒白熊、上班族貓、情侶小熊、節慶祝福等主題，填入角色／主題／語氣／風格與 8 句文字＋8 動作。
- **套組標題／作者（GUI）**：GUI 可填 LINE 套組標題與作者，寫進 ZIP 內 README。

## v0.8.0

- **更大的 LINE 套組**：支援 8／16／24／32／40 張，透過多個 3x3 grid 累積貼圖池。
- **自選主圖／聊天標籤**：可指定 `main.png` 與 `tab.png`。
- **貼圖排序**：每張可調整順序，決定 `01...NN` 輸出順序。
- CLI：`sticker-forge export grid1.png grid2.png -o out.zip --select 1,...,16 --main 2 --tab 3`。

## v0.7.0

- **多平台匯出**：支援 Telegram（512 PNG）、WhatsApp（512 WebP + 96 tray）、Discord（320 PNG）、Signal（512 PNG）尺寸與格式。
- GUI 可選平台匯出；CLI：`sticker-forge platform <grid> -o out.zip --target telegram`。

## v0.6.0

- **單張放大檢視**：點貼圖縮圖可放大檢查透明背景。
- **單張去背／還原**：可對單張去背或還原；全部去背與單張去背都從原始切圖計算，避免重跑疊加髒邊。

## v0.5.0

- **UI 收斂成一套**：桌面 GUI 從 tkinter 改為 pywebview 原生視窗載入 HTML 介面，切圖、去背、匯出與 prompt 全部由本機 Python core 處理。

## v0.4.0

- **Prompt 下拉建議**：角色、主題、語氣、風格、語言與 8 句文字、8 個動作欄位提供下拉建議，並支援中英文語系切換。

## v0.3.0

- **拖放匯入**：本機 HTML 工作台可直接拖放 3x3 圖。
- **Windows icon**：GUI / CLI exe 使用 `packaging/icon.ico`。
- **Legacy 清理**：移除 legacy Cloudflare/Gemini 後端、campaign-checker CI，以及後續不再使用的 upstream vendored reference source；保留外部 fork 來源連結與 attribution。

## 2026-07-07 一致性修正

- **切圖尺寸**：`split_grid` 不再要求邊長可被 3 整除，改向下取整丟餘數，最常見的 1024x1024 AI 生圖在 CLI / GUI / web 都能處理。
- **`--key-color`**：從 `export` / `stickers` / `preview` 移除死參數，保留在 `cleanup`。
- **web 去背 despill**：`app/app.js` 對齊 Python 的 despill，三入口去背輸出一致。
- **打包驗證**：實測 PyInstaller build，GUI `--smoke`、CLI export/validate、bundle 資源皆通過；`python -m sticker_forge.cli` 補上 `__main__` guard。
- **匯出預設去背**：`export` / `stickers` / `preview` 改為預設去背；需要保留實心底色時改用 `--keep-background`。
- **validate 檢查透明背景**：`validate` 會標記完全不透明的貼圖，擋下常見 LINE 退件原因。
