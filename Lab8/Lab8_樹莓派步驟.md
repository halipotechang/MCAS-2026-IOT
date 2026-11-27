# Lab8 樹莓派實驗步驟

流程：Colab 訓練模型 → Mac 準備測試圖 → 用 git 傳到樹莓派執行 → 取回結果圖 → 更新報告並 push

> 模型 `mnist_model.tflite` 和測試圖 `image.jpg` 已經放在 repo 的 `Lab8/` 裡，樹莓派 `git clone` 或 `git pull` 下來就能直接跑，不用另外傳檔。
> Mac 連樹莓派使用 `~/.ssh/config` 裡的 `raspberrypi` 別名（帳號 `n97141572`），不用輸入 IP。

---

## 一、Colab 訓練模型（Mac）✅ 已完成

1. 從 GitHub 下載 `Lab8/Lab8 Homework/Lab8_N97141572.ipynb`，上傳到 Colab。
2. 選「執行階段 → 全部執行」，跑完後會自動下載 `mnist_model.tflite`。
3. 選「檔案 → 下載 → 下載 .ipynb」，這份帶有執行結果，之後產生報告要用。
4. 模型已放在 `Lab8/mnist_model.tflite` 並 push。

## 二、準備測試圖（Mac）

5. Mac 沒有小畫家，用瀏覽器打開 **https://jspaint.app**（網頁版小畫家）。
6. 選**最粗的筆刷**，以**白底黑字**寫一個數字，盡量寫大。
   - 數字要寫得**標準、封口**。例如 8 要畫兩個封閉的圓圈；如果上面的圈沒封口，很容易被認成 5。
   - 不用畫在正中間，`predict.py` 會自動裁切並置中。
7. 選「File → Save As」，格式選 **JPEG**，存成 `image.jpg`，覆蓋 repo 裡的 `Lab8/image.jpg`。
8. push 上 GitHub：

   ```bash
   cd ~/Documents/NCKU/MCAS-2026-IOT
   git add Lab8/image.jpg
   git commit -m "Update Lab8 test image"
   git push origin main
   ```

## 三、在樹莓派上執行

9. 登入樹莓派：

   ```bash
   ssh raspberrypi
   ```

10. 取得最新的 repo：

    ```bash
    # 第一次：clone 下來
    git clone https://github.com/halipotechang/MCAS-2026-IOT.git ~/MCAS-2026-IOT

    # 之後：更新到最新
    cd ~/MCAS-2026-IOT && git pull
    ```

    > 如果 repo 是 private，clone 時需要輸入 GitHub 帳號和 Personal Access Token（不是登入密碼）。

11. 第一次執行要先建立環境（之後只需要 `source venv/bin/activate`）：

    ```bash
    cd ~/MCAS-2026-IOT/Lab8
    python -m venv venv
    source venv/bin/activate
    pip install numpy opencv-python-headless ai-edge-litert
    ```

    > `venv/` 已經寫在 `.gitignore` 裡，不會被 commit。

12. 執行預測（檔名有空格，要加引號）：

    ```bash
    python "Lab8 predict.py"
    ```

    執行前用 `ls` 確認資料夾內容：

    ```
    ~/MCAS-2026-IOT/Lab8/
    ├── venv/
    ├── Lab8 predict.py
    ├── mnist_model.tflite
    └── image.jpg
    ```

    > 一定要在 `Lab8/` 資料夾裡執行。程式用相對路徑讀模型和圖片，在別的資料夾執行會找不到檔案。

13. 確認終端機有印出：

    ```
    預處理與標籤影像已儲存至 image_processed.png (大小: 280x360)
    辨識結果: X (信心度: XX.XX%)
    ```

    同一個資料夾裡會多出 **`image_processed.png`**。

14. **把終端機畫面截圖**，作為報告附圖的備用。
15. 如果辨識錯誤：回到第 6 步重畫，push 之後在樹莓派 `git pull`，再跑一次。不用重新訓練模型。

## 四、取回結果圖（Mac）

16. 在 Mac 把結果圖抓回來，同時改名放進繳交資料夾：

    ```bash
    cd ~/Documents/NCKU/MCAS-2026-IOT
    scp raspberrypi:~/MCAS-2026-IOT/Lab8/image_processed.png "Lab8/Lab8 Homework/Lab8_N97141572.png"
    ```

## 五、更新報告並 push（Mac）

17. 用 Colab 的結果和樹莓派圖重新產生 PDF（需要先 `pip install reportlab`）：

    ```bash
    python Lab8/build_report.py ~/Downloads/<下載的 notebook>.ipynb \
      "Lab8/Lab8 Homework/Lab8_N97141572.pdf" \
      --pi "Lab8/Lab8 Homework/Lab8_N97141572.png"
    ```

18. 打開 PDF 讀一遍，把「觀察」和「心得」改成自己的話。
19. commit 並 push：

    ```bash
    git add "Lab8/Lab8 Homework/"
    git commit -m "Add Lab8 Raspberry Pi result and final report"
    git push origin main
    ```

---

## 檔名對照

| 用途 | 檔名 | 位置 |
|---|---|---|
| 模型 | `mnist_model.tflite` | repo `Lab8/` |
| 測試圖 | `image.jpg` | repo `Lab8/` |
| 程式輸出 | `image_processed.png` | 樹莓派 `~/MCAS-2026-IOT/Lab8/`（自動產生，不 commit） |
| 繳交結果圖 | `Lab8_N97141572.png` | `Lab8/Lab8 Homework/` |

## 繳交清單（`Lab8/Lab8 Homework/`）

- [x] `Lab8_N97141572.ipynb`
- [ ] `Lab8_N97141572.pdf`（第 17 步重新產生）
- [ ] `Lab8_N97141572.png`（第 16 步取得）

## 常見問題

| 狀況 | 解法 |
|---|---|
| 辨識錯誤或信心度很低 | 數字寫得不標準（圈沒封口、形狀歪斜）或太小，用粗筆刷重寫 |
| `無法讀取圖片` | 檔名不是 `image.jpg`，或不在 `Lab8/` 資料夾執行 |
| 找不到 `mnist_model.tflite` | 沒有先 `cd ~/MCAS-2026-IOT/Lab8` |
| `can't open file 'Lab8'` | 檔名有空格沒加引號，要用 `python "Lab8 predict.py"` |
| `git pull` 失敗、說本地有修改 | 樹莓派上不要直接改檔，先 `git stash` 再 `git pull` |
| `pip install ai-edge-litert` 失敗 | 用 `uname -m` 檢查，需為 64-bit 系統（`aarch64`） |
