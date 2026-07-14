from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
FIGURES = DOCS / "figures"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = [
        Path(r"C:\Windows\Fonts\simhei.ttf") if bold else Path(r"C:\Windows\Fonts\simsun.ttc"),
        Path(r"C:\Windows\Fonts\msyhbd.ttc") if bold else Path(r"C:\Windows\Fonts\msyh.ttc"),
        Path(r"C:\Windows\Fonts\arial.ttf"),
    ]
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


FONT_TITLE = font(34, True)
FONT_BOX = font(28)
FONT_SMALL = font(22)


def text_size(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.ImageFont) -> tuple[int, int]:
    box = draw.textbbox((0, 0), text, font=fnt)
    return box[2] - box[0], box[3] - box[1]


def center_text(draw: ImageDraw.ImageDraw, rect: tuple[int, int, int, int], text: str, fnt: ImageFont.ImageFont) -> None:
    lines = text.split("\n")
    heights = [text_size(draw, line, fnt)[1] for line in lines]
    total_h = sum(heights) + (len(lines) - 1) * 8
    y = rect[1] + (rect[3] - rect[1] - total_h) / 2
    for line, h in zip(lines, heights):
        w, _ = text_size(draw, line, fnt)
        draw.text((rect[0] + (rect[2] - rect[0] - w) / 2, y), line, fill="black", font=fnt)
        y += h + 8


def box(draw: ImageDraw.ImageDraw, rect: tuple[int, int, int, int], text: str, fnt=FONT_BOX) -> None:
    draw.rounded_rectangle(rect, radius=10, outline="black", width=3, fill="white")
    center_text(draw, rect, text, fnt)


def diamond(draw: ImageDraw.ImageDraw, rect: tuple[int, int, int, int], text: str) -> None:
    x1, y1, x2, y2 = rect
    pts = [(x1 + x2) // 2, y1], [x2, (y1 + y2) // 2], [(x1 + x2) // 2, y2], [x1, (y1 + y2) // 2]
    draw.polygon(pts, outline="black", fill="white")
    draw.line([pts[0], pts[1], pts[2], pts[3], pts[0]], fill="black", width=3)
    center_text(draw, rect, text, FONT_BOX)


def arrow(draw: ImageDraw.ImageDraw, start: tuple[int, int], end: tuple[int, int], label: str | None = None) -> None:
    draw.line([start, end], fill="black", width=3)
    x1, y1 = start
    x2, y2 = end
    if abs(x2 - x1) >= abs(y2 - y1):
        direction = 1 if x2 >= x1 else -1
        head = [(x2, y2), (x2 - direction * 16, y2 - 9), (x2 - direction * 16, y2 + 9)]
    else:
        direction = 1 if y2 >= y1 else -1
        head = [(x2, y2), (x2 - 9, y2 - direction * 16), (x2 + 9, y2 - direction * 16)]
    draw.polygon(head, fill="black")
    if label:
        mx, my = (x1 + x2) // 2, (y1 + y2) // 2
        w, h = text_size(draw, label, FONT_SMALL)
        draw.rectangle((mx - w // 2 - 6, my - h // 2 - 4, mx + w // 2 + 6, my + h // 2 + 4), fill="white")
        draw.text((mx - w // 2, my - h // 2), label, fill="black", font=FONT_SMALL)


def cylinder(draw: ImageDraw.ImageDraw, rect: tuple[int, int, int, int], text: str) -> None:
    x1, y1, x2, y2 = rect
    draw.rectangle((x1, y1 + 18, x2, y2 - 18), outline="black", width=3, fill="white")
    draw.ellipse((x1, y1, x2, y1 + 36), outline="black", width=3, fill="white")
    draw.arc((x1, y2 - 36, x2, y2), 0, 180, fill="black", width=3)
    draw.line((x1, y1 + 18, x1, y2 - 18), fill="black", width=3)
    draw.line((x2, y1 + 18, x2, y2 - 18), fill="black", width=3)
    center_text(draw, rect, text, FONT_BOX)


def render_architecture() -> None:
    img = Image.new("RGB", (1800, 980), "white")
    draw = ImageDraw.Draw(img)
    title = "程序框架设计图"
    tw, _ = text_size(draw, title, FONT_TITLE)
    draw.text(((1800 - tw) / 2, 38), title, fill="black", font=FONT_TITLE)

    boxes = {
        "card": (80, 185, 390, 365),
        "sdk": (520, 185, 830, 365),
        "middleware": (960, 185, 1270, 365),
        "agent": (1400, 185, 1710, 365),
        "audit": (970, 520, 1260, 700),
        "safe": (1325, 580, 1545, 720),
        "danger": (1580, 580, 1780, 720),
        "reject": (1450, 800, 1670, 920),
    }
    box(draw, boxes["card"], "Java Card\n智能卡")
    box(draw, boxes["sdk"], "PC/SC\n认证 SDK")
    box(draw, boxes["middleware"], "安全中间件\n风险策略 / Token")
    box(draw, boxes["agent"], "LangGraph\nAgent 工作流")
    cylinder(draw, boxes["audit"], "审计日志")
    box(draw, boxes["safe"], "安全工具", FONT_SMALL)
    box(draw, boxes["danger"], "危险工具", FONT_SMALL)
    box(draw, boxes["reject"], "拒绝执行", FONT_SMALL)

    arrow(draw, (390, 275), (520, 275), "APDU 通信")
    arrow(draw, (830, 275), (960, 275), "本地验签")
    arrow(draw, (1270, 275), (1400, 275), "认证结果")
    arrow(draw, (1115, 365), (1115, 520), "写入")
    arrow(draw, (1510, 365), (1435, 580), "低风险")
    arrow(draw, (1560, 365), (1680, 580), "高风险通过")
    arrow(draw, (1560, 365), (1560, 800), "认证失败")
    draw.text((115, 395), "卡内生成 RSA512 密钥，私钥不可导出", fill="black", font=FONT_SMALL)
    draw.text((535, 395), "生成 Challenge，发送签名请求", fill="black", font=FONT_SMALL)
    draw.text((965, 395), "60 秒短期 Token，每次危险操作审计", fill="black", font=FONT_SMALL)
    draw.text((1385, 395), "按风险等级路由工具执行路径", fill="black", font=FONT_SMALL)

    img.save(FIGURES / "program_architecture_cn.png")


def render_flow() -> None:
    img = Image.new("RGB", (1400, 1800), "white")
    draw = ImageDraw.Draw(img)
    title = "认证与授权流程图"
    tw, _ = text_size(draw, title, FONT_TITLE)
    draw.text(((1400 - tw) / 2, 35), title, fill="black", font=FONT_TITLE)

    b = {
        "req": (500, 120, 900, 220),
        "intent": (500, 300, 900, 400),
        "risk": (500, 480, 900, 580),
        "judge1": (450, 660, 950, 820),
        "challenge": (500, 900, 900, 1000),
        "sign": (500, 1080, 900, 1180),
        "verify": (500, 1260, 900, 1360),
        "judge2": (470, 1440, 930, 1600),
        "audit": (500, 1660, 900, 1760),
        "tool1": (90, 850, 390, 950),
        "reject": (90, 1500, 390, 1600),
        "note": (980, 1245, 1300, 1375),
    }
    for key, text in [
        ("req", "用户请求"),
        ("intent", "意图分析"),
        ("risk", "风险分类"),
        ("challenge", "生成 32 字节\nChallenge"),
        ("sign", "Java Card 签名"),
        ("verify", "本地验签"),
        ("audit", "写入审计日志\n并执行工具"),
        ("tool1", "工具执行"),
        ("reject", "拒绝执行"),
    ]:
        box(draw, b[key], text)
    diamond(draw, b["judge1"], "风险 >= HIGH ?")
    diamond(draw, b["judge2"], "验签通过 ?")
    box(draw, b["note"], "RSA512 / SHA-1", FONT_SMALL)

    arrow(draw, (700, 220), (700, 300))
    arrow(draw, (700, 400), (700, 480))
    arrow(draw, (700, 580), (700, 660))
    arrow(draw, (450, 740), (240, 850), "否")
    arrow(draw, (700, 820), (700, 900), "是")
    arrow(draw, (700, 1000), (700, 1080))
    arrow(draw, (700, 1180), (700, 1260))
    arrow(draw, (900, 1310), (980, 1310))
    arrow(draw, (700, 1360), (700, 1440))
    arrow(draw, (470, 1520), (390, 1550), "否")
    arrow(draw, (700, 1600), (700, 1660), "是")

    img.save(FIGURES / "auth_flow_cn.png")


def main() -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    render_architecture()
    render_flow()
    print(FIGURES / "program_architecture_cn.png")
    print(FIGURES / "auth_flow_cn.png")


if __name__ == "__main__":
    main()
