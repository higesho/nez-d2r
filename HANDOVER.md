# Nezeramontias → Diablo II: Resurrected 移植プロジェクト 引継ぎ書

更新: 2026-09-07

> **正典は `CURRENT_STATUS.md`（§11.5〜§11.35 が最新）。** 本書は入口で、「何がどこにあり、どう触るか」を最短で掴むためのもの。矛盾したら CURRENT_STATUS が正。
>
> 2026-09-06 以前の本書（8/25〜26 のクラッシュ切り分け記録。結論は後に撤回済み）は git 履歴に残っている: `git show 21c1ec6:HANDOVER.md`

---

## 1. 現在地（2026-09-07）

D2 1.10 用の大型 MOD「Nezeramontias 1.09」を D2R 3.3.93787 へ移植するプロジェクト。**移植は実用段階に達し、2026-09-06 に公開済み。**

- 公開先: **https://github.com/higesho/nez-d2r**（MIT、Release タグ `v2026-09-06` に配布 zip）
- 主要ゲームプレイは実機で動作（町・戦闘・ドロップ・合成・魂システム・拡張インベントリまで確認済み）

**実機で未判定**（報告待ち）:

- Pit Level 2 への進入（同梱 DS1 を D2R が読むか）
- Elixir / Book of Learning / Bag of Experience（`pSpell 3` の stat 制限）
- Nez 追加スキルのツールチップ本文（descline 番号の付け替え）

**未対応（設計上の制限）**:

- Socket Screwer の 2 穴目以降（D2R の `sock` は「N 個に設定」で加算ではない）
- `cro` と `cr2` が資産 `nez/invcross` を共有（cr2 の 2 枚が cro の絵）
- `Harem1.ds1` 欠落（公式 Harem で代替）
- クラシック表示モードでは拡張インベントリ／キューブがずれる（HD 前提）

---

## 2. 環境

| 項目 | 値 |
|---|---|
| 対象ゲーム | Steam 版 D2R **3.3.93787**「Infernal Edition」 `<Steam>\steamapps\common\Diablo II Resurrected\`（AppID 2536520） |
| 配備先 | `<Steam>\...\Diablo II Resurrected\mods\nez\nez.mpq\`（MPQ ではなくフォルダ） |
| 起動 | `steam.exe -applaunch 2536520 -mod nez -txt`（`-w` でウィンドウ） |
| セーブ | `modinfo.json` の `savepath: "nez/"` → `Saved Games\Diablo II Resurrected\mods\nez\` に隔離 |
| ゲーム側ログ | `<Steam>\...\Diablo II Resurrected\blz-log.txt`（**実行ごとに上書き**。アセット解決失敗が `File not found "..."` で出る） |
| 原本 MOD | `Nez mod 1.10\nez109.mpq`（104MB、MPQ v1、2,032 ファイル。**DLL/EXE/パッチは皆無の純データ**） |
| 参考 MOD | `D:\Diablo II Resurrected\mods\Eastern_Sun_Resurrected\`（3.x 対応の実働 MOD。Battle.net 版 3.0） |
| ユーザー環境 | Windows 11 / 日本語ロケール。D2R 3.3 には **Warlock**（Nez に存在しない新クラス）がある |

---

## 3. 日常の作業手順

### 3.1 ビルド・検証・配備

```bash
python tools/build_d2r33.py         # build/d2r33/nez/nez.mpq を生成
python tools/verify_d2r33_build.py  # 静的検証。PASS しないものは配備しない
```

配備は**必ず退避してから**。専用スクリプトは無く手作業:

```bash
mv "<Steam>/.../mods/nez/nez.mpq" "<Steam>/.../mods/nez/nez.mpq.<label>-<日時>"
cp -r build/d2r33/nez/nez.mpq "<Steam>/.../mods/nez/"
```

**テストビルドを配備したまま zip を作らないこと。** `NEZ_ITEM_TEST=1` / `NEZ_SOUL_TEST=1` の版はキューブに検証用レシピが入る。配布前に通常ビルドで再配備する。`NEZ_SOUL_TEST` 版は配布禁止指定。

### 3.2 公開（GitHub）

公開先は **https://github.com/higesho/nez-d2r**（変愚HD2D と同じアカウント）。ローカル `C:\Project2\nez109` がそのまま git リポジトリで、`origin` 登録済み・ブランチ `main`。

更新はこの 3 行だけ:

```bash
git add -A
git commit -m "変更内容を一行で"
git push
```

配布 zip は **Releases** のアセットとして上げる（リポジトリには入れない。1 ファイル 100MB 上限、Release は 2GB）。ブラウザで `/releases/new` → タグを作成（`v2026-09-06` 形式）→ zip をドラッグ＆ドロップ → Publish。`python tools/package_mod.py` で作った `dist/nez-mod-<日時>.zip` を使う。

**環境**: `gh` CLI は未インストール。Git Credential Manager が導入済みで認証は保存されているため、`git push` でサインインを求められない。

#### 公開範囲の線引き（最重要）

**`.gitignore` はホワイトリスト方式**（先頭の `/*` で既定全無視 → `!` 行で再包含）。作業ツリーが 36GB あるので、この既定拒否は意図的。**`git add -A` を誤って叩いても巨大物は入らない。**新しく公開したいものが出たら `!` 行を足す。

| 公開する | 公開しない |
|---|---|
| `tools/` `docs/` `dist_docs/` `hd_overrides/` | `build/` `dist/` `d2r_data/` `extracted/data/` `vanilla/` `Nez mod 1.10/` `ErrorLog/` |
| `extracted/redecoded/`（**ソース公開の実質**） | `tools/cascview/`（再配布不可）、`tools/reference/D2MOO/`（MIT だが 18MB）、`tools/mod-strings.json`（Nez のテキスト由来） |
| `CURRENT_STATUS.md` `HANDOVER.md` `README*.md` `LICENSE` | |

計 337 ファイル / 約 30MB。Blizzard 由来の生データと原本 mpq は一切含めていない。

#### `.gitattributes`（消さないこと）

`extracted/redecoded/** -text` を指定してある。**これが無いと、非 Windows 環境でクローンした人が復号器を再実行したときに全行差分になり、README に書いた検証手順（`authoritative_bindec.py` 再実行 → `git diff` が空なら原本どおり）が成立しない。** 一次データは元から CRLF で、Git に正規化させてはいけない。

#### 公開前に必ずやること

- **ローカルパスの除去。** `shisy`（Windows ユーザー名）、`SteamLibrary`、メールアドレス、社名が追跡ファイルに入らないようにする。md は `%USERPROFILE%` / `<Steam>`、py は `C:\Users\<you>`（`%USERPROFILE%` は Python で展開されないため）。確認は `git grep -I -i -c shisy` 等
- コミット用メールは `higesho@users.noreply.github.com`（実アドレスを公開履歴に残さない）

#### 権利とライセンス

- **MIT License**（`Copyright (c) 2026 higesho`）。対象は自作の `tools/` `docs/` と復号結果のみで、**元データの著作権は原作者に帰属**すると README で書き分けてある
- **方針（ユーザーの判断。蒸し返さない）**: Nez は公開停止から 10 年以上で作者と連絡を取る手段が無く、ModDB も第三者が上げていた。Blizzard は D2R の MOD を推奨している。よって**ソースも zip も公開し、連絡があれば対応する。** README の権利セクションに明記済み

#### ドキュメント構成（日英）

| 日本語 | English | 用途 |
|---|---|---|
| `README.md` | `README.en.md` | リポジトリ表紙。導入・ビルド・検証・不具合報告 |
| `docs/PORTING_NOTES.md` | `docs/PORTING_NOTES.en.md` | 変更点・D2R の制限・対応方法（利用者向け） |
| `dist_docs/README_JA.txt` | `dist_docs/README_EN.txt` | 配布 zip 同梱。`package_mod.py` が `{stamp}` を差し込み UTF-8 BOM + CRLF で書き出す |

`package_mod.py` は PORTING_NOTES 2 種と `docs/nez-spoiler.html` も zip ルートへコピーする。**片方の言語だけ直して放置しないこと。**

---

## 4. 最重要の技術的事実

### 4.1 MPQ 内の TXT は囮

`nez109.mpq` の TXT はバニラ相当・旧版・列不足で、BIN と行順も一致しない。**一次資料にならない。**本物の MOD 値はコンパイル済み BIN にある。

正式な復号出力は **`extracted/redecoded/`**（全 86 表・37,335 レコード）。旧 `extracted/decompiled/` は統計推定を含むので比較専用、ビルド入力にしない。

**教訓（重要）**: 囮 TXT から学習したアンカーは「公式行不変」を前提にしており、Nez が公式行を書き換えている限り常に誤る。**BIN 由来カタログを優先**し、BIN 生値→配備値の往復検査（`build/audit/b_build_impact.py`）で確認する。宝箱クラス参照が 161 行ズレていた件（§11.33）はこれで発見した。

### 4.2 1.10 BIN 形式

- 全 excel BIN: `u32 件数 + 固定長レコード`。文字列はインラインまたは参照インデックス
- **アイテム参照はグローバル番号**（weapons→armor→misc の連結順）
- **文字列参照は tbl ID**（string.tbl=idx+0 / patchstring=+10000 / expansionstring=+20000）
- **計算式はバイトコード**。セルは i32 オフセット（-1=空）で `*code.bin` を参照
  - opcode: `00`=END, `01 n`=call(0=min,1=max,2=rand,3/5=skill(id.field)), `04 v`=変数, `07 b`=u8 定数, `08 lo hi`=u16 定数, `10`=+, `11`=-, `12`=*, `13`=/, `0A`=<, `15`=単項マイナス, `16`=三項
  - 変数表(skills 文脈): 0..16=ln12,dm12,ln34,dm34,ln56,dm56,ln78,dm78,par1..par8,lvl / 17=edmn, 18=edmx, 20=toht, 38=edns, 40=ulvl, 41=blvl, 49-53=enma,exma,edma,enms,exms
- **levels.txt は levels.bin + leveldefs.bin に分割**コンパイルされる。復号器が `levels_merged.txt` へ統合する。旧 TXT に無い `mon11-21` `nmon11-21` `umon11-14` に BIN 実値あり
- **treasureclassex.bin**: name char[32] / picks i32@32 / ヘッダ u16 群@36-55 / Item1-10=char[64]×10 @56+64i / Prob1-10=u32×10 @696
- **cubemain.bin**(328B): enabled/ladder/min diff/class/op は u8、param/value は i32、numinputs は i8@16、version は u16@18。入力 7×8B は `[flags:u16, entity:u16, one-based ref:u16, quality:u8, quantity:u8]`。出力 3×84B の各 mod は `property:i32, param:u16, min:i16, max:i16, chance:u16`
- **monpreset.bin**(4B): `[Act:u8, 種類:u8, ID:u16]`。種類 0=monplace / 1=monstats / 2=superuniques
- **スキル ID は行番号**。Nez スキルは公式より +72 ずれるので、数値でスキルを指す列（func-12 の min/max、setitems の apar 等）は再解決が要る

### 4.3 D2R 3.3 の制約（いずれもクラッシュ／不具合の実績あり）

1. **ItemStatCost は 508 行**（509 行で Battle.net 接続時に停止）。現在ちょうど満杯。行を足すなら同数を削る
2. **文字列キー用の固定メモリ枠**（キー約 460KiB / 本文約 1.3MiB）。Nez 独自 4,285 件は衝突なしの短いキー（ID 30,000〜34,284）へ圧縮済み。長い元キーへ戻さない
3. **アイテムコードは 3 文字まで。** 4 文字は HD マニフェストを引けず、アイコンも落下モデルも `[default_unit]` に落ちる。Nez の 4 文字 1,365 件は 3 文字へ振り直し済み（参照 11,600 箇所）
4. `data\global\dataversionbuild.txt` に **`93787` の 5 バイトのみ**（改行を付けるとバージョン不整合警告）
5. 文字列キーの欠落は**警告のみ**でクラッシュしない

---

## 5. D2R 固有の落とし穴（移植中に確定。他の MOD にも効く）

- **MOD 同梱のレガシー DS1 は無視される。** D2R は自前のレベル定義を読むので、サイズが食い違うと部屋構築の幅検査で Halt する（§11.29）
- **ゲーム作成時に、配置モンスターの全モードの COF を開く。** 1.10 と違い、欠けていると Halt（§11.12）
- **HD アニメ同期の条件は「別名先トークン＋モード＋個体の BaseW」の animdata レコード。** 無いと死体まで凍る（§11.32）
- **MOD 側の `data/global` 同梱資産は、1.10 と同一バイトでも D2R 版を丸ごと置き換えて 3.x の追加分を消す**（animdata がこれで壊れた）
- **絵とモデルは足せない。** `data/hd/character` は 215 フォルダ固定で空き枠は実質ゼロ。公式 HD モデルの一部（80 件）は定義だけでメッシュが無く透明になる。追加要素はすべて既存アセットへの別名割当で実装する
- **スキルアイコンシートは横一列のみ**（`u = frameIndex / frameCount`、V にフレーム番号が入らない）。テクスチャ幅 16,384px 上限。複数シートのアイコンが隣り合う箇所があるため**全シート同一フレームサイズ**が必要 → 現在 157 フレーム / 102px に統一（公式 130px）
- **Iron Golem の素材は装備可能アイテムのみ。** Golem Gear は防具表へ移し、必要筋力 9999 で着られなくしてある

---

## 6. ツールチェーン（`tools/`）

**現行の主系統**（引数なしで動く）:

| ファイル | 役割 |
|---|---|
| `extract.py` | `nez109.mpq` → `extracted/data/` |
| `authoritative_bindec.py` | 1.10 固定構造による全 86 表の BIN 復号 → `extracted/redecoded/` |
| `verify_authoritative_redecode.py` | 件数・サイズ・未解決値の検査 |
| `build_d2r33.py` | 公式 3.3 を土台に Nez 差分を三方向マージ → `build/d2r33/` |
| `verify_d2r33_build.py` | 静的検証（コード長・アイコン枚数・スキル参照・TC 名など） |
| `package_mod.py` | 配布 zip 生成（`dist_docs/` の日英 README も同梱） |

**補助**: `make_test_saves.py`（テスト用セーブ生成）、`make_panel_backgrounds.py`（拡張インベントリ／キューブの背景）、`build_spoiler.py`、`make_decision_pages.py`（見た目の名寄せ判断ページ）、`dccdec.py`、`dc6sprite.py`、`tbl2json.py`、`merge_animdata.py`。

**crashlab/**: ミニダンプ読取、実行中プロセスのフルダンプ、`text_poll.py`（暗号化された `.text` のページ回収）、`dumpdis.py`（逆アセンブル）、`sample_threads.py`（フリーズ時のスレッド採取）。D2R.exe の `.text` はディスク上で暗号化され実行時にページ単位で復号される。回収済みの `.text`/`.rdata`/`.data` は `build/d2r-mem/*.bin`（62MB）に残してある。**ベースアドレスは `build/d2r-mem/base.txt`。これが無いとオフセットを解釈できない。**

**使用禁止**: `bindec.py` / `bindec_all.py`（旧統計推定器）、`tcexdec.py` / `monpresetdec.py`（構造誤読）、`build.py`（旧復号物前提）。比較専用。

**注意**: 上記以外の `tools/*.py` は移植中の使い捨て解析スクリプトで、パスが直書きのまま整理していない。

---

## 7. 次にやること

1. **実機報告の回収** — §1 の未判定 3 件。GitHub Issues に来る想定
2. Socket Screwer の 2 穴目（`sock=k` / op 18 の入力条件が作れなかった。要再挑戦）
3. `cro` / `cr2` のアイコン分離
4. `Harem1.ds1` の扱い（同梱するか公式参照のままにするか）
5. `tools/mod-strings.json` の色コード二重エンコード（`tbl2json.py` の cp1252 復号は修正済み。再生成が要るか要確認）

---

## 8. 主要パス

| 用途 | パス |
|---|---|
| 一次データ（正） | `extracted/redecoded/` |
| Nez MPQ 展開 | `extracted/data/`（`data/global/excel` は囮 TXT） |
| 公式 3.3 データ | `vanilla/D2R-3.3.93787/data/data/` |
| 公式 TXT 仕様書 | `vanilla/D2R-3.3.93787/data/data/global/DataGuide/data/files/<Table>.js` ← **列の意味はここで確認** |
| 公式 HD アセット展開 | `d2r_data/data/data/hd/` |
| ビルド出力 | `build/d2r33/nez/nez.mpq/` |
| 配布 zip | `dist/` |
| 自作の上書きデータ | `hd_overrides/` |
| 判断の正本 | `tools/decisions/`（monsters / items / missile_cels / overlays / model_substitutes） |

---

## 9. 引き継ぐ相手への注意

ユーザーとの進め方で、明示的に合意している事項:

- **起動テストは回数を必ず予告する。** 1 件ずつ起動で潰さず、規則を確定して全件静的検証してから起動する
- **根拠のない数値を埋めない・比率を発明しない。** 過去に 2 回、未証明の断定と無許可のバランス変更をして指摘を受けている。複雑なデータ推論は疑わしければ独立監査（サブエージェント）に回す
- **ビルド成果物は既定でローカル配備のみ。** 配布 zip の作成・アップロードは明示指示があったときだけ
- **本家モンスターの上書きはしない。** 移植の優先度はゲーム性 > ビジュアル
- ユーザーはこの PC にリモートで入って実機テストする
- ユーザーは GitHub の操作に不慣れ。手順は画面の文言まで書いて案内する

---

## 10. 参考

- 技術記録: `docs/NEZ_BIN_AUTHORITATIVE_REDECODE.md`、`docs/D2R33_BUILD_IMPLEMENTATION.md`、`docs/D2R33_MOD_STRUCTURE_AUDIT.md`、`docs/NEZ_MONSTER_3D_PIPELINE.md`
- 監査記録: `docs/AUDIT_20260905_migration.md`、`docs/AUDIT_20260906_features_A.md` / `_B.md`
- 利用者向け: `docs/PORTING_NOTES.md`（日）/ `docs/PORTING_NOTES.en.md`（英）
- 再導入計画: `docs/NEZ_REINTRODUCTION_PLAN.md`（A=機械的 / B=個別検討 / C=設計上の制限 / D=魂システム）
