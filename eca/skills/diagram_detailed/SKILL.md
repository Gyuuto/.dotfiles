---
name: diagram_detailed
description: 詳細な設計図（コンポーネント図・状態遷移図・シーケンス図・入出力図）をPNGで作成する。網羅性重視で資料・レビュー向け
---

# Diagram Detailed — 詳細な設計図を PNG で作る

モジュール／コンポーネント構成やライフサイクル、処理シーケンスを、**情報を落とさずに**
1 枚の PNG にまとめる。再生成できるようスクリプトも一緒に残す。

> 発表資料に載せる簡潔な版は `diagram_slide` スキルを使う。**詳細版は残したまま、
> スライド版を別ファイルとして追加**するのが基本運用。

## Purpose

- モジュールの責務・依存関係・差し替え点・外部 I/O を 1 枚で説明できる図を作る
- 図を生成スクリプトとして残し、実装変更時にすぐ作り直せるようにする
- 文字のはみ出しや重なりを機械的に検出し、人手の確認を最小にする

## Trigger

以下のいずれかに該当する場合に適用する：

- 「このモジュール／ディレクトリの構成図を作って」と依頼された
- 「ライフサイクル」「処理の流れ」「入出力」を図にして説明したい
- 設計書・README 用にアーキテクチャ図が欲しい
- 既存の図が実装とずれたので更新したい

## 依存

- Python 3 + Pillow（`Image` / `ImageDraw` / `ImageFont`）のみ。**新しいライブラリは追加しない**
  （追加が必要なら先にユーザに確認する）
- フォント: Windows は `C:/Windows/Fonts/YuGothR.ttc`（本文）/ `YuGothB.ttc`（太字）。
  無い環境では `diagram_common.py` の `FONT_REGULAR` / `FONT_BOLD` を日本語対応フォントに変える
- 描画ヘルパー: `scripts/diagram_common.py`（このスキルに同梱）

## Steps

### 1. 一次情報を読む（図の内容は推測しない）

1. 対象ディレクトリのツリーを取る（`*.md` の有無を確認。モジュールごとの `.md` があることが多い）
2. 各モジュールの `.md`（Purpose / インタフェース / 設計上の決定）と、ヘッダ（`.h`）を読む
3. 設計書（`docs/*_design.md` など）があれば該当章を読む
4. `git log --stat -3 -- <対象パス>` で**前回からドキュメントが変わっていないか**確認する
   （変わっていれば既存図の文言も直す）
5. 必要なら実装の要所（ライフサイクル、キュー、停止処理など）も読んで裏を取る

### 2. 図の構成を決める

| 図の種類 | 入れるもの |
|---|---|
| コンポーネント図 | 箱（責務 3〜5 項目）、依存の矢印、外部（他ライブラリ・OS・外部プロセス等）、呼び出し方向、注記 3 行 |
| ライフサイクル図 | 状態の箱（状態名 + API 名 + 条件）、遷移ラベル、呼び出しの規則、責務の分担 |
| シーケンス図 | 参加者ごとのライフライン、呼び出し／戻りの矢印、フェーズ帯、入出力の要約 |

- 1 箱あたり **本文 4〜5 行**まで。それを超えるなら箱を分ける
- 図の内容と実装がずれやすい箇所（キューを持つ層、所有権、失敗時の扱い）は必ず書く

### 3. 出力ファイルを決める

```
<docs>/
  make_<name>_diagram.py     # 生成スクリプト（図の内容をここに直接書く）
  diagram_common.py          # スキルの scripts/diagram_common.py をコピーしたもの
  <name>.png                 # 出力（コミットする）
  diagram_tools.md           # 生成方法・ヘルパー仕様・更新手順（初回に作る）
```

- ヘルパーは**コピーして自己完結**させる（スキルフォルダに依存させない）
- スクリプト冒頭に仕様コメント（入力・出力・依存・はみ出し時の挙動）を書く
- 完了時に「`python docs/make_<name>_diagram.py` で再生成できる」ことを伝える

### 4. 描く（キャンバスと寸法）

```python
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from diagram_common import BG, Diagram, ARROW_COLOR, NOTE_COLOR, TITLE_COLOR

W, H = 1680, 1250                     # 詳細版の標準キャンバス

def main():
    if hasattr(sys.stdout, "reconfigure"):          # cp932 コンソール対策
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    dg = Diagram(W, H)
    dg.text((40, 24), "対象モジュール コンポーネント図", size=30, bold=True, color=TITLE_COLOR)
    dg.text((40, 68), "src/<path>/ — モジュールの役割を 1 行で", size=16, color="#555555")
    dg.box((80, 130, 620, 254), "Caller（呼び出し側）",
           ["入出力だけを持つ外側"], "#eaf2fb", "#2e6da4")
    dg.box((80, 330, 480, 470), "Module.cpp（責務）",
           ["本文 1", "本文 2", "本文 3"], "#ffffff", "#4a7cab")
    dg.box((600, 330, 1000, 470), "Helper.cpp（依存先）",
           ["本文 1", "本文 2"], "#f7f7f7", "#7f8c8d")
    dg.arrow([(350, 254), (350, 330)], label_background=BG,
             labels=[("request / result", (366, 268))])
    dg.arrow([(480, 400), (600, 400)], labels=[("call()", (506, 372))])
    dg.text((44, H - 60), "・注記は 3 行まで（設計上の決定や制約を書く）", size=14, color=NOTE_COLOR)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "diagram.png")
    dg.save(out); print("wrote:", out); dg.report()    # no overflow を確認

if __name__ == "__main__":          # この guard を忘れると何も実行されない
    main()
```

> 上のサンプルは最小構成（箱 3 つ + 矢印 2 本）。出力ファイル名は実際の名前
> （`components.png` など）に置き換える。`<name>` のようなプレースホルダは
> Windows ではファイル名に使えないため、そのまま実行しないこと。

**寸法の基準（詳細版）**

| 要素 | 値 |
|---|---|
| キャンバス | 1680×1250 前後（横長） |
| タイトル / サブタイトル | 30 bold / 16 |
| 箱の見出し / 本文 / ラベル / 注記 | 18 bold / 14 / 13 / 14 |
| 行送り `line_gap` | 21（= 本文 14 + 7） |
| 箱の高さ | `9 + (見出しサイズ + 12) + 行数 × line_gap` + 余白 10 |
| 箱の本文の最大幅 | 箱幅 − 28px（超えたら `report()` が警告） |
| 箱どうしの縦の隙間 | 40〜70px（矢印ラベルを置くため） |
| 矢印ラベルの位置 | 矢印の上 22px、左端は `min(x1,x2)+8` |
| ページの余白 | 左右 40px、上下 24px |

**重なりを避けるコツ**

- 帯タイトル（フェーズ見出し）の下は **30px 以上空ける**。ラベルの白背景が帯タイトルを隠す
- 破線（ライフライン）の上に文字を載せるときは `text_block(..., background=BG)` で白背景を敷く
- 折れ線（elbow）の水平区間は**空いている行**に置く。箱を横切らない位置を探す
- 同じ行の箱は高さを揃える。列の中心 x を揃えると縦の矢印がまっすぐになる
- ラベル用の隙間が足りない（幅 < ラベル幅 + 20）なら、箱の幅を詰めるかラベルを短くする

### 5. はみ出しチェック → 直す（繰り返す）

1. `python docs/make_<name>_diagram.py` を実行
2. `no overflow` が出るまで直す。警告の種類：
   - `title` … 見出しが長い → 見出しを短くする
   - `line-width` … 本文が長い → 文言を削る／2 行に分ける／箱を広げる
   - `box-height` … 行数が箱に収まらない → 箱を高くする
3. 直したら再実行。**`no overflow` を確認するまで完了にしない**

### 6. 目視で確認する（必須）

1. `view_image` で PNG 全体を見る
2. 詰まっている箇所（ラベルと箱の境界、帯タイトル、折れ線の角）を PIL で切り出して拡大確認する

   ```python
   from PIL import Image
   im = Image.open("docs/<name>.png")
   im.crop((555, 230, 1100, 350)).resize(((1100-555)*2, (350-230)*2)).save("docs/_z.png")
   ```

3. 重なり・切れがあれば座標を直して再生成（手順 5〜6 を繰り返す）
4. 一時ファイル（`_z*.png` / `_crop*.png`）と `docs/__pycache__` を削除する

### 7. ドキュメントを残す

`docs/diagram_tools.md`（初回作成、2 回目以降は追記）に次を書く：

- スクリプトと出力 PNG の一覧（役割つき）
- 生成コマンド
- 依存（Pillow / フォントパス）
- `diagram_common.py` の公開インタフェース
- 更新手順（一次情報 → スクリプト → 再生成 → 目視 → PNG もコミット）

## Output

- `<docs>/<name>.png`（生成した図）
- `<docs>/make_<name>_diagram.py`（再生成スクリプト）
- `<docs>/diagram_common.py`（ヘルパーのコピー）
- `<docs>/diagram_tools.md`（生成方法・更新手順。無ければ作成）

完了報告に含めること：

- 出力ファイルのパスと、図に含めた要素の要約
- **検証済み**（`no overflow`、全体＋拡大の目視）と**未検証**（一次情報との突き合わせ範囲など）
- 再生成コマンド

## 参考: `diagram_common.py` の API

| 記号 | 役割 |
|---|---|
| `Diagram(width, height)` | キャンバス。座標はピクセル（左上原点） |
| `dg.box(xy, title, lines, fill, edge, title_size=18, body_size=14, line_gap=21, dashed=False)` | 見出し + 本文の角丸箱。はみ出しを記録 |
| `dg.arrow(points, labels=None, dashed=False, color=ARROW_COLOR, label_size=13, label_background=None)` | 折れ線 + 矢印の頭。`labels` は `(text_or_lines, (x, y))` |
| `dg.text_block(xy, lines, size=13, color=BODY_COLOR, background=None)` | 複数行テキスト（`background` で白背景） |
| `dg.text(xy, text, size, bold, color, background=None)` | 1 行テキスト |
| `dg.rounded(xy, fill, edge, radius)` / `dg.dashed_rect(xy, color)` / `dg.dashed_line(a, b, color)` | 枠・破線 |
| `dg.save(path)` / `dg.report(label="")` | 保存 / はみ出し検査の出力（`no overflow` を確認） |
| 色定数 | `BG` / `TITLE_COLOR` / `BODY_COLOR` / `NOTE_COLOR` / `ARROW_COLOR` |

## Notes

- `diagram_common.py` は `diagram_slide` スキルにも同じものを同梱している。
  片方を直したら両方に反映する
- 図の文言は**コードではなくドキュメント（`.md`）に合わせる**。実装とドキュメントが
  食い違う場合はユーザに確認する
- 図の中身（文言・座標）はスクリプトに直接書く。図のために設定ファイルや DSL を作らない
