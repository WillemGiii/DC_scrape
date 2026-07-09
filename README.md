# Case05 — Dcard 動態爬蟲案例

使用 **SeleniumBase (UC Mode)** 自動登入 Dcard 並繞過 Cloudflare 反爬蟲偵測的實作範例。

---

## 環境建置說明

### 1. Python 版本

- **Python 3.10 以上**（本專案使用 `str | None` 等型別語法，需 Python 3.10+）

### 2. 安裝所需套件

開啟終端機（PowerShell），執行以下指令安裝相依套件：

```bash
pip install seleniumbase python-dotenv
```

| 套件名稱           | 用途說明                                                         |
| ------------------ | ---------------------------------------------------------------- |
| `seleniumbase`     | 基於 Selenium 的自動化測試框架，內建 UC Mode 可繞過反爬蟲偵測    |
| `python-dotenv`    | 從 `.env` 檔案載入環境變數，避免將敏感資訊寫死在程式碼中         |

> **備註**：`seleniumbase` 會自動管理 ChromeDriver 版本，不需手動下載。

### 3. 瀏覽器需求

- **Google Chrome**：請確認已安裝最新版的 Google Chrome 瀏覽器。
- SeleniumBase 的 UC Mode 會自動下載與 Chrome 版本匹配的 ChromeDriver。

### 4. 環境變數設定（`.env` 檔案）

在專案根目錄建立 `.env` 檔案，寫入您的 Dcard 帳號與密碼：

```env
Account=你的Dcard帳號（Email）
Password=你的Dcard密碼
```

> ⚠️ **安全提醒**：`.env` 檔案已被 `.gitignore` 排除，**不會**被推送至 Git 版本庫。  
> 請勿將含有真實帳密的 `.env` 檔案分享給他人或上傳至公開的儲存庫。

### 5. 專案目錄結構

```
Case05_動態爬蟲案例Dcard/
├── .env                        # 環境變數（帳號密碼），需自行建立
├── .gitignore                  # Git 忽略規則
├── Test_Dcard_SB_href_v2.py    # 主程式：Dcard 自動登入（修正版）
├── Test_Dcard_SB_href.py       # 初版：以 href 導航策略登入
├── Test_Dcard_SB_href_debug.py # 除錯版：供排查問題使用
├── debug_fill_login.py         # 除錯用：測試表單填入流程
├── debug_inspect.py            # 除錯用：檢查頁面元素
├── Test_Dcard.ipynb            # Jupyter Notebook 互動式版本
├── chrome_profile/             # Chrome 使用者設定檔（自動產生）
├── outputs/                    # 爬蟲輸出資料
└── downloaded_files/           # 下載的檔案
```

### 6. 執行方式

```bash
python Test_Dcard_SB_href_v2.py
```

### 7. 執行流程說明

程式執行後會依序進行以下步驟：

1. **啟動 UC Mode 瀏覽器** — 自動建立反偵測的 Chrome 實例
2. **開啟 Dcard 首頁** — 導航至 `https://www.dcard.tw/f`
3. **處理 Cloudflare 挑戰** — 自動等待 JS Challenge 或嘗試點擊 Turnstile CAPTCHA
4. **檢查 Cookies 登入狀態** — 若 `chrome_profile/` 中已有有效 Cookies，自動跳過登入
5. **自動填入帳密** — 從 `.env` 讀取帳號密碼並填入登入表單
6. **等待登入完成** — 若自動登入失敗，開放 180 秒供手動操作

### 8. 常見問題排除

| 問題                             | 解決方案                                                  |
| -------------------------------- | -------------------------------------------------------- |
| ChromeDriver 版本不符            | 執行 `pip install -U seleniumbase` 更新套件               |
| Cloudflare 持續攔截              | 刪除 `chrome_profile/` 資料夾後重新執行                    |
| 找不到登入連結                   | 確認 Chrome 已更新至最新版                                 |
| `.env` 讀取失敗                  | 確認 `.env` 檔案位於專案根目錄且格式正確                    |
| `str \| None` 語法錯誤           | 確認 Python 版本為 3.10 以上（`python --version`）         |
