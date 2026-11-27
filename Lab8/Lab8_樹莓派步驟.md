# Lab8 樹莓派實驗步驟

流程：Colab 訓練模型 → Mac 準備測試圖 → 傳到樹莓派執行 → 取回結果圖 → 更新報告並 push

> 連線使用 `~/.ssh/config` 裡的 `raspberrypi` 別名（帳號 `n97141572`），不用輸入 IP。以下 Mac 端指令都在 repo 根目錄 `~/Documents/NCKU/MCAS-2026-IOT` 執行。

---

## 一、Colab 訓練模型（Mac）

1. 從 GitHub 下載 `Lab8/Lab8 Homework/Lab8_N97141572.ipynb`，上傳到 Colab。
2. 選「執行階段 → 全部執行」。
3. 跑完後會自動下載 **`mnist_model.tflite`**。
   - 如果瀏覽器擋住下載，從 Colab 左側「檔案」面板按右鍵下載。
4. 選「檔案 → 下載 → 下載 .ipynb」，這份帶有執行結果，之後產生報告要用。

## 二、準備測試圖（Mac）

5. 打開小畫家，畫布大小不用改，用**粗筆刷**以**白底黑字**寫一個數字，盡量寫大。
   - 不用畫在正中間，`predict.py` 會自動裁切並置中。
6. 存成 **JPEG** 格式，檔名 **`image.jpg`**。
   - 不要存成 PNG 再改副檔名。

## 三、傳到樹莓派並執行

7. 在 Mac 把檔案傳過去，`Lab8 predict.py` 傳過去時直接改名成 `predict.py`：

   ```bash
   ssh raspberrypi "mkdir -p ~/Lab8"
   scp ~/Downloads/mnist_model.tflite <image.jpg 的路徑> raspberrypi:~/Lab8/
   scp "Lab8/Lab8 predict.py" raspberrypi:~/Lab8/predict.py
   ```

8. 登入樹莓派，建立環境並執行：

   ```bash
   ssh raspberrypi
   cd ~/Lab8
   python -m venv venv
   source venv/bin/activate
   pip install numpy opencv-python-headless ai-edge-litert
   python predict.py
   ```

   執行前用 `ls` 確認資料夾內容：

   ```
   ~/Lab8/
   ├── venv/
   ├── predict.py
   ├── mnist_model.tflite
   └── image.jpg
   ```

   > 一定要先 `cd ~/Lab8` 再執行。程式用相對路徑讀模型和圖片，在別的資料夾執行會找不到檔案。

9. 確認終端機有印出：

   ```
   預處理與標籤影像已儲存至 image_processed.png (大小: 280x360)
   辨識結果: X (信心度: XX.XX%)
   ```

   資料夾裡會多出 **`image_processed.png`**，和 `image.jpg` 在同一個資料夾。

10. **把終端機畫面截圖**，作為報告附圖的備用。
11. 如果辨識錯誤，換更粗的筆刷重畫 `image.jpg`，傳上去覆蓋後再跑一次，不用重新訓練。

## 四、取回結果圖（Mac）

12. 把結果圖抓回來，同時改名放進繳交資料夾：

    ```bash
    scp raspberrypi:~/Lab8/image_processed.png "Lab8/Lab8 Homework/Lab8_N97141572.png"
    ```

## 五、更新報告並 push（Mac）

13. 用 Colab 的結果和樹莓派圖重新產生 PDF（需要先 `pip install reportlab`）：

    ```bash
    python Lab8/build_report.py ~/Downloads/<下載的 notebook>.ipynb \
      "Lab8/Lab8 Homework/Lab8_N97141572.pdf" \
      --pi "Lab8/Lab8 Homework/Lab8_N97141572.png"
    ```

14. 打開 PDF 讀一遍，把「觀察」和「心得」改成自己的話。
15. commit 並 push：

    ```bash
    git add "Lab8/Lab8 Homework/"
    git commit -m "Add Lab8 Raspberry Pi result and final report"
    git push origin main
    ```

---

## 檔名對照

| 用途 | 檔名 | 位置 |
|---|---|---|
| 測試圖 | `image.jpg` | 樹莓派 `~/Lab8/` |
| 程式輸出 | `image_processed.png` | 樹莓派 `~/Lab8/`（自動產生） |
| 繳交結果圖 | `Lab8_N97141572.png` | `Lab8/Lab8 Homework/` |

## 繳交清單（`Lab8/Lab8 Homework/`）

- [x] `Lab8_N97141572.ipynb`
- [ ] `Lab8_N97141572.pdf`（第 13 步重新產生）
- [ ] `Lab8_N97141572.png`（第 12 步取得）

## 常見問題

| 狀況 | 解法 |
|---|---|
| 辨識錯誤或信心度很低 | 筆畫太細或數字太小，換粗筆刷重畫 |
| `無法讀取圖片` | 檔名不是 `image.jpg`，或不在目前資料夾 |
| 找不到 `mnist_model.tflite` | 沒有先 `cd ~/Lab8` |
| `pip install ai-edge-litert` 失敗 | 用 `uname -m` 檢查，需為 64-bit 系統（`aarch64`） |
| 想測多張圖 | 把 `predict.py` 最後一行改成其他檔名，例如 `preprocess_and_predict('3.jpg')`，輸出會是 `3_processed.png` |
