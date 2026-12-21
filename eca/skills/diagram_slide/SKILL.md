---
name: diagram_slide
description: スライドに載せる簡潔な図（16:9・1920×1080・大きい文字）をPNGで作成する。詳細図とは別ファイルで出力する
---

# Diagram Slide — スライド用の簡潔な図を PNG で作る

詳細な設計図（`diagram_detailed` スキル）を、**発表・報告スライドに貼れる形**に作り直す。
1 スライド = 1 メッセージに絞り、文字を大きく、行数を減らした版を作る。

> **詳細図は消さずに残す。** スライド版は別ファイルとして追加する
> （例: `docs/slides/*_slide.png`）。詳細版は資料・レビューの根拠、スライド版は説明用。

## Purpose

- 詳細図は情報が多く、そのままでは投影で読めない → 要点だけの版を用意する
- 16:9（1920×1080）で作り、PowerPoint / Google スライドにそのまま貼れるようにする
- 詳細版との対応（出典・参照先）を図の中に明記し、辿れるようにする

## Trigger

以下のいずれかに該当する場合に適用する：

- 「スライドに載せる版を作って」「発表用に簡略化して」
- 既存の構成図・シーケンス図が「大きい／情報が詰まりすぎ」と指摘された
- 報告資料用に 16:9 の図が必要

## 依存

- Python 3 + Pillow のみ（**新しいライブラリは追加しない**）
- フォント: `C:/Windows/Fonts/YuGothR.ttc` / `YuGothB.ttc`
- 描画ヘルパー: `scripts/diagram_common.py`（このスキルに同梱。`diagram_detailed` と同じ内容）

## Steps

### 1. 詳細版から要点を抜き出す（新規に書き起こさない）

1. 元になる詳細図（`docs/<name>.png` / `docs/make_<name>_diagram.py`）と、
   その根拠の `.md` を読む
2. スライドを分ける。**1 スライド 1 メッセージ**を目安に 2〜3 枚に分割する
   - 例: ① コンポーネント（部品の責務）② ライフサイクル（状態と入出力）③ 処理の流れ
3. 各スライドで**落とす情報**を決める：引数の列挙、エラーコード、将来構想、細かい実装名、
   注記の 4 行目以降。落とした情報は詳細図への参照 1 行でカバーする

### 2. キャンバスと文字サイズを固定する

| 要素 | 値（1920×1080 / 16:9） |
|---|---|
| キャンバス | 1920×1080（4:3 なら 1440×1080） |
| タイトル / サブタイトル | 46 bold / 24 |
| 箱の見出し / 本文 | 26 bold / 20〜21 |
| 注記 / 矢印ラベル | 18 / 22 |
| フッター（出典・参照） | 17（色は薄いグレー） |
| ページの余白 | 左右 60px、上下 40px |
| 箱どうしの間隔 | 56〜80px（縦の矢印は列の中心 x に揃える） |

### 3. スライドの型に当てはめる

**コンポーネント（1 枚）**

- 上: 外側（呼び出し側）1 箱 → 下: 対象モジュールの破線枠 → 最下段: 外部（他ライブラリ / OS / 外部プロセス等）
- 破線枠の中は **2 行 × 3 列 = 6 箱**まで。各箱は見出し + **2 行**
- 矢印は 5〜6 本まで。ラベルは 1〜2 語（`request / result` など）

**ライフサイクル（1 枚）**

- 状態は**横 1 列**に並べる（詳細版の縦の段を横に倒す）。箱は 5 個まで
- ループや例外は箱の下に注記箱 1 つ（見出し + 2 行）
- 下段に「入力」「出力」の 2 箱（各 3 行まで）
- 箇条書きは最後に 3 行まで

**処理の流れ（1 枚）**

- ライフラインは 4 本まで。ヘッダは見出し + 補足 1 行
- 矢印は 6〜8 本まで。セットアップ（create / configure / start）は別スライドに分ける
- 実線 = 呼び出し・処理、破線 = 戻り値
- 各矢印ラベルは 1 行（22px）。補足は 18px で矢印の下に置く
- 最下段にまとめの枠（3 行まで）

### 4. 描く

```python
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from diagram_common import BG, Diagram, ARROW_COLOR, NOTE_COLOR, TITLE_COLOR

W, H = 1920, 1080
T_SIZE, SUB_SIZE, BOX_TITLE, BOX_BODY = 46, 24, 26, 21

def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    dg = Diagram(W, H)
    dg.text((60, 34), "スライドのタイトル（結論）", size=T_SIZE, bold=True, color=TITLE_COLOR)
    dg.text((60, 94), "1 行のサブタイトル（何の図か）", size=SUB_SIZE, color="#555555")
    dg.box((100, 350, 600, 500), "Module A",
           ["責務 1（例: 受け付け）", "責務 2（例: 結果の保持）"], "#ffffff", "#4a7cab",
           title_size=BOX_TITLE, body_size=BOX_BODY, line_gap=28)
    dg.box((680, 350, 1180, 500), "Module B",
           ["責務 1（例: 処理）", "責務 2（例: 外部への依頼）"], "#ffffff", "#4a7cab",
           title_size=BOX_TITLE, body_size=BOX_BODY, line_gap=28)
    dg.arrow([(600, 425), (680, 425)], label_size=22,
             labels=[("call()", (610, 388))])
    dg.text((60, 1024), "出典: src/<path>/*.md  ／  詳細な図: docs/<name>.png",
            size=17, color="#7a8895")
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "slides", "slide.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    dg.save(out); print("wrote:", out); dg.report("slide.png")

if __name__ == "__main__":          # この guard を忘れると何も実行されない
    main()
```

> 上のサンプルは最小構成（箱 2 つ + 矢印 1 本）。出力ファイル名は実際の名前
> （`components_slide.png` など）に置き換える。`<name>` のようなプレースホルダは
> Windows ではファイル名に使えないため、そのまま実行しないこと。矢印ラベルは
> 箱の隙間に収まる長さ（`call()` 程度）にする。

- 出力先は `docs/slides/` など、詳細図と分かるフォルダにする（ファイル名は `*_slide.png`）
- 3 枚まとめて作るなら 1 スクリプト（`make_<name>_slides.py`）で関数を 3 つに分けて出力する
- フッターに必ず「出典」と「詳細な図のパス」を 1 行入れる

### 5. はみ出しチェック → 直す

1. スクリプトを実行し、**全画像で `no overflow`** を確認する
2. 警告の種類と対処：`title`（見出しを短く）/ `line-width`（文言を削る）/ `box-height`（箱を高くする）

### 6. 目視で確認する（必須）

1. `view_image` で 3 枚とも全体を見る
2. 情報量が多いスライドは切り出して拡大確認する

   ```python
   from PIL import Image
   im = Image.open("docs/slides/<name>_slide.png")
   im.crop((555, 230, 1100, 350)).resize(((1100-555)*2, (350-230)*2)).save("docs/slides/_z.png")
   ```

3. 見るポイント：**紙芝居として読めるか**（左上から右下へ流れるか）、投影で本文 20px が読めるか、
   ラベルの白背景が帯タイトルや他の行を隠していないか
4. 直したら再生成。一時ファイル（`_z*.png` / `_chk*.png`）と `__pycache__` を削除する

### 7. ドキュメントを更新する

`docs/diagram_tools.md`（無ければ作成）に次を追記する：

- スライド版のスクリプトと出力 PNG の一覧（詳細版とは別表にする）
- 生成コマンド
- 「詳細版は残し、スライド版は別ファイルで出力する」方針

## Output

- `docs/slides/<name>_slide.png`（16:9・1920×1080）— 分割した枚数ぶん
- `docs/make_<name>_slides.py`（再生成スクリプト）
- `docs/diagram_common.py`（無ければヘルパーをコピー）
- `docs/diagram_tools.md` の追記

完了報告に含めること：

- 作成した枚数と各スライドのメッセージ（1 行ずつ）
- **詳細版からの削減内容**（例: 7 箱 × 4〜5 行 → 6 箱 × 1〜2 行、18 ステップ → 7 ステップ）
- **検証済み**（全画像 `no overflow` + 目視）と**未検証**（実スライドへの貼り付け確認など）
- 再生成コマンドと、4:3 にする場合の変更点（`W, H = 1440, 1080`）

## 参考: `diagram_common.py` の API

| 記号 | 役割 |
|---|---|
| `Diagram(width, height)` | キャンバス。座標はピクセル（左上原点） |
| `dg.box(xy, title, lines, fill, edge, title_size=18, body_size=14, line_gap=21, dashed=False)` | 見出し + 本文の角丸箱。はみ出しを記録 |
| `dg.arrow(points, labels=None, dashed=False, label_size=13, label_background=None)` | 折れ線 + 矢印の頭 |
| `dg.text_block(xy, lines, size=13, color=BODY_COLOR, background=None)` | 複数行テキスト（`background` で白背景） |
| `dg.text(xy, text, size, bold, color, background=None)` | 1 行テキスト |
| `dg.rounded(xy, fill, edge, radius)` / `dg.dashed_rect(xy, color)` / `dg.dashed_line(a, b, color)` | 枠・破線 |
| `dg.save(path)` / `dg.report(label="")` | 保存 / はみ出し検査の出力 |
| `dg.font(size, bold=False)` / `dg.draw` | 中央揃えなど細かい描画をしたいとき用 |

## Notes

- `diagram_common.py` は `diagram_detailed` スキルにも同じものを同梱している。
  片方を直したら両方に反映する
- 詳細版と文言が食い違わないよう、**スライド版を作ったら詳細版の内容も確認**する
  （ドキュメントが更新されていれば両方直す）
- 1 スライドに欲張らない。入りきらないときは**枚数を増やす**（文字を小さくしない）
