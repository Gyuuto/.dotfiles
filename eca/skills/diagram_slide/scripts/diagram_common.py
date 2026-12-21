# diagram_common.py
#
# 図（PNG）を描くための共通ヘルパー（汎用・プロジェクト非依存）。
# 対象プロジェクトの docs/ などへコピーして使う。
"""図の描画ヘルパー（依存: Pillow のみ）。

目的:
  - 図（PNG）を生成するスクリプト間で共有する、箱・矢印・テキストの描画を
    1 か所にまとめる。対象プロジェクトの docs/ などへコピーして使う。

公開インタフェース:
  - `Diagram(width, height)`:
      - `box(xy, title, lines, fill, edge, ...)`  見出し + 本文の箱
      - `arrow(points, labels=None, dashed=False, ...)`  折れ線 + 矢印の頭 + ラベル
      - `text_block(xy, lines, size, color, bg)`  白背景付きの複数行テキスト
      - `text(xy, text, size, bold, color)`  素のテキスト
      - `rounded(xy, fill, edge, radius, line_width)`  枠だけ / 塗りだけの角丸
      - `save(path)` / `report()`  保存と、はみ出し検査結果の出力
  - 色定数（ARROW_COLOR / TITLE_COLOR / BODY_COLOR など）

依存:
  - Pillow（`Image`, `ImageDraw`, `ImageFont`）
  - フォントは Windows 標準の Yu Gothic（無ければ別パスを指定する）

設計上の決定:
  - 文字が箱をはみ出した場合は例外にせず `report()` で列挙する。
    図は「描いて見て直す」ため、生成を止めずに気付ける方が実用的。
  - フォントはサイズ・太さごとにキャッシュする（生成が速くなる）。
"""

from PIL import Image, ImageDraw, ImageFont

FONT_BOLD = "C:/Windows/Fonts/YuGothB.ttc"
FONT_REGULAR = "C:/Windows/Fonts/YuGothR.ttc"

BG = "#ffffff"
TITLE_COLOR = "#16293c"
BODY_COLOR = "#333333"
NOTE_COLOR = "#4a5a6a"
ARROW_COLOR = "#25567d"


class Diagram:
    """1 枚の PNG を描くキャンバス。座標はピクセル（左上が原点）。"""

    def __init__(self, width, height, background=BG):
        self.width = width
        self.height = height
        self.image = Image.new("RGB", (width, height), background)
        self.draw = ImageDraw.Draw(self.image)
        self.overflows = []
        self._fonts = {}

    # ── 基本 ────────────────────────────────────────────────────────────────
    def font(self, size, bold=False):
        key = (size, bold)
        if key not in self._fonts:
            path = FONT_BOLD if bold else FONT_REGULAR
            self._fonts[key] = ImageFont.truetype(path, size)
        return self._fonts[key]

    def text(self, xy, text, size=14, bold=False, color=BODY_COLOR,
             background=None, pad=3):
        """テキストを描く。background を与えると下地を塗ってから描く。"""
        font = self.font(size, bold)
        if background is not None:
            x, y = xy
            w = self.draw.textlength(text, font=font)
            self.draw.rectangle([x - pad, y - pad, x + w + pad, y + size + pad],
                                fill=background)
        self.draw.text(xy, text, font=font, fill=color)
        return self.draw.textlength(text, font=font)

    def text_block(self, xy, lines, size=13, bold=False, color=BODY_COLOR,
                   background=None, line_gap=None, pad=3):
        """複数行テキスト。background があれば全体を覆う矩形を先に塗る。"""
        if isinstance(lines, str):
            lines = [lines]
        gap = line_gap if line_gap is not None else size + 5
        if background is not None:
            font = self.font(size, bold)
            width = max(self.draw.textlength(line, font=font) for line in lines)
            x, y = xy
            self.draw.rectangle(
                [x - pad, y - pad, x + width + pad,
                 y + gap * (len(lines) - 1) + size + pad], fill=background)
        y = xy[1]
        for line in lines:
            self.text((xy[0], y), line, size=size, bold=bold, color=color)
            y += gap
        return y

    def rounded(self, xy, fill=None, edge=None, radius=12, line_width=2):
        self.draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=edge,
                                    width=line_width)

    # ── 破線 ────────────────────────────────────────────────────────────────
    def dashed_line(self, a, b, color=ARROW_COLOR, width=2, dash=10, gap=7):
        (ax, ay), (bx, by) = a, b
        length = ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5
        if length == 0:
            return
        ux, uy = (bx - ax) / length, (by - ay) / length
        pos = 0.0
        while pos < length:
            end = min(pos + dash, length)
            self.draw.line([(ax + ux * pos, ay + uy * pos),
                            (ax + ux * end, ay + uy * end)], fill=color, width=width)
            pos = end + gap

    def dashed_rect(self, xy, color, width=2, dash=12, gap=8):
        x0, y0, x1, y1 = xy
        edges = [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)),
                 ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]
        for a, b in edges:
            self.dashed_line(a, b, color, width, dash, gap)

    # ── 箱 ──────────────────────────────────────────────────────────────────
    def box(self, xy, title, lines, fill, edge, title_size=18, body_size=14,
            line_gap=21, dashed=False, radius=12, title_color=TITLE_COLOR,
            body_color=BODY_COLOR):
        """見出し付きの角丸箱。文字がはみ出したら overflows に記録する。"""
        x0, y0, x1, y1 = xy
        if dashed:
            self.draw.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=fill)
            self.dashed_rect(xy, edge, width=2)
        else:
            self.rounded(xy, fill=fill, edge=edge, radius=radius)

        if title:
            self.draw.text((x0 + 14, y0 + 9), title, font=self.font(title_size, True),
                           fill=title_color)
            if self.draw.textlength(title, font=self.font(title_size, True)) > (x1 - x0) - 28:
                self.overflows.append(("title", title))

        y = y0 + 9 + (title_size + 12 if title else 0)
        body_font = self.font(body_size)
        for line in lines:
            self.draw.text((x0 + 16, y), line, font=body_font, fill=body_color)
            if self.draw.textlength(line, font=body_font) > (x1 - x0) - 28:
                self.overflows.append(("line-width", line))
            y += line_gap
        if y > y1 - 2:
            self.overflows.append(("box-height", title or (lines[0] if lines else "")))

    # ── 矢印 ────────────────────────────────────────────────────────────────
    def arrow_head(self, prev, tip, color=ARROW_COLOR, size=13):
        (px, py), (tx, ty) = prev, tip
        dx, dy = tx - px, ty - py
        length = (dx * dx + dy * dy) ** 0.5
        if length == 0:
            return
        ux, uy = dx / length, dy / length
        nx, ny = -uy, ux
        base = (tx - ux * size, ty - uy * size)
        left = (base[0] + nx * size * 0.55, base[1] + ny * size * 0.55)
        right = (base[0] - nx * size * 0.55, base[1] - ny * size * 0.55)
        self.draw.polygon([tip, left, right], fill=color)

    def arrow(self, points, labels=None, color=ARROW_COLOR, width=2, dashed=False,
              label_size=13, label_background=None, head_size=13):
        """折れ線の最後の点に矢印の頭を描く。

        labels は (text_or_lines, (x, y)) のリスト。text は複数行でもよい。
        """
        for index in range(len(points) - 1):
            a, b = points[index], points[index + 1]
            if dashed:
                self.dashed_line(a, b, color, width)
            else:
                self.draw.line([a, b], fill=color, width=width)
        self.arrow_head(points[-2], points[-1], color, head_size)

        for text, xy in labels or []:
            self.text_block(xy, text, size=label_size, color=color,
                            background=label_background)

    # ── 出力 ────────────────────────────────────────────────────────────────
    def save(self, path):
        self.image.save(path)
        return path

    def report(self, label=""):
        if self.overflows:
            print("OVERFLOW WARNINGS" + (f" ({label})" if label else "") + ":")
            for kind, text in self.overflows:
                print(" -", kind, text)
            return False
        print("no overflow" + (f" ({label})" if label else ""))
        return True
