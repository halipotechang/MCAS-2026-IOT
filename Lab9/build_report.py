"""產生 Lab9 報告 PDF。

用法（在 repo 根目錄）：
    venv/bin/python Lab9/build_report.py

先填好下面 REPORT 區塊（值為 None 的欄位沒填會擋下來），
圖片從 Lab9 Homework/ 依檔名讀取，缺的圖會在報告中標示「未附」。
"""
import datetime
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer

STUDENT_ID = "N97141572"
HW = Path(__file__).parent / "Lab9 Homework"
OUT = HW / f"Lab9_{STUDENT_ID}_report.pdf"

# ====== 依實際結果填寫 ======
REPORT = {
    # 9-1：預訓練模型對手機羊駝照片的反應（例如「認成 sheep 0.62」「什麼都沒框到」）
    "pi_pretrained": "沒有認出羊駝。手機螢幕上的羊駝照片整支被框成 cell phone 0.80（拿手機的人為 person 0.92）；樹莓派推論約 213 ms，來回約 466 ms。COCO 有 cell phone 類別但沒有 alpaca，所以模型只看得出「一支手機」。",
    # 9-2：Colab 第 5 節印出的 mAP50（數字，例如 0.898）
    "map50": 0.892,
    # 9-2：訓練環境（"T4 GPU" 或 "CPU"）與大約花費時間
    "colab_runtime": "Colab T4 GPU，30 epochs 共約 1.4 分鐘（0.023 小時）；驗證集 precision 0.916、recall 0.818、mAP50-95 0.677",
    # 9-2：Lab9-2_before.jpg 四張的結果（預訓練模型）
    "before": "4 張都沒有認出羊駝（COCO 沒有 alpaca 類別）：第 1 張認成 sheep 0.88 ×2，第 2 張認成 dog 0.30，第 3 張認成 dog 0.62 與 bear 0.41，第 4 張什麼都沒偵測到。",
    # 9-2：Lab9-2_after.jpg 四張的結果（自己的 best.pt）
    "after": "4 張全部正確框出 alpaca：第 1 張 0.93、0.88，第 2 張 0.90，第 3 張 0.87、0.52（右側只露出半身的那隻信心較低），第 4 張 0.90；原本漏掉的第 4 張也找到了，框的位置也比訓練前貼合。",
    # 9-3：樹莓派 + best.pt 的結果（有沒有框到 alpaca、信心分數、推論時間 ms）
    "pi_best": "成功框出手機螢幕上的羊駝：alpaca 0.65，樹莓派推論約 208 ms，來回約 396 ms。但畫面中的人也被誤判為 alpaca 0.57（false positive）：best.pt 只學過 alpaca 一個類別，訓練資料也沒有人當作反例，模型因此把類似大小、毛髮輪廓的物體也當成羊駝。若要改善，可在訓練集加入不含羊駝的背景圖（含人物）當負樣本，或提高 CONF 門檻。與 9-1 相比，預訓練模型只看得出「手機」，自己訓練的模型則能認出螢幕裡的羊駝。",
    # 9-3：嘗試過的調整（照片放大、亮度、CONF 調低…）；沒有就寫「無，直接偵測成功」
    "pi_tries": "無特別調整，換上 best.pt 後第一次把手機照片拿到鏡頭前就偵測成功（CONF 維持預設）。server.py 終端機顯示每次推論約 208～210 ms，每幀偵測到 1～2 個 alpaca，其中第 2 個即為人物被誤判。",
}
# ============================

missing = [k for k, v in REPORT.items() if v is None]
if missing:
    raise SystemExit(f"REPORT 尚未填寫：{', '.join(missing)}")

for path in ["/Library/Fonts/Arial Unicode.ttf", "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"]:
    try:
        pdfmetrics.registerFont(TTFont("CJK", path))
        break
    except Exception:
        continue
else:
    raise SystemExit("找不到中文字型 Arial Unicode.ttf")

H1 = ParagraphStyle("h1", fontName="CJK", fontSize=18, leading=24, spaceAfter=4)
H2 = ParagraphStyle("h2", fontName="CJK", fontSize=13, leading=18, spaceBefore=10, spaceAfter=4)
BODY = ParagraphStyle("body", fontName="CJK", fontSize=10.5, leading=16)
CAP = ParagraphStyle("cap", fontName="CJK", fontSize=9, leading=12, alignment=1, textColor="#555555")
MAX_W = A4[0] - 40 * mm


def fig(name, caption, max_h=95 * mm):
    p = HW / f"Lab9_{STUDENT_ID}_{name}"
    if not p.exists():
        return [Paragraph(f"（未附：{p.name}）", CAP)]
    w, h = ImageReader(str(p)).getSize()
    s = min(MAX_W / w, max_h / h)
    return [KeepTogether([Image(str(p), w * s, h * s), Paragraph(caption, CAP), Spacer(1, 4)])]


def para(text):
    return Paragraph(text, BODY)


r = REPORT
story = [
    Paragraph("Lab9 YOLO26 物件偵測：訓練自己的模型認得羊駝", H1),
    para(f"學號：{STUDENT_ID}　日期：{datetime.date.today():%Y-%m-%d}"),

    Paragraph("9-1 樹莓派 + 預訓練模型（yolo26n.pt）", H2),
    para("yolo26n.pt 以 COCO 80 類訓練，類別中沒有羊駝。將手機上的羊駝照片拿到筆電鏡頭前，"
         "client.py 把畫面傳給樹莓派 server.py 推論。"),
    para(f"結果：{r['pi_pretrained']}"),
    *fig("9-1.png", "圖 1　預訓練模型偵測手機羊駝照片"),

    Paragraph("9-2 Colab 訓練", H2),
    para(f"以 yolo26n.pt 為起點做遷移學習，資料集 train 160 張、val 40 張，"
         f"epochs=30、imgsz=320、batch=16，執行環境：{r['colab_runtime']}。"),
    para(f"<b>驗證集 mAP50 = {r['map50']}</b>"),
    *fig("results.png", "圖 2　results.png：訓練過程的 loss 與指標"),
    *fig("confusion_matrix.png", "圖 3　confusion_matrix.png", max_h=80 * mm),
    para("訓練前後比較（同樣 4 張驗證集照片）："),
    para(f"訓練前（yolo26n.pt）：{r['before']}"),
    *fig("Lab9-2_before.jpg", "圖 4　訓練前：預訓練模型"),
    para(f"訓練後（best.pt）：{r['after']}"),
    *fig("Lab9-2_after.jpg", "圖 5　訓練後：自己訓練的模型"),

    Paragraph("9-3 樹莓派換上自己訓練的 best.pt", H2),
    para("將 best.pt 放到樹莓派 Lab9 資料夾，server.py 的 MODEL_PATH 改為 \"best.pt\" 後重新啟動。"),
    para(f"結果：{r['pi_best']}"),
    para(f"嘗試過的調整：{r['pi_tries']}"),
    *fig("9-3.png", "圖 6　best.pt 偵測手機羊駝照片"),
    *fig("9-3_server.png", "圖 7　樹莓派 server.py 終端機輸出", max_h=70 * mm),
]

SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                  topMargin=18 * mm, bottomMargin=18 * mm,
                  title=f"Lab9_{STUDENT_ID}_report").build(story)
print("已產生", OUT)
