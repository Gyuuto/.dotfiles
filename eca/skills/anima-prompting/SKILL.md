---
name: anima-prompting
description: CircleStone Anima系モデル（Base / Aesthetic / Turbo、タグ＋自然言語）のプロンプト作成ガイド
---

# Anima Prompting — CircleStone Anima プロンプト作成ガイド

CircleStone Labs の Anima 系（アニメ向け 2B flow-matching 画像生成モデル、Base / Aesthetic / Turbo）に対するプロンプト作成の統合ガイド。以下を統合したもの:

- **公式**: HF モデルカード（`circlestone-labs/Anima`）と ComfyUI 公式チュートリアル、プラットフォーム公式ガイド（§16 出典）
- **ローカル**: 当リポジトリの運用ガイド（`prompt/modular_prompt_guide.md`、`prompt/anima_nsfw_composition_guide.md`、`prompt/anima_tag_extraction_prompt.md`）と `Anima/` ワークフローの実測値
- **コミュニティ**: note / civitai 等の体験報告（調整のヒントとして扱い、公式・ローカルと矛盾するものは併記する）

## Purpose

- Anima 系モデル（Base / Aesthetic / Turbo、および衍生版）のプロンプト（positive / negative）を作成・編集する
- NSFW の構図・動作・部位接触を優先したシーンプロンプトを作る
- 参考画像から Danbooru タグ行を組み立てる
- バリアントに応じてサンプリングパラメータを決める

## Trigger

- `Anima/` のワークフロー、またはそれに対応する `prompt/` のプロンプト文書を編集する直前（AGENTS.md の指示）
- Anima 用タグの綴り・存在を確認が必要なとき
- 生成結果がプロンプトの構図・キャラ指定に追従しない症状の調整時

## 出典格別の原則

本文中のマークは次の意味を持つ。**（公式）**= HF カード等の一次資料に記載（§16 に URL）。**（ローカル）**= このリポジトリで実機確認済みの運用則（AGENTS.md および prompt/ ガイド群）。**（社区）**= コミュニティの体験報告。ヒントとして扱い、採用時は実機確認を推奨。公式とローカルが矛盾する場合は**ローカルで運用し、矛盾の事実をユーザーへの報告に残す**。数値はリビジョンで変わることがあるため、引用時の版（現行 HF 版 / 初期版ミラー）に注意。

## 1. モデルの同定と ComfyUI での使い方

**まず編集中のワークフローのローダーノード（`model_name` / `ckpt_name`）から版を読む**。ディレクトリ名や記憶から推測しない（AGENTS.md ローカル則）。版によって quality タグ（§6）とパラメータ（§9）の規則が変わる。

| 版 | 特徴 |
|---|---|
| Base | 真の base 版。デフォルトの作風は素朴で中立。**quality / artist タグを付けないと特に素朴**（公式） |
| Aesthetic | aesthetic / RLHF 補正の fine-tune。学習時に quality タグを caption から全除去（公式）。§6 の score_* 規則が反転 |
| Turbo | 蒸留（LoRA および merge）。CFG 1・8〜12 steps で安定するよう設計（公式）。「まず Turbo から試すのが良い」（公式） |

**アーキテクチャ**: HF の model tree 上、base model は `nvidia/Cosmos-Predict2-2B-Text2Image`（「Built on NVIDIA Cosmos」）。**AuraFlow 系そのものではない**（社区実装でも ComfyUI は Anima を `image_model="anima"` として別系統検出）。flow-matching である点は共通なので `ModelSamplingAuraFlow` による shift 制御は機能し、**ローカル運用では `ModelSamplingAuraFlow` shift 3.0 のまま維持**（shift 3.0 は公式 Diffusers 設定と一致）。ただし ComfyUI が Anima の shift を自動適用している可能性（二重適用になりうる）は未検証。clip skip の公式定義はない。

**ComfyUI 配線（ローカル則。公式 Comfy docs と一致）**:
`UNETLoader` / `DiffusionModelLoaderKJ` → `ModelSamplingAuraFlow`（shift 3.0）→〔`LoraLoader`〕→ `KSampler` → `VAEDecode`
- CLIP: `qwen_3_06b_base.safetensors`（`CLIPLoader` type=`qwen_image`、text_encoders へ）（公式・ローカル一致）
- VAE: `qwen_image_vae.safetensors`。**交換不可**（代替 VAE にすると発色が変わる — ローカル則。ファイル名の指定は公式も同じ）
- 学習データの anime 部分の knowledge cutoff は 2025-09（公式）。以後の作品・キャラはタグに存在しても出力が弱い。

## 2. プロンプト形式の基本規則

- **Danbooru 形式タグと自然言語（NL）は混在可**。タグ単体・文章単体・混合すべて学習済み（公式）。混在運用がローカル標準（タグ行 → 空行 → NL 段落）。
- 純粋な NL のみの場合、**2 文以上**。短いプロンプトは予期しない結果になる（公式）。
- タグは**小文字**。複数語タグは語間を**スペース**（`long hair`）。ただし**タグ名固有の記号・アンダースコアは正規表記のまま**（キャラタグ `kamishiro_rio`、`ishizu_ishtar`、`siren_(nikke)`、`yu-gi-oh!` 等。`score_*` は唯一下線を含むタグ）（公式＋ローカル）。
- Danbooru と Gelbooru で綴りが違うタグは **Gelbooru 版を優先**（公式）。
- **tag dropout 学習**: 関連する全タグを書く必要はない。欠落タグ・未検証タグは dropout 学習で无害（公式）。書く価値があるのは「見た目を定義するタグ」に集中。
- meta タグ（`highres`, `absurdres`, `anime screenshot`, `official art`）と年代タグ（`year 2025`, `newest`, `recent`, `mid`, `old`, `early`）は公式語彙。ただし `early` 等は意図しない副作用が出たとの報告（社区）。多用しない。
- dataset タグ（`ye-pop`, `deviantart`）は学習データの系統指定。使う場合は**行頭＋改行**で本文から区切る（公式）。
- TE は Qwen-3 0.6B（トランスフォーマ型）で**77 トークン制限はない**（ローカル）。長いプロンプト・単純連結が可能。`BREAK` 由来の社区記述は SDWebUI 系記事の話なので ComfyUI では通常不要。

## 3. アーティスト／キャラクター指定 ★（既存文書 §3 対応）

- **アーティストタグには `@` が必須**。「`@` を付けると効果が強く、付けないと非常に弱い」（公式）。形式は `@artist name`（Danbooru アーティストタグ）。複数アーティストは重みでブレンド（例 `(@zocehuy:1.2)`、平台運用＝社区）。
- アーティスト未指定のプロンプトでは negative の `artist name`（§7）を**そのまま残してランダム作風の混入を抑える**。作家を指定する場合は **positive のタグ行内・NL より前に** `@artist name` を置き、**negative の `artist name` をその作家名に置換**する（ローカル則）。
- キャラクター名は英語の大文字表記に準拠。**名前だけでは効果が弱く、髪色・髪型・瞳・服装を毎回併記**することが公式に推奨（複数人物では特に重要）。タグ綴りは Danbooru 正規表記（`kamishiro_rio`, `ishizu_ishtar`）を保持（ローカル）。作品タグ（`yu-gi-oh!`, `blue_archive` 等）も併記する。
- 複数人数は count タグ（`1girl 1boy`, `2girls` 等）を先頭に置き、人物ごとの属性を列挙する。複数人の途中で `solo` を混ぜると 1 人目のみの solo 扱いになる（ローカル注記）。誰がどこで何をするかは NL で左右・位置付きで記述する（§12・§13）。シーンの登場人物に A/B 等の識別名を与える運用は、タグ経由で固定できる属性（髪色など）と組み合わせると追従しやすい（ローカル実務）。

## 4. タグ語彙と存在確認

- 綴り・意味の辞書は `prompt/danbooru_tags_reference.md`（`tag（日本語の意味）` 形式。コピーするのは英語タグのみ。コンマ区切り=択一、スペース区切り=併用）。§0 必須基本 / §1 女性外見 / §1.5 服装 / §2 女性行動 / §3 男性行動 / §4 情景 / §5 NSFW。
- タグの**存在確認は `danbooru-tags` ツール**で行う（`check` 引数＝辞書レベル・サンプリング非依存の存在判定: EXISTS / ALIAS（正表記が併記される）/ NOT FOUND。`tag` 指定時の `verify` は実在事例との共起集計）。**Danbooru の web タグページや tags.json を信用しない**（Cloudflare で 404 になるため — AGENTS.md）。
- LLM / tagger が吐いた**架空タグ**（見た目の良い推測で発明されたタグ）は、用語集になければ削除するか最も近い正規タグに置き換える（ローカル則）。LLM が高信頼度で推測した装飾・髪色の微細な違いは信頼度が低い — 迷ったら削除する（ローカル則）。

## 5. モジュールプロンプト構成と合成

キャラ（外形）× 衣装 × シーンの**入替軸でブロックを分割**し、完成 positive に合成する。詳細な構造・テンプレート・チェックリストは `prompt/modular_prompt_guide.md`（規範テンプレート: `prompt/little_mermaid_shellprincess_modular_prompt.md`）に従う。要点のみ:

- **軸**: 2 軸（キャラ＋衣装のグローバル × シーン）/ 3 軸（キャラ × 複数衣装 × シーン）。「全体で不変な要素」を固定ブロック、「入れ替えたい要素」を差し替えブロックに切る。
- **合成式**: 1 行目にタグ行を半角コンマで直結（キャラ/グローバル → 衣装 → シーンの順）、以後空行で区切って NL 段落（2 軸＝3 段落、3 軸＝4 段落）。CLIP が Qwen 系なので単純連結でよい。完成 positive はワークフローの `CLIPTextEncode (positive)` にそのまま貼り付け可能にする。
- **タグ行の順序**（ブロック内）: キャラ/グローバル＝品質 → 人数 → キャラ識別 → 作品 → 外観（髪・瞳・肌）→ 衣装 → シグネチャー小物。シーン＝場所 → ポーズ/動作 → 表情 → 季節/光。衣装＝衣装コア → 素材/色彩 → 小物。
- **シーン NL の標準 5 文構造**: 1 場所＋基本ポーズ（手足の左右まで明示）／2 小物の操作（所有格で参照）／3 表情・感情／4 カメラ（角度・距離・画面内位置）／5 照明・季節・ムード。最低 2 文。
- **NL 制約**: シーン NL は代名詞 "She" で開始しキャラ名・外観を再紹介しない（トークン分散でキャラ固定が弱まる）。グローバルの衣装・小物を再記述しない。矛盾するシーンを作らない。手足の使い分けには必ず左右を書く。
- 2 段ワークフローでは**第 2 段も同一の positive / negative** を使う（ローカル則）。

## 6. 標準冒頭ブロック（品質・人数・安全） ★（既存文書 §6 対応）

タグ行の骨格（ローカル全ガイド共通。メタプロンプトの順序と一致）:

```text
masterpiece, best quality, {safe | nsfw | explicit}, {count: 1girl / 1boy / 2girls / 1girl 1boy ...}, ...
```

- 公式の recommended prefix（Base）は `masterpiece, best quality, score_7, safe, `（公式）。品質タグは person 采点系（`masterpiece`〜`worst quality`）と PonyV7 aesthetic 由来の `score_9`〜`score_1` の 2 系統があり、**Base ではどちらでも・両方でも・無しでも動く**（公式）。
- **Aesthetic 版: `score_*` は positive・negative の両方から全面除外**（公式。「陽性側 quality タグは不要、`masterpiece, best quality, ` 残留は OK」「slop に振れる」）。AGENTS.md でも aesthetic 系の変種には score_* を禁止（ローカル）。turbo 版でも score_* なしで運用している（ローカル）。
- Base 版で quality / artist 指定を省略すると作風が非常に素朴になる（公式）。冒頭ブロックと Artist 指定（§3）を忘れない。
- safety（`safe` / `sensitive` / `nsfw` / `explicit`）は**positive と negative の両方**に適切なものを入れるのが公式指示（§7 参照）。プロンプトが短いと望まない内容が出やすい（公式 Limitations）。
- 公式のタグセクション順序 `[quality/meta/年代/safety] [count] [character] [series] [artist] [general]` は、上の骨格とローカル順序の両立形（キャラ→作品→アーティストは冒頭ブロック直後に対応）。セクション内の順序は自由（公式）。

## 7. ネガティブプロンプト

**Anima はネガティブ使用が公式推奨**（「AuraFlow 系だから無指定で動く」ではない — モデルカードに推奨 negative の文言が明記されている（公式））。

- 公式の推奨 negative（Base）: `worst quality, low quality, score_1, score_2, score_3, artist name, blurry, jpeg artifacts, chromatic aberration`。**Aesthetic 版では score_* 項を削除**（§6）。
- ローカル共通部（ほぼ全プロンプトで共通。上記を内包する形）:

  ```text
  worst quality, low quality, blurry, jpeg artifacts, bad anatomy, bad hands, bad feet, extra limbs, extra fingers, deformed, watermark, text, signature
  ```

- **多人物ガード**: 単独人物のプロンプトでは `2girls, multiple girls, 2men, multiple men, solo` 等を negative に（人数指定と矛盾する count タグを抑制）。
- **体位・視点ガード**: 狙う体位と**混同されやすい他体位**（`cowgirl`, `missionary`, `deep penetration`, `kneeling`, `lying`, `all fours`, `on bed` 等）と**視点**（`camera`, `photographer`）を negative に置く。ワークフロー実測（`Anima_controlnet_long_story_lora_comfyui_20261007.json` の negative ノード）もこの形。詳細は §13。
- safety タグの陽陰両指定（公式）: 内容を出す側を positive に（`nsfw, explicit`）、抑制する側を negative に（`nsfw, explicit`）。SFW 用途なら positive `safe` / negative `nsfw, explicit`。
- **注意**: SDXL 用の長い negative をそのまま持ち込むと破綻したとの報告（社区）。negative と quality タグは効きが非常に強く、決まったら触らない方が安定（社区）。Turbo（CFG 1）は guidance 蒸留のため negative が効きにくい（社区）。

## 8. 重み付け

- 形式は `(tag:2)`。**Anima では SDXL 想定より強い値が必要**で、`1.x` はほぼ効かない（公式「higher than typically used for SDXL。例: `(chibi:2)`」＋ローカル）。有効域は 1.5〜2 との報告（社区）。
- **最小限に使う**（1〜2 タグまで）。重みはグローバル側に入れる（全シーンに効く）。
- 正規表記の括弧を含むタグ（`lyrael_(princess_connect!)` 等）の括弧は重み構文と衝突することがある（平台依存の運用注意、社区）。ComfyUI では正規表記のまま素で置き、綴りの確認は §4 のツールで行う。

## 9. 生成パラメータ（バリアント別）

| 版 | CFG | steps | sampler / scheduler | quality タグ |
|---|---|---|---|---|
| Base | 4〜5（初期版カードでは 4〜6）（公式） | 30〜50（公式） | `er_sde` + `simple`（公式 favorites 首位・ローカル標準） | 任意（公式推奨 `score_7`）。§6 |
| Aesthetic | 公式の数値記載なし（Base と同域と考えるのが社区一致）。ローカル documented 既定: CFG 4 / 20〜30 | 同上（ローカル documented 既定 20〜30） | `er_sde` + `simple`（ローカル） | **score_* 陽陰共なし**（公式） |
| Turbo | **1**（公式） | **8〜12**（公式） | `euler` 系で可（「もともと安定」と公式）。negative は効きにくい（社区） | なし（ローカル） |

- **公式 favorites（sampler 別の作風差）**: `er_sde`（中立色・フラット色・鋭い線／首位）、`euler_a`（細く柔らかい線・2.5D 寄り・CFG を少し上げられる）、`dpmpp_2m_sde_gpu`（er_sde 似で多様・暴れる）、`euler`（Turbo / Aesthetic 向き）（公式）。scheduler: `simple` 標準、painterly 志向なら RES4LYF pack の `beta57`（公式）。社区では `uni_pc`+`ddim_uniform` の推奨や「DPM 系は不可」「CFG++ 系 scheduler は CFG 1.5 と併用」という分かれる報告あり — 実験情報として扱い、変更時は実機確認。
- **公式参考設定（Diffusers）**: 30 steps / CFG 5 / Euler + FlowMatchEulerDiscrete / shift 3.0。Civitai 公式 API 既定: 30 steps（25〜35）/ CFG 4（3〜5、「7 は焦げる」）/ euler + simple（平台公式）。ローカル documented 既定（`prompt/modular_prompt_guide.md` §5: CFG 4 / steps 20〜30 / er_sde + simple）はいずれの公式域とも矛盾しない。
- **解像度**: 512²〜1536²、1MP 付近中心（公式）。例: 1280×720（人物片寄せ＋余白の構図）／896×1152（縦の人物重視）／1024²（ローカル＋平台）。1MP 超は 2 段方式で。
- **2 段（HiresFix / LatentUpscale）**: 第 2 段は同一 prompt、denoise ≈ 0.6、steps ≈ 第 1 段の 2 倍（AGENTS.md ローカル則。modular_guide §5: 1.5 倍 latent・10 steps・denoise 0.6・euler）。実測例 `20261007` ワークフローは stage1 CFG 2 / 12 steps / res_multistep / sgm_uniform、stage2 denoise 0.8 という**実験的変形**を含む — 実在構成の記録であって、新規 prompt doc の §4 には documented 既定を書く。**アクティブは最新日付のファイル**なので、その値を読んで doc と不一致になったら報告する（推測で上書きしない）。
- **shift**: 公式は全 variant 共通 unit-flow shift 3.0。ローカルは `ModelSamplingAuraFlow` shift 3 のまま。社区に「8〜9 で安定」という別単位系の報告と、「ComfyUI 自動適用と二重になるかも」との指摘あり（未検証）。変更は要求がない限りしない。
- LoRA strength の実測例: anima-tenpara 0.8 / anima-turbo 0.8 / anima-deadflow 1.0（`Anima/` 実測。参考値）。

## 10. LoRA・ControlNet・画像参照の互換

- **LoRA は Anima 専用タグ付きのみ**（Civitai 公式 API 見解）。SDXL 系 LoRA（Illustrious / NoobAI 等）は非互換（社区一致）。学習は Base 版で行い、**LLM adapter は学習しない**（diffusion-pipe `llm_adapter_lr=0` 等。sd-scripts にも同オプション）。rank 32 なら lr 2e-5 開始（公式 LoRA 学習指針）。turbo LoRA は §9 の CFG 1 / 8〜12 で。
- **ControlNet**: 公式見解は「**Anima 用に新規学習が必要。最終モデルが出るまで意味がない**」（作者回答、HF discussion #59）。社区に LLLite / VACE 系を Anima 版に変換するノード（ComfyUI-Anima-Remap 等）と専用 IPAdapter ノードがある（非公式）。ローカルでは `AnimaLLLiteApply_sdscripts` 経路が**バイパス中（mode: 4）**の実測あり — 有効化は AGENTS.md の「Ask first」該当。
- 顔・キャラの一貫性は社区 IPAdapter より**Reference Latent（`ApplyCosmosReferenceLatent`）＋顔インペインティング**のローカルルートが実績（`prompt/medieval_town_walk_prompt.md` 系）。img2img / edit は Civitai 等の API 側は未提供だが、ローカルワークフローには inpaint 経路が実在する。
- SDXL 系便利ノード（Regional Prompter 等）は使えない前提で、NL で代替する（社区）。

## 11. 参考画像 → タグ行 → プロンプトの手順

`tmp/` の参考画像から Anima プロンプトを作る場合（prompt_memo の依頼形式に対応）:

1. **`read-image` で構図を読む**: 中立な聞き方で（「〜が見えている状態を説明」と聞く。二者択一の選択肢を押し付けない）1 回 1 事実、1 項目 1 文。人数・左右の向き・肢体接触・部位の接触先を具体的に確認する。
2. **`tagger` ツールで Danbooru タグを抽出**（threshold 0.35 / limit 20 が標準。高スコアのみ高信頼）。
3. タグ綴りを §4 で確認（用語集照合 ＋ `danbooru-tags` の `check`）。架空タグは削除か置換。
4. LLM でタグ行化する場合は `prompt/anima_tag_extraction_prompt.md` のメタプロンプトを使う（**Base 版のみ出力先頭に `score_7,` を追記**／Aesthetic・Turbo はそのまま）。
5. §5 / §12 / §13 の規則で完成プロンプトへ合成。複数人物には §3 の識別規則を適用。
6. 保存は `prompt/` に日本語文書（§14）。

## 12. NSFW シーンプロンプト（構図・動作・部位接触）

ローカル NSFW ガイド（`prompt/anima_nsfw_composition_guide.md`）の要旨。キャラ外形より**構図・動作・接触を優先**する場合の規則:

- **重要要素をタグ行の先頭に**（`masterpiece, best quality` 直後）: 構図・体位 → 性器接触 → 動作 → 衣服 → 表情 → 体液 → 背景/照明 の優先順。
- **部位接触タグ**（Anima は挿入描写に弱いことがありタグ＋NL で強調）: `penis_inside_vagina`, `penetration`, `vaginal_penetration`, `pussy_juice` 等。`(penis_inside_vagina:2)` のように強調し、NL でも「誰の何どこが何に触れるか」を明記。
- **体位・動作タグ**: `doggystyle`, `sex_from_behind`, `standing`, `all_fours`, `groping`, `grabbing_hair`, `fellatio`, `missionary` 等。曖昧な体位名だけでなく接触・姿勢の精密タグを組み合わせる（§13）。
- 体液: `sweat`, `pussy_juice`, `cum`, `saliva`, 湿り気 `wet`。NSFW 寄りの表情タグ（`ahegao` 等）は §4 のツールで存在・綴りを確認してから使う（NSFW 学習は Danbooru/Gelbooru 主体で e621 由来の語彙がないため、furry/monster 系の表現は不利 — 社区）。
- 複数人シーン: 誰が左/右・前/後で何をしているかをタグ（`on left`, `from behind`, `between legs` 等）と NL の両方で一致させて指定。A/B 識別名を使う場合は §3。
- safety は陽陰両方（§6・§7）。混同体位ガード（negative）を必ず添える（§13）。

## 13. 追従性の原則 ★（既存文書 §13 対応）

Anima に構図・動作を正確に追従させるための原則（AGENTS.md および `prompt/group_sex_*`, `prompt/missionary_*` 等の文書が引用する原則。旧スキル §13 の後継として同じ番号を維持）:

1. **最重要要素（核心の体位・動作・接触・カメラ指定）をタグ行の先頭に**置き、`(x:2)` で強調する（先頭寄りのトークンが強く追従する）。
2. **同義タグは重ねない**（1 カテゴリ 1 語）。`doggystyle` + `sex_from_behind` のような同義併記は不要。
3. **曖昧な体位タグには精密な構成タグを**（`doggystyle` 単独でなく `all_fours` + 接触タグ等）。曖昧な位置タグ（`from side` 系）より、動作・接触の精密タグを優先する。
4. **位置タグは曖昧でなく精密な方を選ぶ**（画面内左右は `on left`/`on right`、視点方向は具体的接触位置で）。
5. **最も誤解されやすい誤読みに対して negative ガード**を置く（例: フェラチオ指定なら `deep penetration`, `missionary` 等を negative に。ワークフロー実測の negative もこの形）。
6. **カメラ指定に具名カメラ名詞（`camera`, `photographer`）を入れない**。`camera, photographer` は negative に置いて抑制する。
7. **カメラ NL（角度・距離・人物の画面内位置）は NL 段落の先頭に**書く。位置指定が弱い場合はシーンタグ行側に `(dutch angle:2)` 等を移すか CFG を上げる（modular_guide §6）。

多人物の位置・接触の指定も同じ原則（先頭＋重み＋NL で左右接触を明記）。

## 14. 新規プロンプト作成手順（チェックリスト）

1. **版の確認**: 編集中ワークフローのローダーノードから版を読む（§1）。ディレクトリ名では判断しない。
2. **アクティブワークフローを読む**: 最新日付ファイルがアクティブ。既存の positive / negative / パラメータ / 有効な LoRA・ControlNet・HiresFix・`mode: 4` バイパスを読み、doc と不一致があれば報告（推測で統一しない）。
3. **軸とブロックの分割**（§5）または単一シーン構成の決定。
4. **タグ行**を §6 の冒頭＋§5/§12 の順序で作る。綴りは §4 で検証（用語集・`danbooru-tags` check）。
5. **NL 段落**（§5 の 5 文構造、カメラ先頭は §13、左右明示）。
6. **合成**し `CLIPTextEncode` にそのまま貼れる完成 positive にする（§5）。
7. **negative** を共通部＋旧姿ガード＋体位・多人物ガード＋シーン追加で確定（§7）。
8. **パラメータ**を §9 で。対応ワークフローで実際に有効な段（LoRA、HiresFix、バイパス）と §4/§5 の記載を一致させる。
9. **文書保存**: `prompt/` に日本語で `<character>_<topic>_modular_prompt.md`（または `<subject>_<scene>_prompt.md`）。節構成は §1 参考画像解析 → §2 positive → §3 negative → §4 パラメータ → §5 調整ノブ。ワークフローファイルと `tmp/` 画像への相互参照を書く。日付付きワークフローは**上書きせず新日付を追加**。
10. ローカルで検証できない項目（モデルファイルの実在、カスタムノードのインストール）は報告に明示。**最終検証はユーザーの ComfyUI ホストでキューして出力確認**（当ホストでは生成不能）。
11. テスト生成 → §15 で調整 → 文書の調査メモ・調整ノブを更新。

自己チェックリスト（`prompt/modular_prompt_guide.md` §8 の確認リストとも併用する）:

- [ ] 版に応じた quality タグ（Base: 任意／Aesthetic・Turbo: score_* 陽陰共なし）
- [ ] `@` 付きアーティスト指定時は negative の `artist name` を置換済み
- [ ] 冒頭骨格（品質・safety・count）が §6 と一致
- [ ] 同義タグの重複なし・曖昧体位に精密タグ・negative の誤読ガード（§13）
- [ ] NL のカメラ段落が先頭、具名カメラ名詞なし
- [ ] 複数人の左右・接触関係がタグと NL で矛盾しない
- [ ] 綴りは Danbooru/Gelbooru 正規表記でツール検証済み（§4）
- [ ] 完成 positive がそのまま貼り付け可能で、段落構造が §5 準拠
- [ ] §4/§5 のパラメータがアクティブワークフローの有効段と一致（数値は §9 域内）
- [ ] 架空タグなし、不確実タグの削除済み

## 15. 調整ノブ（症状 → 対策）

グローバル（キャラ）側 — 全シーンに効く:

| 症状 | 調整 |
|---|---|
| 別人寄り／キャラがズレる | キャラ名タグに `(キャラ名:2)`、外観タグに重み。または Reference Latent ルート（§10） |
| 衣装がデフォルト姿に退行 | 衣装タグに `(x:2)` ＋ negative の旧姿ガードを確認（§7） |
| シグネチャー小物が消える | `:1.5`〜`:2` ＋ NL の該当文を確認（§5） |
| 髪色・瞳色ズレ | 外観タグに重み＋NL で色を明示 |

シーン側:

| 症状 | 調整 |
|---|---|
| カメラ角度が効かない | カメラ指定をタグ行へ（`(dutch angle:2)`）または CFG +1（§13） |
| 画面内位置が不定 | 位置指定文を段落先頭へ／CFG 上げる（§13） |
| 体位が誤読される（別体位に寄る） | 正しい体位の接触・精密タグを先頭＋重み、誤読側を negative（§13） |
| 挿入が描画されない | `penis_inside_vagina` 系を先頭＋`(x:2)`＋NL 明記（§12） |
| 手足の左右が逆転 | NL の左右記述追加＋タグの位置指定を精密化（§5・§13） |
| 色彩が薄い | CFG +1（`er_sde` はフラット基調。彩度暴走なら下げる） |
| Aesthetic で slop（作風暴走） | CFG を下げる → `score_*` 削除 → `anime coloring` を 1 未満の重みで追加（公式手順） |
| 望まない NSFW 寄り出力 | 陽陰両方の safety タグ＋プロンプトの詳細化（公式 Limitations） |
| 細部が柔らかい | steps を域内（30〜50）で上げる／2 段構成にする（§9） |

## 16. 出典と関連ファイル

**リポジトリのルート**: `\\WISEMAN\yuto\comfyui`

**ローカルガイド（準拠先。更新はこれらの側にも行う）**:
- `prompt/modular_prompt_guide.md` — モジュール構成の本体ガイド（本スキル §5/§6/§7/§15 はその要約）
- `prompt/little_mermaid_shellprincess_modular_prompt.md` — 規範テンプレート
- `prompt/anima_nsfw_composition_guide.md` — NSFW 構図ガイド（§12 の元文書）
- `prompt/anima_tag_extraction_prompt.md` — 画像→タグ行メタプロンプト（§11）
- `prompt/danbooru_tags_reference.md` — タグ用語集（§4）
- 実例: `prompt/forceful_*_prompt.md`, `prompt/group_sex_*_prompt.md`, `prompt/missionary_*_prompt.md`, `prompt/tmp*_composition_prompts.md` 他（§13 引用群）
- ワークフロー: `Anima/Anima_comfyui_20260824.json`（t2i 基準）, `Anima/Anima_controlnet_long_story_lora_comfyui_20261007.json`（実測例）, `Anima/anima_comparison.json`（モデル比較）
- `AGENTS.md`（リポジトリ則。本スキルと矛盾したら AGENTS.md の「Model-family gotchas」側の運用が実機準拠だが、§1 のアーキテクチャ注記を参照して報告すること）

**公式出典**:
- HF モデルカード（最重要一次資料）: https://huggingface.co/circlestone-labs/Anima
- ComfyUI 公式チュートリアル（Anima）: https://docs.comfy.org/tutorials/image/anima/anima
- HF discussion: ControlNet 見解 #59（.../Anima/discussions/59）、学習タグ仕様 #205、sampler 検証 #165
- Civitai: https://civitai.com/models/2458426/anima （turbo LoRA 版注記: CFG 1・8-12 steps: https://civitai.com/models/2560840/anima-turbo-lora ／ 本文は Cloudflare で直接取得不可のため civarchive ミラーで確認）
- Civitai 公式 API recipe（CFG/steps/sampler 既定）: http://developer.civitai.com/orchestration/recipes/anima
- 平台公式ガイド: https://www.mage.space/models/anima/prompting-guide , https://yodayo.com/posts/7bc3e4a3-a0ed-46ea-b157-060786f15146

**社区出典（ヒント扱い。矛盾する値は本文に併記済み）**:
- note（日本語）: hkmclab（NL 主体運用）, akirau338（タグ土台＋NL 補正、shift 8-9 等）, stick_gen（フィールド分割運用）
- civarchive: articles/30357/about-anima-settings（settings 詳説）, articles/33857（作者本人の prompting guide 相当。本文未取得）
- comfy.icu/node/Sigmax-AnimaSigmaScheduler（shift 3.0 共通の整理）, github.com/KeithZ117/Comfyui-anima-sampler（Diffusers 設定引用）
- github: shin131002/ComfyUI-Anima-Remap（ControlNet 変換）, Wenaka2004/comfyui-anima-ipadapter 他, hybskgks28275/ComfyUI-Anima-NAG（Cosmos 系統検出の根拠）, cyberdeliaAI/ComfyUI-anima-Resolutions

**未確認事項（実機確認推奨）**: 作者本人の Civitai prompting guide 本文（Part 4/5）、ComfyUI テンプレートの ModelSampling 有無（shift 二重適用）、Aesthetic 専用 steps/CFG の公式値、clip skip。

## 付録 A. 旧セクション番号との対照（参照用）

`prompt/` の既存文書には**旧スキル（旧プロファイル下の `skills\anima_prompting`）の節番号**を引用するものが多数残っている。§13（追従性）と §3（アーティスト/キャラ）は本スキルで番号を維持し、§6 も冒頭骨格として同じ番号を保っている。ただし旧文書側では §6 が「ネガティブ」として参照されるなど、旧番号の使われ方には文書間の不一致が確認されているため、下表は**内容検索の指針**として使い、迷ったら §14 の手順で該当内容にあたること。

| 旧番号が各文書で参照していた内容 | 新（本スキル） |
|---|---|
| 版別・Aesthetic 品質タグ（旧 §1） | §1（版の同定）＋ §6（品質タグ・版別規則） |
| パラメータ（旧 §2） | §9 |
| 基本ルール・タグ表記（旧 §3） | §2 ＋ §3（同じ番号で維持） |
| 安全タグ（旧 §4） | §6（冒頭 safety）＋ §12（NSFW） |
| 冒頭骨格・品質アタリ（旧 §6） | §6（同じ番号で維持） |
| ネガティブ（これも旧 §6 と参照されている） | §7 |
| 拡張（LoRA / ControlNet 等、旧 §9） | §10 |
| 追従性原則（旧 §13） | §13（同じ番号で維持） |
| 「Danbooru タグスキル」（旧 `skills\danbooru_tags`、現存せず） | §4（タグ語彙）＋ `danbooru-tags` ツール |
