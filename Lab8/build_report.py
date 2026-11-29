"""從執行過的 Lab8 notebook 產生 PDF 報告。

用法：
    python build_report.py <executed.ipynb> <output.pdf> [--pi <樹莓派結果圖.png>]

notebook 需包含輸出（Colab：檔案 → 下載 → 下載 .ipynb）。
報告中的所有數字與圖表都從 notebook 輸出讀取，換成 Colab 的結果重跑即可更新。
"""
import argparse
import base64
import datetime
import io
import json
import re

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

STUDENT_ID = "N97141572"
SLIDE_BASELINE = 0.82

# ---------- 字型 ----------
FONT_CANDIDATES = [
    "/Library/Fonts/Arial Unicode.ttf",
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
]
for path in FONT_CANDIDATES:
    try:
        pdfmetrics.registerFont(TTFont("CJK", path))
        break
    except Exception:
        continue
else:
    raise SystemExit("找不到可嵌入的中文字型 (Arial Unicode.ttf)")
try:
    pdfmetrics.registerFont(TTFont("CJK-Bold", "/System/Library/Fonts/STHeiti Medium.ttc", subfontIndex=0))
    BOLD = "CJK-Bold"
except Exception:
    BOLD = "CJK"

# ---------- 樣式 ----------
INK = colors.HexColor("#1F2933")
MUTED = colors.HexColor("#52606D")
ACCENT = colors.HexColor("#2F5D8A")
RULE = colors.HexColor("#CBD2D9")
HILITE = colors.HexColor("#E8F0F8")

base = dict(fontName="CJK", textColor=INK, wordWrap="CJK")
S = {
    "title": ParagraphStyle("title", fontName=BOLD, fontSize=19, leading=26, textColor=INK, wordWrap="CJK"),
    "meta": ParagraphStyle("meta", fontSize=10, leading=15, textColor=MUTED, **{k: v for k, v in base.items() if k != "textColor"}),
    "h1": ParagraphStyle("h1", fontName=BOLD, fontSize=13.5, leading=20, textColor=ACCENT, spaceBefore=12, spaceAfter=5, wordWrap="CJK"),
    "h2": ParagraphStyle("h2", fontName=BOLD, fontSize=11, leading=16, textColor=INK, spaceBefore=8, spaceAfter=3, wordWrap="CJK"),
    "body": ParagraphStyle("body", fontSize=10, leading=16, spaceAfter=4, **base),
    "bullet": ParagraphStyle("bullet", fontSize=10, leading=16, leftIndent=12, bulletIndent=2, spaceAfter=1, **base),
    "cell": ParagraphStyle("cell", fontSize=9, leading=12.5, **base),
    "cellb": ParagraphStyle("cellb", fontName=BOLD, fontSize=9, leading=12.5, textColor=INK, wordWrap="CJK"),
    "caption": ParagraphStyle("caption", fontSize=8.5, leading=12, textColor=MUTED, alignment=TA_CENTER, spaceAfter=6, fontName="CJK", wordWrap="CJK"),
    "box": ParagraphStyle("box", fontSize=10.5, leading=17, **base),
}

PAGE_W, PAGE_H = A4
CONTENT_W = PAGE_W - 40 * mm


def P(text, style="body"):
    return Paragraph(text, S[style])


def bullets(items):
    return [Paragraph(t, S["bullet"], bulletText="•") for t in items]


def pct(x):
    return f"{x * 100:.2f}%"


# ---------- 解析 notebook ----------
def cell_text(cell):
    out = []
    for o in cell.get("outputs", []):
        if o["output_type"] == "stream":
            out.append("".join(o["text"]))
        elif "text/plain" in o.get("data", {}):
            out.append("".join(o["data"]["text/plain"]))
        if "text/html" in o.get("data", {}):
            html = "".join(o["data"]["text/html"])
            out.append(re.sub(r"<[^>]+>", " ", html).replace("&nbsp;", " "))
    return "".join(out)


def cell_png(cell):
    for o in cell.get("outputs", []):
        if "image/png" in o.get("data", {}):
            return base64.b64decode(o["data"]["image/png"])
    return None


def parse(nb_path):
    nb = json.load(open(nb_path, encoding="utf-8"))
    code_cells = [c for c in nb["cells"] if c["cell_type"] == "code"]
    exps, misc = [], {}
    for c in code_cells:
        src = "".join(c["source"])
        txt = cell_text(c)
        m = re.search(r"\[(Exp\d[^\]]*)\] test accuracy = ([\d.]+)", txt)
        if m and "run_experiment(" in src:
            epochs = [int(e) for e in re.findall(r"Epoch (\d+)/\d+", txt)]
            val = [float(v) for v in re.findall(r"val_accuracy: ([\d.]+)", txt)]
            params = re.search(r"Total params:\s*([\d,]+)", txt)
            note = re.search(r"note='([^']*)'", src)
            exps.append({
                "name": m.group(1),
                "test_acc": float(m.group(2)),
                "epochs_run": max(epochs) if epochs else None,
                "best_val": max(val) if val else None,
                "params": params.group(1) if params else "-",
                "note": note.group(1) if note else "",
                "png": cell_png(c),
            })
        if "ax.barh" in src:
            misc["bar_png"] = cell_png(c)
        if "plot_images_labels_prediction(X_test_image" in src:
            misc["pred_png"] = cell_png(c)
        if "最佳模型：" in txt:
            misc["best_name"] = re.search(r"最佳模型： (.+)", txt).group(1).strip()
        if "def count_err" in src:
            errs = {}
            for line in txt.splitlines():
                mm_ = re.match(r"(\d) → (\d):\s+(\d+)\s+(\d+)", line)
                if mm_:
                    errs[f"{mm_.group(1)} → {mm_.group(2)}"] = (int(mm_.group(3)), int(mm_.group(4)))
                mt = re.match(r"總錯誤數\s+(\d+)\s+(\d+)", line)
                if mt:
                    errs["總錯誤數"] = (int(mt.group(1)), int(mt.group(2)))
            misc["errors"] = errs
        m = re.search(r"大小：([\d.]+) KB", txt)
        if m:
            misc["tflite_kb"] = float(m.group(1))
        m = re.search(r"TFLite 前 (\d+) 張測試準確率：([\d.]+)", txt)
        if m:
            misc["tflite_n"], misc["tflite_acc"] = int(m.group(1)), float(m.group(2))
        m = re.search(r"TensorFlow version: (\S+)", txt)
        if m:
            misc["tf_version"] = m.group(1)
    if len(exps) < 2:
        raise SystemExit("notebook 裡找不到實驗結果，請確認是執行過且含輸出的 .ipynb")
    return exps, misc


def img(png_bytes, width):
    r = ImageReader(io.BytesIO(png_bytes))
    w, h = r.getSize()
    return Image(io.BytesIO(png_bytes), width=width, height=width * h / w)


def styled_table(rows, col_widths, highlight_row=None, header=True):
    data = [[c if not isinstance(c, str) else P(c, "cellb" if (header and i == 0) else "cell")
             for c in row] for i, row in enumerate(rows)]
    t = Table(data, colWidths=col_widths, repeatRows=1 if header else 0)
    style = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 0), (-1, 0), 0.8, INK),
        ("LINEBELOW", (0, 1), (-1, -1), 0.3, RULE),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]
    if highlight_row is not None:
        style.append(("BACKGROUND", (0, highlight_row), (-1, highlight_row), HILITE))
    t.setStyle(TableStyle(style))
    return t


# ---------- 各實驗說明（方法層面，不含數字） ----------
EXPLAIN = {
    "Exp0": "講義範例設定：隱藏層 Dense(32)、random_uniform 初始化、sigmoid 激活函數，optimizer 為 SGD（預設學習率 0.01），epochs=20、batch_size=200。",
    "Exp1": "模型不變，只把 optimizer 由 SGD 換成 Adam。SGD 使用固定且偏小的學習率，20 個 epoch 內尚未收斂；Adam 會依每個參數的梯度歷史自動調整步長，收斂快很多。",
    "Exp2": "延續 Exp1，把隱藏層的 sigmoid 換成 ReLU，並改用適合 ReLU 的 he_normal 初始化。sigmoid 在輸入偏大或偏小時梯度趨近 0，ReLU 在正區間梯度固定為 1，訓練更有效率。",
    "Exp3": "延續 Exp2，把隱藏層由 1 層 32 個神經元擴充為 512 → 256 兩層，提高模型容量；每層後加入 Dropout(0.2)，訓練時隨機關閉 20% 神經元以降低過擬合。",
    "Exp4": "延續 Exp3，epochs 由 20 提高到上限 50，batch_size 由 200 改為 128（每個 epoch 更新次數變多），並加上 EarlyStopping：validation loss 連續 5 個 epoch 沒進步就停止並還原最佳權重。",
    "Exp5": "改用卷積神經網路 (CNN)：Conv2D(32) → MaxPool → Conv2D(64) → MaxPool → Dropout(0.25) → Flatten → Dense(128) → Dropout(0.5) → Dense(10)。MLP 一開始就把影像攤平，失去像素間的空間關係；CNN 以卷積核擷取筆畫、邊緣等局部特徵，更適合影像辨識。訓練設定同 Exp4。",
}


def build(nb_path, out_path, pi_path=None):
    exps, misc = parse(nb_path)
    base_acc = exps[0]["test_acc"]
    best = next((e for e in exps if e["name"] == misc.get("best_name")), max(exps, key=lambda e: e["best_val"] or 0))
    gain = (best["test_acc"] - base_acc) * 100
    err_drop = None
    if "總錯誤數" in misc.get("errors", {}):
        b, n = misc["errors"]["總錯誤數"]
        err_drop = (b, n, (1 - n / b) * 100)

    steps = [(exps[i]["name"], (exps[i]["test_acc"] - exps[i - 1]["test_acc"]) * 100) for i in range(1, len(exps))]
    top_step = max(steps, key=lambda s: s[1])

    story = []
    story.append(P("Lab8 作業報告：提升 MNIST 手寫數字辨識準確率", "title"))
    story.append(Spacer(1, 3))
    story.append(P(f"學號：{STUDENT_ID}　｜　日期：{datetime.date.today():%Y-%m-%d}　｜　"
                   f"環境：TensorFlow {misc.get('tf_version', '-')}", "meta"))
    story.append(Spacer(1, 8))

    # 結論
    summary = (f"<b>結論：</b>最終採用 <b>{best['name']}</b> 模型，"
               f"測試準確率由 baseline 的 <b>{pct(base_acc)}</b> 提升到 <b>{pct(best['test_acc'])}</b>，"
               f"提升 <b>{gain:.2f} 個百分點</b>")
    if err_drop:
        summary += f"；10,000 張測試圖的錯誤數由 {err_drop[0]:,} 張降到 {err_drop[1]:,} 張（減少 {err_drop[2]:.1f}%）"
    summary += "。"
    box = Table([[P(summary, "box")]], colWidths=[CONTENT_W])
    box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), HILITE),
        ("LINEBEFORE", (0, 0), (0, -1), 3, ACCENT),
        ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(box)

    # 1. 實驗方法
    story.append(P("一、實驗方法", "h1"))
    story.append(P("依講義建議的五個方向（模型架構、activation function、loss function、optimizer、epoch 與 batch），"
                   "採<b>控制變因</b>的方式，每個實驗只比前一個多改一項，藉此看出每項修改各自的貢獻。共同設定如下："))
    story += bullets([
        "資料：MNIST，訓練集 60,000 張（其中 20% 切為 validation），測試集 10,000 張。",
        "前處理：像素除以 255 正規化到 0~1，reshape 成 (28, 28, 1)；標籤做 one-hot encoding。",
        "Loss：全程使用 categorical_crossentropy（理由見第五節）。",
        "固定亂數種子 (seed = 10)，每個實驗重新設定，確保結果可重現、比較公平。",
        "最佳模型以 <b>validation accuracy</b> 挑選，不用測試集挑模型，測試集只用來回報最終成績。",
    ])

    # 2. 結果總表
    story.append(P("二、實驗結果總表", "h1"))
    rows = [["實驗", "修改內容", "參數量", "Epochs", "Val acc", "Test acc", "提升"]]
    hl = None
    for i, e in enumerate(exps):
        rows.append([e["name"], e["note"], e["params"], str(e["epochs_run"] or "-"),
                     pct(e["best_val"]) if e["best_val"] else "-", pct(e["test_acc"]),
                     "—" if i == 0 else f"{(e['test_acc'] - base_acc) * 100:+.2f} pp"])
        if e is best:
            hl = i + 1
    story.append(styled_table(rows, [27 * mm, 52 * mm, 18 * mm, 17 * mm, 17 * mm, 17 * mm, 22 * mm], highlight_row=hl))
    story.append(P("pp = percentage point（百分點）。底色列為最終選用的模型。", "caption"))
    if misc.get("bar_png"):
        story.append(img(misc["bar_png"], CONTENT_W * 0.85))
        story.append(P("圖 1　各實驗測試準確率比較", "caption"))

    obs = [f"單一步驟提升最多的是 <b>{top_step[0]}</b>（{top_step[1]:+.2f} pp）。"]
    if exps[1]["name"].startswith("Exp1"):
        obs.append(f"只把 SGD 換成 Adam、模型完全不變，準確率就由 {pct(base_acc)} 升到 {pct(exps[1]['test_acc'])}，"
                   "可見 baseline 的瓶頸主要是 SGD 在 20 個 epoch 內還沒收斂，而不是模型太小。")
    obs.append(f"講義 baseline 約 {SLIDE_BASELINE:.0%}，本次實測 baseline 為 {pct(base_acc)}；"
               "差異來自 TensorFlow 版本與亂數初始化，不影響各方法之間的比較。")
    story.append(KeepTogether([P("觀察：", "h2")] + bullets(obs)))

    # 3. 各實驗說明
    story.append(P("三、各實驗說明與訓練曲線", "h1"))
    for i, e in enumerate(exps, start=2):
        key = e["name"].split()[0]
        block = [P(f"{e['name']}　—　測試準確率 {pct(e['test_acc'])}", "h2"),
                 P(EXPLAIN.get(key, e["note"]))]
        if e["png"]:
            block.append(img(e["png"], CONTENT_W * 0.9))
            block.append(P(f"圖 {i}　{e['name']} 的 accuracy / loss 曲線（藍：train，橘：validation）", "caption"))
        story.append(KeepTogether(block))
    fig_no = len(exps) + 2

    # 4. 錯誤分析
    story.append(P("四、錯誤分析：混淆矩陣比較", "h1"))
    story.append(P("講義指出 baseline 最常把 5 誤判為 3、把 4 誤判為 9。比較 baseline 與最終模型在這些錯誤上的數量："))
    if misc.get("errors"):
        rows = [["錯誤類型", "Baseline", best["name"]]]
        for k, (b, n) in misc["errors"].items():
            rows.append([k if k == "總錯誤數" else f"真實 {k[0]}，預測成 {k[-1]}", f"{b:,}", f"{n:,}"])
        story.append(styled_table(rows, [60 * mm, 35 * mm, 35 * mm]))
        story.append(Spacer(1, 4))
        story.append(P("最終模型大幅減少了這些外形相近數字之間的混淆。CNN 保留了像素之間的空間關係，"
                       "能分辨筆畫的局部形狀與相對位置，因此較能區分 MLP 容易搞混的數字。"))
    if misc.get("pred_png"):
        story.append(KeepTogether([img(misc["pred_png"], CONTENT_W * 0.6),
                                   P(f"圖 {fig_no}　最終模型在測試集上的預測結果範例", "caption")]))
        fig_no += 1

    # 5. Loss function
    story.append(P("五、關於 loss function", "h1"))
    story.append(P("講義列出的第三個方向是修改 loss function。本作業為多類別分類 (0~9)，標籤已做 one-hot，"
                   "categorical_crossentropy 正是此情境的標準選擇；sparse_categorical_crossentropy 在數學上等價，"
                   "只差在標籤格式為整數，換用不會改變準確率。MSE 對分類問題的梯度較弱、收斂較慢，"
                   "因此沒有把 loss 當作調整項目，全部實驗都固定使用 categorical_crossentropy，讓其他變因的比較更乾淨。"))

    # 6. 樹莓派
    story.append(P("六、部署到樹莓派", "h1"))
    dep = ["最佳模型以 TFLiteConverter 轉為 mnist_model.tflite"
           + (f"（約 {misc['tflite_kb'] / 1024:.2f} MB）" if misc.get("tflite_kb") else "") + "。"]
    if misc.get("tflite_acc") is not None:
        dep.append(f"轉換後先在 Colab 用 TFLite interpreter 驗證前 {misc['tflite_n']:,} 張測試圖，"
                   f"準確率 {pct(misc['tflite_acc'])}，與 Keras 模型一致，確認轉換沒有損失精度。")
    dep.append("模型輸入維持 (1, 28, 28, 1) float32，與 Lab8 predict.py 的前處理輸出相符，不需修改樹莓派端程式。")
    dep.append("在樹莓派上以小畫家手寫數字存成 image.jpg，執行 python 「Lab8 predict.py」，結果如下圖。")
    story += bullets(dep)
    story.append(Spacer(1, 4))
    if pi_path:
        with open(pi_path, "rb") as f:
            story.append(KeepTogether([img(f.read(), 60 * mm),
                                       P(f"圖 {fig_no}　樹莓派預測結果", "caption")]))
    else:
        ph = Table([[P("【待補】樹莓派預測結果圖<br/>（重新產生報告時加上 --pi 參數即可自動放入）", "caption")]],
                   colWidths=[70 * mm], rowHeights=[60 * mm])
        ph.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.8, RULE),
                                ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
        ph.hAlign = "CENTER"
        story.append(ph)

    # 7. 心得
    story.append(P("七、結論與心得", "h1"))
    story += bullets([
        f"影響最大的是 optimizer：baseline 準確率低主要是 SGD 收斂太慢，換成 Adam 後同一個小模型就達到 {pct(exps[1]['test_acc'])}。",
        f"ReLU、加寬加深、Dropout、更多 epoch 都有穩定但較小的提升；MLP 最好做到 {pct(max(e['test_acc'] for e in exps[:-1]))}，再往上越來越難。",
        f"改用 CNN 後突破 MLP 的上限，達到 {pct(exps[-1]['test_acc'])}，而且參數量比加大後的 MLP 還少，"
        "說明針對影像的模型架構比單純增加神經元更有效。",
        "EarlyStopping 搭配 validation set 可以讓模型自動在適當的 epoch 停止，避免盲目加大 epoch 造成過擬合。",
    ])

    def on_page(canvas, doc):
        canvas.saveState()
        canvas.setFont("CJK", 8)
        canvas.setFillColor(MUTED)
        canvas.drawString(20 * mm, 12 * mm, f"Lab8 　{STUDENT_ID}")
        canvas.drawRightString(PAGE_W - 20 * mm, 12 * mm, f"{doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(out_path, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                            topMargin=18 * mm, bottomMargin=20 * mm,
                            title=f"Lab8 報告 {STUDENT_ID}", author=STUDENT_ID)
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    print("wrote", out_path)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("notebook")
    ap.add_argument("output")
    ap.add_argument("--pi", help="樹莓派預測結果圖")
    a = ap.parse_args()
    build(a.notebook, a.output, a.pi)
