# Project Review（2026-08-09 基線，2026-11-21 增補獨立覆核）

## 2026-11-21 獨立覆核

範圍：`main` `cc4cbb3`（v1.0.0 之後沒有程式改動）的 CLI、validator、去背與上游 #82–#86。覆核者：Claude（Opus 5.5），沒有參與先前的實作。整體結論不變：local-first 邊界成立，核心處理與 GUI 的錯誤處理健全；這輪找到的都是 CLI 與 validator 的邊角。

| 問題 | 嚴重度 | 重現 | 狀態 |
| --- | --- | --- | --- |
| CLI 圖片指令（`split`、`export`、`big`、`stickers`、`emoji`、`message`、`preview`、`cleanup`）遇到檔案不存在、非圖片改名 `.png`、grid 太小時丟出 Python traceback（GUI 在 `b87f34f` 已處理，`validate` 也已處理，CLI 其餘指令沒有） | P2 | `sticker-forge split missing.png -o out` | 已修 `29a76b1`（2026-11-21）：stderr 一行依語系的錯誤、指出是哪個檔、結束碼 1 |
| 靜態 `validate` 不檢查 LINE 的單張 1 MB 上限；帶大型附加 chunk 的 PNG 尺寸、透明、內容檢查全過 | P3 | 在 `01.png` 加 1 MB 的 tEXt chunk 再 `validate` | 已修 `29a76b1`（2026-11-21） |
| 測試缺口：指定 `key_color` 的 tolerance 距離、多餘 PNG 檢查，各自改壞都沒有測試會紅 | P3 | mutation（見下） | 已修 `29a76b1`（2026-11-21）：各補一個測試，改壞後會紅 |
| 上游 #82–#86（LINE 特輯活動檢查改走 gemini-web、活動資料） | — | — | 全數不採用：本 fork 沒有活動層，gemini-web 走個人 Gemini 網頁帳號（`docs/DECISIONS.md` 2026-11-21） |

Mutation（暫時改壞、跑相關測試、還原）：不透明判斷、淺色無彩色、安全區覆蓋率、尺寸檢查、1 MB 檢查、CLI 讀圖錯誤處理改壞時各有測試失敗；多餘 PNG 檢查與 tolerance 原本沒有測試會紅，已補。

文件事實抽查：靜態貼圖 370×320、主圖 240×240、標籤 96×74、單張 1 MB、ZIP 60 MB 與 LINE emoji 180×180、8–40 張、ZIP 20 MB，對過 LINE Creators Market 官方製作規範（`creator.line.me/en/guideline/sticker/`、`/emoji/`），與 `spec.py`／`exporter.py` 相符。CI 矩陣 Python 3.11–3.14 與 `.github/workflows/ci.yml` 相符。`v1.0.0` Release 與兩個資產存在（`gh release view`），`pyproject.toml` 為 1.0.0。

需要再驗證：LINE 規範寫「色彩模式 RGB」，`validate` 不檢查 PNG 色彩模式（灰階＋alpha 的 PNG 會過）；本專案匯出一律 RGBA，只影響使用者自備的 ZIP。平台是否拒收灰階 PNG 沒有實測，等 LINE 手動上傳抽驗時一併確認。


## 結論

`sticker-forge` 的 Python core、CLI、pywebview GUI 與 Windows onedir 打包架構一致，
local-first 邊界仍然成立：不架 hosted backend、不代管 AI API、不上傳使用者圖片、
不自動送 LINE 審核。

本輪（`v0.19.0`–`v0.22.0`）把上游 `yazelin/line-sticker-studio` 的 chroma tune 系統
整套移植完成、補上白色描邊／陰影後製，並把上游更新檢查自動化。自動化測試
121 passed，Windows 打包與打包後 exe 抽驗通過。

當時還不能切 `v1.0.0`；2026-11-04 完整 GUI 匯出矩陣跑完、LINE 手動上傳依維護者決定
改為不擋正式版後，已切 `v1.0.0`（見「發行判定」）。發行面另有一個問題：GitHub 上
`v0.18.0`–`v0.21.0` 都不在遠端（本機 tag 完好），詳見「尚未通過」。

## 本輪實證

- `HEAD`、`origin/main` 與 `v0.22.0` 同步於 `006aee2`。
- Python 3.14：`python -m pytest` **121 passed**。
- `node --check app/app.js`、`git diff --check` 通過。
- `packaging/build-windows.ps1` 通過：121 tests、PyInstaller、GUI `--smoke`、CLI help。
- 打包後 exe 抽驗：`--tune {safe,balanced,aggressive,continuous}`、
  `--outline {none,simple,fancy}` 都在；`_internal/app` 內含進階面板的
  HTML／JS／CSS 資源。
- 去背修正以合成圖與像素差驗證：
  - despill gating——藍 `(30,60,220)`、紅 `(220,40,40)` 前景保色，背景仍去除。
  - strict vs continuous——霧狀綠幕在 `balanced` 殘留（kept 20%），
    `continuous`／`aggressive` 清乾淨（kept 19%）。
  - 來源 alpha 合成——半透明紅前景維持 alpha 128，不再被拉成 255。
  - erode——12 個 partial-alpha fringe 像素在 `erode=1` 歸零，角色不受損。
- 描邊 CLI 端到端：`--outline fancy` 的 `01.png` 白色不透明像素 1527 → 20122，
  且 `validate` 仍回報 `OK`（背景維持透明，未違反 LINE 規格）。
- GUI 進階面板實機驗證：bridge 供 4 個 preset、預設未啟用、啟用後送出完整自訂
  profile、`soft=0.39/hard=0.12` 正確夾成 `0.12`、無水平溢位、滑桿吃到
  `balanced` 值（0.25 / 0.05 / 50 / 110 / 1.70 / 0）。
- 自訂 profile 確實改變結果（同一張霧狀綠幕）：`balanced` 保留 14.0%、
  寬鬆自訂 12.9%、保守自訂 34.6%——是 preset 到不了的範圍。
- [Upstream check run 31269260345](https://github.com/SanHsien/sticker-forge/actions/runs/31269260345)
  已在 GitHub 實際執行並成功；workflow 以 `Upstream commit check` 註冊為 active。
- 上游檢查器以「把 baseline 倒退 12 個 commit」實測：正確把 `1b94d69`
  列入需 review，並把 worker／campaigns／PWA 的 commit 歸入 known-irrelevant。

## 本輪修復

| 問題 | 嚴重度 | 修復 |
| --- | --- | --- |
| despill 套用到每個保留像素，非 key 前景被硬拉通道（藍→帶綠、紅→橘、藍在洋紅底下→黑） | P1 | `12cc80c`（`v0.19.0`）改為只對 `_key_score > 0` 的偏 key 像素去溢色。 |
| partial-alpha 分支直接覆寫 alpha，忽略來源透明度；半透明 APNG 影格會變得更不透明 | P1 | `007408b`（`v0.20.0`）改為 `key_alpha × 來源 alpha` 合成。 |
| 不純綠幕（AI 生圖的光暈／褪色背景）在 strict 模式整片保留，是 LINE 退件主因 | P1 | `007408b`（`v0.20.0`）新增 `continuous` preset。 |
| 上游更新只靠人工想到才看 | P2 | `9d0bd44`（`v0.21.0`）新增每週 `upstream-check` workflow 與 baseline。 |
| 深色角色在 LINE 深色聊天主題下看不清；prompt 要求白色描邊不可靠 | P2 | `9d0bd44`（`v0.21.0`）新增本機描邊／陰影後製。 |
| `make_chroma_tune()` 與漸層去溢色在出貨 exe 中無使用者路徑（死碼） | P2 | `006aee2`（`v0.22.0`）新增 GUI 進階去背面板。 |
| 匯入損壞檔或改名成 .png 的非圖片時，GUI 狀態列直接顯示 `UnidentifiedImageError … <_io.BytesIO …>`（2026-11-04 v1.0.0 GUI 驗收時發現） | P2 | `b87f34f`（2026-11-04，`v1.0.0`）三個匯入入口改為依語系顯示可理解的錯誤。 |
| 存檔目標沒有寫入權限或被鎖住時，GUI 直接顯示 `PermissionError: [Errno 13] …`（同上發現） | P2 | `b87f34f`（2026-11-04，`v1.0.0`）所有匯出與 PNG 存檔改為依語系說明原因與路徑。 |
| 英文介面下貼圖文字／動作欄位的無障礙名稱仍是中文，放大預覽關閉鈕固定英文 `close`（同上發現） | P3 | `b87f34f`（2026-11-04，`v1.0.0`）改由 `data-i18n-aria` 隨語系切換。 |

## 尚未通過

### P1：GitHub 上只有 `v0.22.0` 起的 tag 與 Release

`git ls-remote --tags origin` 與 GitHub Releases API 只回報 `v0.22.0`、`v0.23.0`（2026-11-03 發佈）與 `v1.0.0`（2026-11-04 發佈）；
`v0.18.0`–`v0.21.0`（以及更早的 `v0.1.0`–`v0.17.0`）都不在遠端。本機 23 個 tag（含 `v0.22.0`，其中 22 個舊 tag 不在遠端）
雖存在，但 2026-10-26 實測顯示本機 `v0.1.0`–`v0.21.0`（甚至 `v0.22.0`）指向的
commit 都不是 `origin/main` 的祖先，與 `origin/main` 無共同祖先（可透過
`git merge-base v0.21.0 origin/main` 無輸出重現）。若照字面補推 tag 會將一串無關的
孤兒歷史推上 GitHub。

此項已列為刻意不做（見 `ROADMAP.md`「刻意不做」補推舊 tag 項目），版本紀錄以
`CHANGELOG.md` 為準，不再嘗試補推。不應對外宣稱這些版本「在 GitHub 有正式 Release」。

### P2：LINE Creators Market 平台抽驗仍未完成（不擋 `v1.0.0`）

本機 validator 不能代替 LINE 平台判定。靜態、Big、emoji、訊息、動態、pop-up、
effect 都要以非侵權抽驗包（`python examples\create_line_trial_packs.py`）手動
上傳；動態、pop-up、effect 還要確認 APNG 播放、循環與平台預覽。2026-11-03 維護者
決定這項不再擋 `v1.0.0`，改等正式貼圖後執行（`ROADMAP.md`、`docs/DECISIONS.md`）。

### ~~P2：完整 GUI 匯出矩陣仍待真實檔案對話框驗證~~（已解決）

2026-11-03（v0.23.0）與 2026-11-04（v1.0.0）以 agent-desktop 操作真實按鈕與原生
存檔對話框，第四節矩陣全部跑完並寫出 ZIP 驗證；紀錄見
[`docs/WINDOWS_VALIDATION.md`](docs/WINDOWS_VALIDATION.md)。驗收中發現的三個問題由 `b87f34f` 修復。

### P2：WebView2 與 Windows 安全提示是外部環境 gate

少數 Windows 10/11 可能缺 WebView2 Runtime；SmartScreen、Defender 或 runtime
安裝提示不能由自動測試代替，須由維護者在旁監督並記錄 `PASS`／`FAIL`／`BLOCKED`。

### P2：guarded merge 尚待第一個真實低風險 Dependabot PR

分類器、workflow 契約、遠端 CI 與無 PR queue 的安全退出都可自動驗證，但實際
label、head-bound policy check、自動核准與 squash merge 必須等 Dependabot 提出
符合政策的 minor／patch PR 後才能取得端到端證據。

### P2：CLI 無自訂 tune 逃生口（刻意）

自訂 profile 目前只有 GUI 進階面板與 Python API 能用。CLI 的價值在可重現的
腳本化，逐張視覺微調本來就該在 GUI 做。若日後有腳本化需求，加單一
`--tune-json`，不要加六個旗標。

## 發行判定

- 下一個 patch／minor：本機驗證與打包已足夠，但需先解決上面的 Release／tag
  問題，確保發行歷史一致。
- `v1.0.0`：完整 GUI 匯出矩陣（2026-11-04 跑完）與 Release 資產驗證通過後發布；
  LINE Creators Market 七種類型手動上傳依 2026-11-03 維護者決定不擋正式版。

## 不做

- 不新增 hosted backend、Cloudflare Worker、Turnstile、quota 或 Gemini proxy。
- 不提交 API key、使用者圖片、生成 ZIP 或暫存資料。
- 不宣稱 LINE 官方、LINE 認證或保證上架通過。
- 不做 LINE Creators Market 自動上架或自動送審。
- 不移除 MIT 授權與原作者 attribution。
