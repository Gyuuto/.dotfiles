---
name: moss-image-prompting
description: OpenMOSS MOSS-Image系モデル（SFT / Base、自然言語キャプション＋タグ列＋JSON Layout）のプロンプト作成ガイド
---

# MOSS-Image Prompting — OpenMOSS MOSS-Image プロンプト作成ガイド

OpenMOSS のオープンウェイト画像生成モデル **MOSS-Image** 系（MOSS-Image-Base / MOSS-Image-SFT、5B 単一ストリーム DiT、2026-10-16 公開、Apache-2.0）に対するプロンプト作成の統合ガイド。以下を統合したもの:

- **公式**: USERGUIDE.md（最重要一次資料・Base 向け）、GitHub README、HF モデルカード（Comfy-Org/MOSS-Image）、ComfyUI 公式テンプレート同梱 MarkdownNote（USERGUIDE 由来の写実）
- **ローカル**: 当リポジトリ `MOSS-Image/README.md` と `MOSS-Image/*.json`（簡略版 + 公式テンプレ 2 写し）の実測解析
- **コミュニティ**: kijai（ComfyUI PR #17095 の高速設定・SLG/バンディング注記）、lodestones、MATLOWAI、KBlueLeaf、Rkkss 等（ヒントとして扱い、公式・ローカルと矛盾するものは併記する）

## Purpose

- MOSS-Image 系（SFT / Base）のプロンプト（positive / negative / Layout JSON）を作成・編集する
- 画像内テキストレンダリング（Poster・ホワイトボード・手書きメモ等、欧文・中文・和文）と要素配置（Layout）を指定する
- 参考画像からキャプション（完成画像の説明）を組み立てる
- バリアントと用途（t2i / レイアウト / edit）に応じたサンプリングパラメータを決める

## Trigger

- `MOSS-Image/` のワークフロー、またはそれに対応する `prompt/` のプロンプト文書を編集する直前（AGENTS.md の指示）
- MOSS-Image に貼るキャプション・Layout JSON・タグ列を作る／直すとき
- 生成結果がテキスト内容・配置・作風に追従しない症状の調整時

## 出典格別の原則

本文中のマークは次の意味を持つ。**（公式）**= USERGUIDE.md / README / 公式モデルカードに記載。**（ローカル）**= このリポジトリで実機確認済み、またはリポジトリ運用則（AGENTS.md・`MOSS-Image/README.md`）。**（テンプレ）**= Comfy-Org 公式テンプレート JSON の MarkdownNote・ノード既定値（USERGUIDE 準拠だが kijai 由来の高速プリセット等の補正が含まれる）。**（社区）**= コミュニティの体験報告。ヒントとして扱い、採用時は実機確認を推奨。公式テンプレートの数値と USERGUIDE が異なる箇所は本文で併記し、**実機運用は実際に読んでいるワークフローの値**を優先する。

## 1. モデルの同定と ComfyUI での使い方

**まず編集中のワークフローの `UNETLoader`（`unet_name`）から版を読む**。ディレクトリ名や記憶から推測しない（AGENTS.md ローカル則）。

| 版 | 特徴 |
|---|---|
| Base | ポストトレーニング無し。CFG 等の蒸留も未実施で、正しい設定で使ってこそ品質が出る（公式）。LoRA 学習の起点。タグ列の公式推奨は主としてこの版向け（公式 USERGUIDE は Base ガイド） |
| SFT | Base を curated データで SFT。テキストのグループ化・レイアウトがより明快（公式）。ComfyUI 公式テンプレートの既定 |

**ComfyUI 配線（公式ネイティブ、プラグイン不要・ComfyUI 0.42.0 以降。Image Edit / Color & Depth Control テンプレートは 0.43.0 以降。ローカル・公式一致）**:

`UNETLoader` → `KSampler`（テンプレは間に `SkipLayerGuidanceDiTSimple`）→ `VAEDecode` → `SaveImage`
- TE: `CLIPLoader` type **`moss_image`**（Qwen3.5 9B 系。ファイル例 `qwen3.5_9b_w4a8_gptq.safetensors`）
- VAE: `flux2-vae_small.safetensors`（FLUX.2 small VAE。**Anima 用の `qwen_image_vae.safetensors` を流用しない**こと。TE は Qwen 系だが VAE は FLUX.2 側）
- 潜在: `EmptyFlux2LatentImage`（サイズは 16 の倍数。§5）
- **`ModelSampling*` ノードは不要**（shift は ComfyUI がモデル検出で自動適用。公式テンプレートにも存在しない — テンプレ）。手動で触る場合は `ModelSamplingAuraFlow` か `ModelSamplingFlux`（`ModelSamplingSD3` は単位系が全く違うので不可 — テンプレ）

**必要ファイルと配置先**（Comfy-Org/MOSS-Image を Hugging Face / ModelScope から入手。数値は公式テンプレ Note のDLサイズ — テンプレ）:

| ファイル | 配置先 | 役割 |
|---|---|---|
| `moss_image_sft_int8_convrot.safetensors`（5.04GB）/ `moss_image_sft_bf16.safetensors` | `models/diffusion_models/` | SFT 版 DiT（VRAM に余裕なら bf16） |
| `moss_image_base_int8_convrot.safetensors` / `moss_image_base_bf16.safetensors` | `models/diffusion_models/` | Base 版 DiT |
| `qwen3.5_9b_w4a8_gptq.safetensors`（9.08GB） | `models/text_encoders/` | TE（type `moss_image`） |
| `flux2-vae_small.safetensors`（249.5MB） | `models/vae/` | VAE |
| `moss_image_edit_lora_rank_64_bf16.safetensors` | `models/loras/` | Edit 版のみ |
| `moss_image_color_depth_control.safetensors` / `moge_3_vitg_fp16.safetensors` | `models/loras/` / `models/` | Color & Depth Control 版のみ |

**注意**: テンプレ複製のノード既定値には TE を `qwen3.5_9b_int8_convrot.safetensors`、VAE を `flux2-vae.safetensors` として参照するものがある（自リポジトリ実測・ローカル）。**実際にダウンロードしたファイル名と照合してローダーを合わせる**こと。存在しないファイル名が残っていても UI 上はエラーにならないことがある。実機構成の稼働実績（2026-12-03 ローカル）: SFT int8 DiT + TE `qwen3.5_9b_int8_convrot.safetensors` + VAE `flux2-vae.safetensors`（`_small` 無し）の組合せでロード・生成成功（25 / 2.5 / er_sde）。

**当リポジトリのファイル**（`MOSS-Image/`）: 簡略版 `moss_image_t2i_comfyui.json`（ネイティブノードのみ・テンプレ既定 25/2.5/er_sde 適用済み）、公式テンプレ写し `moss_image_t2i_official_comfyui_20261128.json`（実機再保存・初回ラン設定保持の現行版）/ `moss_image_t2i_official_comfyui.json` / `moss_image_layout_comfyui.json`（2026-12-03 に旧 `_20261128` 名から rename。サブグラフ完結版・PE・箱描画・SLG 経路込み）。Base / Edit / ColorDepth の完全版は Template ライブラリで「MOSS-Image」と検索するか Comfy-Org/workflow_templates の `templates/image_moss_image_{base_t2i,base_t2i_bboxes,edit,color_depth_control}.json` から取得（ローカル則）。

## 2. プロンプト形式の基本（キャプションスタイル）

- **positive には「完成画像の説明」をキャプションとして書く**。`make me a poster ...` 形式の指示文ではない（公式例がすべて完成画像の記述文。ローカル則・`MOSS-Image/README.md`）。
- **推奨言語は English**（学習データが最も多い — 公式）。中文・その他言語も対応（公式）。和文テキストレンダリングも bilingual 対応の範囲で可能だが、**学習が強いのは英中**で、和文文字の精度は要実機確認（公式+未検証）。
- **長文プロンプト対応: 約 4K トークン**（公式）。短い記述より、色・光・素材・構図まで具体的に書いた方が追従する（公式は長文前提で「長いプロンプトなら CFG 3.0 で十分」と記載。TE が Qwen3.5 9B なので **77 トークン制限はない** — 推測だが Anima 系の同型実測と同方向・未検証）。
- **画像内テキストは引用符（“ ”）で明示的に引用し、改行は `\n` または実改行で書く**。自動改行は期待と違うことがある（公式 USERGUIDE 明記）。
- 出力の生成文字は**校正前提**（レンダリング精度は高いが保証ではない — 公式例の趣旨・ローカル則）。
- 用途別のコア構造（ローカル運用指針。公式例の形を一般化）:
  1. スタイル宣言文（例 `Dark fantasy editorial poster ...`、`Editorial studio photograph ...`）— 作風・メディア・色調を最初の文で
  2. 主体の外見（髪色・瞳・表情・体型）→ 衣装 → 動作/ポーズ（左右明示）
  3. 描画するテキストの内容（引用符 + 改行指定 + 大きさ・フォント・配置の記述）
  4. 背景・小物・照明・構図（カメラアングルは「〜の構図」ではなく画面の説明として書く）

## 3. タグ列の使い方（主として Base）

- MOSS-Image は **自然言語・タグ列・JSON Layout の入力をサポート**（公式）。ComfyUI 公式テンプレートの既定プロンプトはキャプション文（タグ列ではない — テンプレ）。SFT でも通るが、**タグ列の公式推奨事項は USERGUIDE 側、すなわち Base 向け**に書かれたもの（公式）。
- 公式のタグ列推奨順: **Quality → Score → Meta → Year → Character → Series → Artist → General**（公式）。公式例: `best quality, highres, hatsune miku, vocaloid, @foo bar, 1girl, blue hair`
- **アーティストタグは `@` 付き**（公式例の表記。Anima と同じ慣習）。
- キャラは `character name, series` の組で指定（公式例 `hatsune miku, vocaloid`）。タグ綴りの確認はローカル則で `danbooru-tags` ツール（`check` 引数で辞書レベルの存在判定）。**Danbooru web タグページや tags.json を信用しない**（AGENTS.md）。
- タグ列を使う場合も**シーンの詳細記述（§2 の構造）を併記**する（公式は「natural language and structured input の併用を support」と記載。Layout §4 も NL 併用可）。
- Anima 系の `score_*` / `masterpiece, best quality` 骨格は Anima の学習語彙。MOSS の Quality/Score スロットに何を入れるべきかの公式語彙指定はなく、`best quality, highres` 程度の例のみ記載（公式）。**Anima 用の長い negative・quality 文法をそのまま持ち込まない**こと（ローカル則・§6）。

## 4. Layout JSON 指定 ★（配置・テキスト位置の本命）

複雑な構図（ポスター、パネル、複数要素の配置）は **JSON Layout 入力**で制御する（公式。**Experimental 表記あり**）。自然言語と混用可。

**モデル向け JSON 形式**（公式 USERGUIDE。そのまま positive に貼付ける）:

```json
{
  "summary": {
    "meta": ["poster"],
    "canvas": "single",
    "caption": "A minimalist travel poster with a cream background, a blue mountain illustration, and the title EXPLORE at the top."
  },
  "items": [
    {
      "label": "text",
      "caption": "Large dark-blue uppercase title centered at the top.",
      "text": "EXPLORE",
      "bbox": [-416, -384, -288, 384]
    },
    {
      "label": "object",
      "caption": "A flat blue mountain illustration in the lower center.",
      "bbox": [-192, -288, 384, 288]
    }
  ],
  "bbox_coord_space": "abs_centralized",
  "bbox_format": "yxyx"
}
```

- `summary.caption`: 全体の場面・スタイルの説明（**ここが本文。items の caption より先に読まれる前提で全体像を書く**）。`meta` / `canvas` は補助フィールド（公式例に存在。省略系も簡略版 Note では許容と記載）。
- `items[]`: 要素ごとに `label`（`text` / `object` / `character`）+ `caption`（要素の説明）+ `bbox`。文字を描く要素は `text` に描く語を指定（公式）。
- GUI の箱 type が `label` の編集点だが、**公式フロントエンド 1.57.4 の `WidgetBoundingBoxes` バンドルをソース直接確認した範囲では canvas の type は `obj` / `text` の二択のみ（`character` 選択肢なし。非 text 箱は obj として保存）**。type 切替は**箱選択後のみキャンバス上部ヘッダーに obj/text の 2 ボタンタブとして表示**（未選択では出ない）。type=text のとき text 入力欄表示・箱 dblclick でインライン編集、**Delete / Backspace で選択箱削除**、alt+click で重なり箱循環選択、新規箱は obj 既定。人要素の `label: "character"`（初回ラン実測）は `MOSSImageLayoutPrompt` backend 側の下流変換で、obj → object/character の分類規則は未検証（生成 PNG を ComfyUI にドロップして Inspector で実出力を確認）
- `bbox_format: "yxyx"`: `[y_min, x_min, y_max, x_max]`（公式）。
- `bbox_coord_space: "abs_centralized"`: **キャンバス中心基準の実ピクセル座標**。x は右に増加、y は下に増加。1024×1024 なら各軸 −512〜+512。通常の左上原点座標から **W/2、H/2 を引いて変換**（公式）。（SDXL 系プロンプトツール相対の「0〜1 相対座標」との対比で、公式は「解像度・アスペクト比を超えた制御には絶対ピクセル座標が適する」と明記）
- **`bbox` は要求する出力寸法と一致させる**。Gradio/ComfyUI では prompt の JSON と生成 size を同じに（公式）。サイズを変えたら箱の座標も書き換える（公式: 寸法変更だけでは箱は再スケールされない）。

**編集用ドラフト形式との対照**（公式 PE スキルの `compile_prompt.py` が入力にする書式。モデルへはコンパイル後の JSON を貼る — 公式）:

| 形式 | 座標系 | 箱の順序 | キャンバス寸法 |
|---|---|---|---|
| 編集用ドラフト | `abs`（左上原点） | `xyxy` | `width` / `height` 必須 |
| モデル向け prompt | `abs_centralized`（中心原点） | `yxyx` | 省略（生成設定で指定） |

公式変換例: 1536×1024 キャンバスのドラフト箱 `[176,224,800,864]` → モデル向け `[-288,-592,352,32]`。ブラウザ版 **moss-image-layout-editor** は同じコンパイル方式で JSON を作れる（社区）。

**ComfyUI 側で箱を描いて組む流れ**（公式テンプレ `image_moss_image_t2i_bboxes.json` — テンプレ）:
`CreateBoundingBoxes`（キャンバスに箱を描画。`BOUNDING_BOX` 出力＋要素リスト）→ `MOSSImageLayoutPrompt`（要素リストを Layout prompt JSON 化）→ サブグラフの `positive_prompt` へ配線。**このリンクを外すと通常テキストプロンプトに戻る**。箱を 1 つ以上使うなら **prompt upsampler/enhancer は `false`**（ON だと JSON が全面的に書き換えられ箱が消える — テンプレ Note 明記）。`character_boxes` 等は自分の箱番号と照合すること（ローカル則・`MOSS-Image/README.md`）。**テンプレの `CreateBoundingBoxes` には公式デモの要素（`MOSS` 大見出し・`MOSS IMAGE PROJECT`・引用文ブロック×3・苔甲冑の騎士 character）がプリセットされている — caption 欄の差し替えだけではこれら items が残り、雑誌風タイポグラフィと騎士が生成に混入する（2026-12-03 実測 `tmp/moss_image_bboxes_00003_.png`）。使う前にプリセット要素を全削除するか、リンクを外して素テキスト運用へ**。

**箱と散文の所有権ルール**（社区 Layout Studio 実測・公式 tips）:
- **item の caption に画面絶対位置語（`on the left` 等）を書くと散文が箱に勝つ** — キャプションは外見記述に限定し、位置は bbox のみに置く。カメラ・要素間関係（接触など）は `summary.caption` 側へ
- 箱はガイドであり硬い制約ではない。**追従精度は text 箱 > object/character 箱**。contact 等の関係を保証したい 2 要素は箱を重ねる（object 同士の重なりは可、**text 箱同士の重なりは NG** — 公式 tips）
- `background` 入力に IMAGE を繋ぐと暗め表示のトレイス盤になる（公式 docs）。生成出力 PNG を LoadImage して繋げば「実構図の上に箱を置く」運用ができる。ComfyUI の出力 PNG にはワークフローが埋め込まれるので、PNG を再ドロップすれば調整済みキャンバスごと復元される（社区実測）
- Layout 併用の最終生成は CFG 3+（公式短文規定。社区実測では 1MP・2.5 でもテスト可）。`meta` / `palette` は prompt 本文の記述に上書きされうる（社区注記）
- 反復は seed 固定・1 回に位置か散文のどちらか 1 変更だけ

Layout を直接貼る場合（簡略版ワークフローでも可）: 上の JSON を `CLIPTextEncode (positive)` にそのまま貼り、`EmptyFlux2LatentImage` の寸法を一致させる（ローカル則）。

## 5. 生成パラメータ（版別）

| 版 / 出典 | CFG | steps | sampler / scheduler | shift | SLG |
|---|---|---|---|---|---|
| SFT — ComfyUI 公式テンプレ既定（kijai PR #17095 の高速プリセット — テンプレ） | **2.5** | **25** | `er_sde` / `simple` / denoise 1 | 自動（5） | ノードあり・既定 layer 22 scale 0.5（§5） |
| 公式 Python API 既定（参考 — 公式） | 3 | 50 | Flow-matching Euler（既定 scheduler） | 5 | negative 分岐 skip layer 22 |
| **Base — USERGUIDE 推奨（公式）** | **3.0（推奨域 3.0〜6.0）** | **50 以上** | **Euler**（推奨） | 5.0 | 有効必須級（§5） |

- テンプレート既定は「速度優先のトレードオフ」で、公式に近づけるなら 50 steps / CFG 3（テンプレ Note 明記）。
- **CFG**: 長文キャプションなら 3.0 で十分、短文では上げる（公式 USERGUIDE）。Base で 2.5 は下限側（SFT プリセットの値。Base 単体で運用する場合は 3 以上）。
- **SLG（Skip Layer Guidance）**: 公式は 2 変種 — Standard SLG（scale 3、0.01〜1.0）と 2-Pass SLG（uncond skip、推奨 layer 22。22 / 24 / 26 が有効）。**SLG を切ると写実は強くなるが詳細が崩れることがある**（公式）。ComfyUI ではネイティブノード `SkipLayerGuidanceDiTSimple` で有効化（テンプレは layer `'22'` / scale 0.5 / start 0。公式 Python 変種との対応関係は未検証・ローカル注記）。**SLG はアニメ作風を過剰に暴れさせることがある**（kijai — 社区）。アニメ用途で派手すぎる場合は scale を下げるか layer を変えて実験する（社区）。
- **解像度**: 推奨合計画素 **1M / 1.5M / 2M**。外挿域 **0.25M（512×512）〜4M（2K 級）**。アスペクト比自由、**寸法は 16 の倍数必須**（公式 USERGUIDE）。それ以上の拡大は 1.5 倍刻みのリサイズ再レンダリングで段階的に、denoise ≈ 0.6（ローカル則・`MOSS-Image/README.md`。2 段運用の一般則は Anima と同じ）。
- **VRAM 不足**: 解像度を下げる / Sequential / CPU offload（公式 Gradio 設定。ComfyUI では int8 版を使う、bf16 は VRAM 余裕時の差し替え — ローカル）。
- VRAM 逼迫時の experimental LoRA（SFT バンディング低減兼用、strength ≈ −0.5）: Kijai/MOSS-image_experimental `moss_image_sft_lora_blocks_21_to_49_rank_512_bf16`（社区）。

## 6. ネガティブプロンプト

- **公式 USERGUIDE 実測推奨**（Base でテスト済み。SFT テンプレの既定もこれと同一文 — テンプレ）:

  ```text
  nsfw, worst quality, bad anatomy, watermark, jpeg artifact
  ```

- **NSFW シーン: 推奨文から `nsfw` を除去する**（テンプレ既定文は SFW 前提で `nsfw` を含む。negative 側の `nsfw` が望む内容自体を抑制する — ローカル 2026-12-03 テスト）。残りの `worst quality, bad anatomy, watermark, jpeg artifact` は維持し、避けたい体位・行為の短文ガードのみ必要分追加（ガードの効きは未検証）。
- SFW 用途なら `nsfw` を positive 側へ回す運用は不要（MOSS の safety 語彙の学習構造は Anima と違う。negative 側で抑制する上記文をそのまま使う — ローカル）。
- **ネガティブは短く保つ**（ローカル則。公式例には negative を空にする例もある。Anima/SDXL 用の長い negative をそのまま持ち込まない — 社区の一般則「キャプション特化モデルは negative が強すぎると劣化」）。
- 体位・誤読ガード（混同体位を negative に、`camera, photographer` を抑制、等）は Anima §13 の実務であり **MOSS では未検証**。入れるなら短文で追加して実機確認（社区相当のヒント扱い）。
- 文字レンダリング目的では `watermark, text` 系を negative に**入れない**。text 描画が本体の用途では公式推奨文の `watermark` のみを残す（ローカル則: テンプレ既定文自体が `watermark` を含み `text` を含まない）。

## 7. 追従性の原則

MOSS-Image は caption 特化モデル（PE スキルの system prompt が「詳細で自己完結した英語キャプション」への展開を規定 — テンプレ）。Anima の「タグ先頭＋`(x:2)` 重み」文法ではなく、**記述の具体性・順序・Layout 指定**で追従させる（ローカル運用指針。公式根拠は「長文前提」「layout で位置指定」「`\n` で改行指定」）。

1. **最重要要素をキャプションの前半に**（スタイル宣言 → 主体 → 核心の動作 → 描画テキスト → 背景の順）。トークン末尾の情報ほど弱い傾向に備える（Anima 系と同方向の推測・未検証）。
2. **描画テキストは引用符で囲み、改行と配置を本文に書く**（公式）。位置が重要なら §4 の Layout JSON（label `text` + `text` + `bbox`）が本命。
3. **位置・配置は散文で粘らず Layout JSON に移す**（「左上部にタイトル」が効かないときは箱で殴る — ローカル実務）。
4. **重み構文 `(tag:2)` の効きは未検証**（ComfyUI の重み処理は TE 依存）。依存せず、強調は記述の順序・分量・反復で行う（未検証注記）。
5. **同義の重複記述は 1 系統に**（同じ要素を 2 通りに書くとブレる — 社区一般則）。
6. 複数人物は各自の外見・左右・接触関係を 1 人ずつ塊で書く（Anima §3 と同じ実務。タグ列運用なら Character → Series を先頭寄りへ — 公式順）。
7. レイアウト崩れ・文字化けは steps/CFG よりまず **キャプションの具体化と `\n`・引用符の整備**、次に Layout、最後にパラメータ（§13 の順）。

## 8. 参考画像 → プロンプトの手順

`tmp/` の参考画像から MOSS プロンプトを作る場合:

1. **`read-image` で構図を読む**（中立な聞き方・1 回 1 事実 — Anima §11 と同じ手順。人数・左右・肢体の接触先・画面内の文字まで確認）。
2. 文字が含まれる場合は**表記を実物どおり書き出す**（翻訳・正規化しない — 公式 recaption 規則「visible text は原語のまま」）。
3. **公式 recaption スキーマに従い「完成画像の説明」に落とす**（公式 USERGUIDE の caption プロンプトが長/中/短 3 段階 + watermark + borders の JSON を規定。short を骨子に medium/long を要約して正しく、要素の位置が重要なら §4 の Layout JSON へ変換）。タグ行が欲しい場合は `tagger` ツールで Danbooru タグを抽出し、§3 の順に並べて Base 向けタグ列を作る（綴りは `danbooru-tags` `check` で検証）。
4. §2 / §7 の規則で完成キャプションに合成。テキスト描画要素があれば引用符 + 改行 + 配置記述を付ける。
5. 保存は `prompt/` に日本語文書（§12）。

## 9. Prompt Enhancer（PE / prompt upsampler）と ref_image

- 公式テンプレのサブグラフ内には **PE（`TextGenerateV2` + system prompt）** が同梱され、既定は**オン**（テンプレ）。system prompt は「短い・荒い要求（中文可）を、モデルにそのまま投入できる詳細で自己完結した英語キャプションへ展開する。ブランド名・正確なコピー・箱は保持」の内容で、**公式 PE スキルの system prompt と同源**（テンプレ）。
- **Layout 箱をそのまま残したい場合は `enable_prompt_upsampler`（= enhancer）を false**（ON では JSON が全面的に書き換えられ箱が消える — テンプレ Note 明記・ローカル則）。
- 短要求 + PE ON と長キャプション + PE OFF どちらで作るかは用途次第（ローカル）: **校正したい要素（文字内容・箱・キャラ属性）があるなら OFF で自前キャプション**。アイデア展開任せは ON。Base で CFG を上げて運用する場合は PE OFF を推奨（`MOSS-Image/README.md`）。
- **ref_image は PE の LLM にだけ渡される入力。モデル自体は ref_image を使えない**（テンプレ Note 明記）。キャラ一貫性を出したい意図で ref_image だけ置いても無駄（§10 の LoRA / §8 の外見記述へ）。
- ComfyUI 外で作るとき: 公式 Prompt Enhancer スキル（GPT-6 系エージェント向け。`$moss-image-prompt-enhancer`）が caption / Layout 双方のプロンプトを生成し、`compile_prompt.py` でドラフト → モデル向け JSON に変換できる（公式）。

## 10. LoRA・学習・エコシステム（2026-11 時点）

- **学習**: Base / SFT 双方に **KohakuMossTrainer**（full + LyCORIS/LoRA、6GB VRAM〜、混合精度・マルチ GPU）と **DiffSynth-Studio**（公式記載）。**テキストエンコーダは凍結**（公式 USERGUIDE 明記）。Anima の「LLM adapter を学習しない」則と同趣旨。rank/lr の公式数値指針はない。
- **Community LoRA**: `MOSS-Image-SFT-DeBand`（MATLOWAI・縦バンディング低減。詳細 trade-off はカード）、lodestones **SFT-8-steps-dmd**（8 ステップ DMD 蒸留 LoRA。蒸留版の CFG/steps 推奨はカード準拠で未検証）、FP16 変換版（KBlueLeaf・residual-stream rescaling）、Kijai experimental banding LoRA（§5）。
- **高速化**: ComfyUI-Spectrum-MOSS（Rkkss・hidden-state forecasting 系前処理。推奨設定は同 repo）。推論エンジン mossimage.cpp（PyTorch 不要の C++/CUDA）。
- Base への SFT で GIF 生成・参照基生画像（R2I）等の機能を足す方針が公式に明示（few-step 蒸留も開発中 — 公式）。現状の画像編集は §11 の Edit 版テンプレ経由。
- **Anima/SDXL 系の LoRA は流用不可**（単一ストリーム DiT・Muon 学習でアーキテクチャが別 — 推測だが公式 LoRA 資産が専用に揃っていることから整合。社区未確認）。

## 11. Image Edit / Color & Depth Control（ComfyUI 0.43.0+）

- **Edit**: 公式テンプレ `image_moss_image_edit.json` + `moss_image_edit_lora_rank_64_bf16.safetensors`（公式/テンプレ）。編集指示の文型（「Maintaining the same ...」型か）は当リポジトリに写しが無いため**未検証** — 実際のテンプレの Note と system prompt に従う（ローカル則。推測で規則を作らない）。
- **Color & Depth Control**: 公式テンプレ `image_moss_image_color_depth_control.json` + `moss_image_color_depth_control.safetensors`（LoRA）+ MoGe 深度推定（`moge_3_vitg_fp16.safetensors`、Comfy-Org/MoGe）（公式/テンプレ）。
- どちらも ComfyUI 0.43.0 以降 + 対応版へのアップデートが前提（公式 Note: Desktop/Cloud は stable 追従のため nightly 用モデルが遅れることあり）。取得できない場合の報告先はワークフロー issues（Comfy-Org/workflow_templates）— テンプレ。

## 12. 新規プロンプト作成手順（チェックリスト）

1. **版の確認**: 編集中ワークフローの `UNETLoader` から版を読む（§1）。テンプレ写しか簡略版かも判別する。ファイル名が実在モデルと不一致になっていないか照合（§1 注意）。
2. **アクティブワークフローを読む**: 最新日付ファイルがアクティブ。実際の positive / negative / KSampler 値 / PE スイッチ / SLG / LoRA 段を読み、doc と不一致があれば報告（推測で統一しない — AGENTS.md）。
3. **記述方式の決定**: 純キャプション / タグ列併用（Base・§3）/ Layout JSON（配置要求あり・§4）/ PE ON の短要求（§9）。
4. **キャプション作成**（§2 の構造、§7 の順序。描画テキストは引用符 + `\n`）。Layout の場合は箱座標を出力寸法と一致させる（§4）。
5. **negative** は公式推奨文を基準に用途で微調（§6。text 描画なら `text` を入れない）。
6. **パラメータ**は §5 の版別の表と、ワークフローで実際に有効な段（SLG・upsampler・LoRA）とを一致させて doc §4 に書く。
7. **文書保存**: `prompt/` に日本語で `<character>_<topic>_modular_prompt.md`（または `<subject>_<scene>_prompt.md`）。節構成は §1 参考画像解析 → §2 positive（＋Layout JSON）→ §3 negative → §4 パラメータ → §5 調整ノブ。対応ワークフロー（`MOSS-Image/` 配下・日付付き）と `tmp/` 画像への相互参照を書く。**日付付きワークフローは上書きせず新日付を追加**（AGENTS.md）。
8. ローカルで検証できない項目（モデル実在、ComfyUI バージョン、生成結果）は報告に明示。**最終検証はユーザーの ComfyUI ホストでキューして出力確認**（当ホストでは生成不能）。
9. 検証 → §13 のノブで調整 → 文書の調整ノブを更新。

自己チェックリスト:

- [ ] 版（SFT/Base）とテンプレ種別（簡略/完全）をワークフローから確認した
- [ ] positive が完成画像の説明（指示文でなく）で、スタイル宣言が先頭
- [ ] 描画テキストが引用符 + 改行指定付き。text 描画目的で negative に `text` を入れていない
- [ ] Layout を使う場合: 座標が `yxyx` + `abs_centralized` で、**生成寸法（W/2・H/2 控除基準）と一致**、upsampler OFF、箱番号照合済み
- [ ] タグ列を入れる場合 §3 の順（Base 主-target）。綴り検証済みで架空タグなし
- [ ] negative は公式推奨文基準で短文
- [ ] §4 パラメータがアクティブワークフローの実値と一致（CFG/steps/sampler/SLG/PE）
- [ ] Base 運用なら CFG ≥3・steps ≥50・Euler・shift 5 の域を逸脱していない（逸脱時は理由を doc に記載）
- [ ] ref_image に一貫性を期待していない（PE 専用と理解）
- [ ] 未検証事項（重み構文・Edit 文型・和文精度等）を推測で規則化せず「未検証」と明記した

## 13. 調整ノブ（症状 → 対策）

| 症状 | 調整 |
|---|---|
| 生成文字が化ける・抜ける | 引用符で囲む＋` \n`/実改行＋大きさ・フォント・位置の記述を追加 → Layout JSON へ（§4）。steps を域内で上げる |
| 期待と違う位置に文字/要素 | 散文指定を Layout の箱へ移す（§4・§7-3）。箱を使うなら upsampler OFF 確認 |
| 作風が指定と違う | キャプション先頭のスタイル宣言を具体化（メディア種別・色調・線）。PE ON なら一度 OFF して自前キャプションで比較（§9） |
| アニメ作風が暴れる・過剰装飾 | SLG の scale を下げる／layer を 24/26 に／SLG OFF と引き換え比較（§5・社区） |
| 写実に寄りすぎ・詳細崩れ | SLG を公式推奨域で ON（§5） |
| 縦バンディング（SFT） | DeBand LoRA / Kijai experimental ≈ −0.5 / CFG 域内調整（§5・社区） |
| 短いプロンプトで効果が薄い | CFG を域内（SFT: 〜3、Base: 3〜6）で上げる（公式: 短文ほど上げる）。まずキャプションを詳細化（§2） |
| キャラが別人 | 髪色・瞳・衣装を毎回全文で書く（§2・§7-6）。長期一致は LoRA（§10）を前提。Base ならタグ列の Character/Series を追加（§3） |
| 全体がぼやける・詰まらない | steps を上げる（SFT プリセット 25 → 公式域 50）。CFG +0.5（§5） |
| スピード不足 | 25/2.5/er_sde プリセット＋ int8。さらに 8-step DMD LoRA（社区）/ Spectrum（社区） |
| 高解像度で破綻 | 1〜2MP 域へ（§5）。超えるなら 1.5 倍刻み再レンダリング denoise 0.6（ローカル） |
| 絵が構図として崩れる（多要素） | 要素を items に分割（§4）。summary.caption に全体像、items に局所 — 記述の役割を分ける |

## 14. 出典と関連ファイル

**リポジトリのルート**: `\\WISEMAN\yuto\comfyui`

**ローカル（準拠先）**:
- `MOSS-Image/README.md` — 導入・ファイル表・パラメータ表・Layout 要点（本スキル §1/§4/§5 のローカル対応）
- `MOSS-Image/moss_image_t2i_comfyui.json` — 簡略版（MarkdownNote にモデル表/設定/Layout 書式。2026-12-03 に日付なし名へ rename）
- `MOSS-Image/moss_image_t2i_official_comfyui_20261128.json` / `moss_image_t2i_official_comfyui.json` / `moss_image_layout_comfyui.json` — 公式テンプレ写し（2026-11-28 取得時点。capabilities/limits・レイアウトフロー・PE 注記の Note を内蔵。t2i 写しは 2026-12-03 に実機 ComfyUI 0.46.4 で再保存され、同機で生成成功確認済み — §1 実機構成注記参照。日付付き側が 12-03 初回ラン設定保持の現行版、日付なし official とレイアウト版は 12-03 rename で旧 `_20261128` 名の取得時点状態）
- `AGENTS.md`（リポジトリ則）/ `prompt/danbooru_tags_reference.md`（タグ綴り用語集）
- 隣家ガイド: `anima-prompting` スキル（Anima 側の規則。MOSS に無関係な Anima 規則 — qwen_image_vae・score_*・`@artist` 必須論 — を持ち込まないための対照として）

**公式出典**:
- USERGUIDE.md（最重要・Base 向け推奨の本体）: https://github.com/OpenMOSS/MOSS-Image/blob/main/USERGUIDE.md
- GitHub README（概要・examples・API/Gradio 既定・エコシステムリンク・Layout 例）: https://github.com/OpenMOSS/MOSS-Image
- 公式 PE スキル（system prompt = キャプション作風の参照元）: https://github.com/OpenMOSS/MOSS-Image/blob/main/skills/moss-image-prompt-enhancer/SKILL.md
- HF / ModelScope: https://huggingface.co/Comfy-Org/MOSS-Image , https://modelscope.cn/models/Comfy-Org/MOSS-Image , OpenMOSS-Team/MOSS-Image-Base・-SFT
- ComfyUI 公式チュートリアル: https://docs.comfy.org/tutorials/image/moss-image/moss-image
- 公式テンプレート: https://github.com/Comfy-Org/workflow_templates （`templates/image_moss_image_*.json`）
- Technical Report: arXiv:2610.23374（2026-10-19）
- MOSI API プレイグラウンド（2026-10-20〜）: README 記載

**社区出典（ヒント扱い。本文に併記済み）**:
- kijai: ComfyUI PR #17095（テンプレ高速プリセット 25/2.5/er_sde の出典。Note 経由）、https://huggingface.co/Kijai/MOSS-image_experimental （banding LoRA）
- lodestones MOSS-Image-SFT-8-steps-dmd、MATLOWAI MOSS-Image-SFT-DeBand、KBlueLeaf MOSS-Image-FP16-fixed、Rkkss ComfyUI-Spectrum-MOSS、mossimage-cpp/mossimage.cpp、moss-image-community/moss-image-layout-editor
- 学習: https://github.com/Tongyifan-ai/KohakuMossTrainer 、DiffSynth-Studio 公式 docs

**未検証事項（実機確認推奨・規則化していない）**: 重み構文 `(x:N)` の効き、和文テキストレンダリングの精度、Edit テンプレのプロンプト文型、SFT 専用 CFG/steps の公式推奨（USERGUIDE は Base のみ）、SLG ComfyUI ノードと公式 2 変種の対応、DMD LoRA 使用時の推奨設定、`meta`/`canvas` フィールドの効果。
