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
    "pi_pretrained": None,
    # 9-2：Colab 第 5 節印出的 mAP50（數字，例如 0.898）
    "map50": None,
    # 9-2：訓練環境（"T4 GPU" 或 "CPU"）與大約花費時間
    "colab_runtime": None,
    # 9-2：Lab9-2_before.jpg 四張的結果（預訓練模型）
    "before": None,
    # 9-2：Lab9-2_after.jpg 四張的結果（自己的 best.pt）
    "after": None,
    # 9-3：樹莓派 + best.pt 的結果（有沒有框到 alpaca、信心分數、推論時間 ms）
    "pi_best": None,
    # 9-3：嘗試過的調整（照片放大、亮度、CONF 調低…）；沒有就寫「無，直接偵測成功」
    "pi_tries": None,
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
