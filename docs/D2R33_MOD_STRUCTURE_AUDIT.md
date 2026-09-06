# Nezeramontias → D2R 3.3 構造再調査

調査日: 2026-08-25  
対象: Steam版 Diablo II: Resurrected 3.3.93787（Infernal Edition）

## 結論

`HANDOVER.md` の「移植データ生成は概ね完成」という評価は採用できない。
現成果物は、D2R 3.3用MODとして必要なゲームモード分割を外し、旧版の文字列・HD対応表で現行ファイルを丸ごと置換し、未解決フィールドを多数残した推定デコンパイル結果を出荷している。

したがって、現状を「クラッシュ箇所が1件だけ残った完成直前の移植」として二分探索するのは不適切である。まずD2R 3.3純正データを土台に、Nezの差分を再構成しなければならない。

> **2026-08-25 追記:** 本書5章が監査した旧統計復号器とは別に、D2 1.10fの固定構造を使う再復号器を実装した。全86固定長Excel表・37,335レコードを再復号し、旧成果物で欠けていた `lvl`、`maxlvl`、`Level`、`Exp`、levelsのmon11～25枠、正しいmonpreset/cubemain構造などを原BINから回収済み。詳細と検証結果は `docs/NEZ_BIN_AUTHORITATIVE_REDECODE.md` を参照。本書5章の欠損記録は「旧成果物の問題」として残す。

## 1. 現行D2RのMOD構造

MOD名を `nez` とした場合の基本構造は次のとおり。

```text
Diablo II Resurrected/
└─ mods/
   └─ nez/
      └─ nez.mpq/                         ← MPQファイルではなくフォルダ
         ├─ modinfo.json
         └─ data/
            ├─ global/
            │  ├─ DataVersionBuild.txt
            │  ├─ excel/
            │  │  ├─ base/*.txt          ← Classic / Expansion
            │  │  └─ *.txt               ← Reign of the Warlock
            │  ├─ animdata.d2
            │  └─ items, monsters, tiles…← 旧グラフィック側資産
            ├─ local/lng/
            │  ├─ strings/*.json
            │  └─ strings-legacy/*.json
            └─ hd/
               ├─ character/monsters.json
               ├─ items/items.json
               └─ models, sprites, textures…
```

起動形式は次のとおり。

```text
D2R.exe -mod nez -txt
```

`-mod nez` は `mods/nez/nez.mpq` をファイル単位の上書き層として読み、`-txt` はMODのExcel TXTを使わせる。変更しないファイルはゲーム本体へフォールバックするので、純正91表を全てMODへ複製する必要はない。一方、MODが同名JSONを置けばそのJSON全体が置換対象になるため、古い完全版JSONを置くと現行キーが消える。

`modinfo.json` の現在の内容は基本形として妥当。

```json
{
  "name": "nez",
  "savepath": "nez/"
}
```

### 3.0以降のゲームモード分割

ゲーム同梱の公式DataGuideは次を明記している。

- Classic / Expansion は `data/global/excel/base/`
- Reign of the Warlock は `data/global/excel/`
- 2モード間に継承はない
- `sounds.txt` と `soundenviron.txt` だけはトップ側を全モードで共有する
- 行インデックスはモード間で一致させる必要がある

Nezeramontiasは旧Lord of Destruction用MODなので、最初に成立させる対象は `excel/base` のExpansionモードである。Warlock対応は別工程として扱うべきである。

### TXTとBIN

純正3.3にはTXTとコンパイル済みBINが併存する。今回のMOD成果物にはBINがないため、Excel変更を読むには `-txt` が必須である。BINがないこと自体は、`-txt` 起動を前提にすれば構造違反ではない。

### DataVersionBuild

3.3.93787の純正値は次の1行。

```text
93787
```

配置先は `data/global/DataVersionBuild.txt`。BlizzardはMOD作者に同梱を推奨しており、ゲーム同梱DataGuideも欠落時に旧データ警告を出すと説明している。

## 2. 今回確保した3.3.93787基準データ

Steam版の実インストールからCascView 2.4.0.321で直接抽出した。

```text
C:\Project2\nez109\vanilla\D2R-3.3.93787\data\data\
```

主な内訳:

| 対象 | 現行純正3.3 |
|---|---:|
| `global/excel/*.txt`（Warlock） | 91 |
| `global/excel/base/*.txt`（Classic/Expansion） | 91 |
| トップBIN | 88 |
| base BIN | 86 |
| `strings/*.json` | 21 |
| `strings-legacy/*.json` | 17 |
| 通常文字列エントリ | 12,245 |
| legacy文字列エントリ | 9,659 |
| `hd/character/monsters.json` | 723対応 |
| `hd/items/items.json` | 692対応 |

同梱DataGuideも抽出済みで、3.0以降のモード分割、3.2系の列変更、DataVersionBuildの要件をこのインストール自身から確認できる。

## 3. ClaudeCode製成果物の構造監査

### 3.1 正しい部分

- `mods/nez/nez.mpq/` というフォルダ構造
- `modinfo.json` の `name` と `savepath`
- `-mod nez -txt` という起動引数
- `data/global`、`data/local/lng`、`data/hd` という大分類
- カスタムセーブを `nez/` に隔離する方針

この部分だけはD2R MODの基本構造に沿っている。

### 3.2 対象ゲームモードが逆

現在の成果物:

| 項目 | 数 |
|---|---:|
| `data/global/excel/*.txt` | 62 |
| `data/global/excel/base/*.txt` | 0 |
| BIN | 0 |

つまりNezデータはExpansionではなくWarlock側だけを置換している。Expansionを起動すればNezのExcelは適用されず、Warlockを起動すればWarlock固有行を旧Nez表で消す構造になっている。

### 3.3 ランチャーが別バージョンを起動

`Launch-D2R-nez.bat` は次を起動する。

```text
D:\Diablo II Resurrected\D2R.exe
```

これはBattle.net版3.0.92198であり、対象のSteam版3.3.93787は次にある。

```text
<Steam>\steamapps\common\Diablo II Resurrected\D2R.exe
```

したがって、このバッチによる試験とSteam 3.3による試験を同じ実績として扱えない。

### 3.4 `DataVersionBuild.txt` は現成果物に存在しない

`HANDOVER.md` は「追加済み」としているが、現在のbuild、D:配備、E:配備のいずれにも存在しない。`build.py` に生成・コピー処理もない。これは引継ぎ記録と成果物の明白な不一致である。

### 3.5 現行3.3表との結合になっていない

Classic/Expansion純正3.3を基準にすると、MODが出荷する62表中43表でヘッダー構造が一致しない。例:

| 表 | MOD列数 | 純正3.3列数 | 主な欠落 |
|---|---:|---:|---|
| `skills.txt` | 256 | 321 | 73列 |
| `levels.txt` | 141 | 187 | 49列 |
| `monstats.txt` | 255 | 273 | 19列 |
| `difficultylevels.txt` | 23 | 34 | 16列 |
| `misc.txt` | 168 | 171 | 15列 |
| `weapons.txt` | 166 | 170 | 14列 |
| `treasureclassex.txt` | 33 | 39 | 10列 |

`*`で始まるコメント列の差は無害だが、上の件数にはゲームが読む実列も多数含まれる。Blizzard自身が、追加列を持たない既存MODには互換性問題が起きると告知している。

なお `vanilla/D2R-Excel-main/base` は、改行差を除けば今回Steam版から抽出した3.3.93787のbase 91表と全て一致した。正しい基準表は手元にあったが、`build.py` はそれを土台に全列をマージせず、一部列の参照にしか使っていない。

### 3.6 行インデックスが現行3.3と衝突

Expansion区切り行を除いて比較しても、現行の固定ID領域へNezのプレースホルダ行を置いている。

| 表 | 最初の衝突ID | 純正3.3 | 現MOD | 純正範囲内の不一致 |
|---|---:|---|---|---:|
| `ItemStatCost.txt` | 183 | `lasthitreactframe` | `unused183` | 31 |
| `states.txt` | 74 | `blademastery` | `swordmastery` | 45 |
| `skills.txt` | 127 | `blade mastery` | `sword mastery` | 71 |
| `missiles.txt` | 606 | `nihlathakcontrol` | `nehlithakcontrol` | 63 |
| `monstats.txt` | 704 | `ubermephisto` | `nez_mon704` | 47 |
| `monstats2.txt` | 604 | `ubermephisto` | `nez_mex604` | 19 |
| `overlay.txt` | 293 | Warlock用overlay | `nez_ovl293` | 32 |

単なる末尾不足ではなく、同じ数値IDに別物が入っている。固定ID参照を持つ表では、この状態でESRの末尾を追加しても直らない。

`ItemStatCost` は特に制約が厳しい。アイテム保存形式では9bit値 `511` が終端なので、有効stat IDは0～510、表は最大511行となる。純正3.3は368行、Nezは511行で、Nezの独自statはID 359～510の152件。純正3.3を残すと追加可能なのは143枠しかない。独自statのうち外部TXT参照が見つからないものは5件だけなので、完全併存には最低でもさらに4件の統合・削除、またはExpansionで不要な3.3 statの慎重な再利用が必要になる。現在の「純正追加statを捨てる」実装は解決になっていない。

### 3.7 ESR末尾補完は基準データ補完ではない

`TAIL_BACKFILL` はD2R純正ではなく、別MODであるEastern Sun Resurrectedの行数を上限として末尾を追加する。

代表例:

- 現行3.3 base `levels.txt`: テキスト上138行（実レコード137件＋`Expansion`区切り）
- Nez元デコンパイル: 133行
- 現成果物: 208行

純正との差はテキスト上5行（実レコード4件＋区切り）なのに、ESR独自行を含む75件を追加している。別MODのカスタム行数を「3.xの必要ID範囲」とみなした点が誤りである。

また参照先のESRはBattle.net版3.0用で、`excel/base`も`DataVersionBuild.txt`も持たない。3.3の基準にはできない。

## 4. 文字列とHD資産の監査

### 4.1 文字列基準が2021年版

`build.py` が通常・legacy文字列の土台にするディレクトリは、更新停止済みの2021年10月版である。

現MODが丸ごと置換する通常7ファイルでは、純正3.3キーが合計816件欠落する。

| ファイル | 純正3.3から消えるキー |
|---|---:|
| `ui.json` | 393 |
| `skills.json` | 250 |
| `item-names.json` | 128 |
| `item-nameaffixes.json` | 26 |
| `levels.json` | 14 |
| `monsters.json` | 5 |
| `item-runes.json` | 0 |

通常7ファイルには同一キーでIDが純正と変わるものも15件ある。legacy側は8キー欠落する。

新規4,149件をID 300000～304148へ置く方式は既存最大ID 251780とは衝突しないが、純正 `NEXT_STRING_ID.txt` が指定する次IDは28106である。300000採番が直接クラッシュ原因だとは未証明だが、少なくとも現行公式の採番手順には沿っていない。

### 4.2 HD対応表も旧版丸ごと置換

現MODの対応表は共有キーの値を変えてはいないが、純正3.3の追加分を欠く。

| 対応表 | 純正3.3 | 現MOD | 純正から欠落 |
|---|---:|---:|---:|
| `hd/character/monsters.json` | 723 | 1,408 | 12 |
| `hd/items/items.json` | 692 | 2,788 | 33 |

MOD独自エイリアスを増やすこと自体は正しい。しかし開始点を現行3.3完全版にしなかったため、Warlock/Colossal系などの純正対応を削除している。

## 5. Nez BINデコンパイルの再監査

### 5.1 「全復元済み」ではない

汎用デコンパイラは、囮TXTの既知行とBINレコードを統計的に照合して列オフセットを推定し、解けない列は既知行だけ囮値へ戻し、Nez追加行では空欄を出す方式である。

現MODへ出荷されるレイアウト推定由来56表を監査すると:

| 状態 | 表数 |
|---|---:|
| 未解決フィールドあり | 36 |
| 低信頼フィールドあり | 41 |
| 複数列が全く同じ格納位置を読む | 38 |

コメント列や常時空欄列も含むため全件がバグとは限らないが、実データ列の明白な欠損が多数ある。

### 5.2 成果物で確認できる具体的欠損

| 表 | Nez追加行 | 現成果物の状態 |
|---|---:|---|
| `uniqueitems.txt` | 3,058 | 全件 `lvl` / `lvl req` 空欄。うち2,015件をspawnable化 |
| `skills.txt` | 540 | 全件 `anim` / `maxlvl` 空欄 |
| `monstats.txt` | 699 | 全件enabledだが `Level` / `Exp` 空欄 |
| `runes.txt` | 19 | 全件completeだがRune1～6が全て空欄 |
| `monequip.txt` | 270 | 全件 `monster` / `item1` 空欄 |

`lvlprest` の導出レイアウトでは `File1`～`File6` が全て同じ `u8 @ offset 2` に割り当てられ、出力も全て `0` になっている。DS1ファイル名を復元できていない。

汎用レイアウトで未解決の重要列には、ほかにも次がある。

- `ItemStatCost`: `Add`, `Multiply`, `op base`, `descstr2`
- `skills`: `anim`, `maxlvl`, `reqskill1`, `EType` など
- `monstats`: `Level`, `Exp`, `TreasureClass`系、Skill系など
- `properties`: `stat5`～`stat7`
- `states`: `stat`, `removerlay`, `offsound`
- `missiles`: `EType`, `SubMissile2`

`treasureclassex` と `cubemain` は後段の専用デコーダで上書きされるため、汎用layoutの評価対象からは除外した。それでも上記欠損は残る。

よって `extracted/decompiled/*.txt` を「本物のMODデータを全復元した一次入力」として扱えない。テーブルごとにBIN形式を確定し、追加行の重要列が実際に復元できたことを検証する必要がある。

## 6. `HANDOVER.md` の判定

| 主張 | 再調査結果 |
|---|---|
| MODフォルダと`modinfo.json` | 妥当 |
| `-mod nez -txt` | 妥当 |
| 移植データ生成は概ね完成 | 否定 |
| BINを全復元済み | 否定 |
| DataVersionBuild追加済み | 成果物と矛盾。現在は欠落 |
| ESRは3.x実働MODなので最重要基準 | 3.0用。他MODのため3.3基準として不適切 |
| 3.xのlevels必要範囲は208 | 誤り。純正3.3 baseは138 |
| 残件は単一AVの特定だけ | 否定。起動以前の構造・データ欠損が多数 |

過去のALIVE試験は参考ログとして保存するが、現行ファイルでの再現確認がなく、対象バージョン・構成も混在するため、移植成立の証拠には数えない。

## 7. 正しい作り直し順序

1. **対象をExpansionに固定する**  
   まず `excel/base` だけを対象にし、Warlock側トップ表は純正へフォールバックさせる。

2. **3.3.93787純正baseを不変の土台にする**  
   各表を純正ヘッダー・純正固定IDから始め、Nez差分だけを追加・変更する。

3. **Nez BIN復元を表単位で再検証する**  
   自動推定を完成扱いせず、重要表から固定構造を確定する。最低でも追加行の識別子、数値、参照、calc、ファイルパスが空欄化していないことを検査する。

4. **固定ID衝突を設計してから行を移す**  
   `ItemStatCost`、states、skills、missiles、monstats、overlayなどの純正IDを保持し、Nez行を空きIDへ再配置して全参照を書き換える。`ItemStatCost`は512枠問題を先に解決する。

5. **文字列を純正3.3から生成する**  
   現行21/17ファイルを基準にし、必要な7ファイルだけへNezキーを追加する。純正キーとIDを保持し、新規IDは `NEXT_STRING_ID.txt` に沿って管理する。

6. **HD対応表を純正3.3から拡張する**  
   723/692件を保持した上でNezエイリアスと新規spriteを追加する。

7. **静的検査を通してから段階起動する**  
   ヘッダー、行幅、固定ID、参照、文字列キー、HDキーを機械検査し、空MOD → DataVersionのみ → 1表 → 依存グループの順でSteam 3.3だけを試す。

## 8. 再現用監査ツール

今回追加した読み取り専用監査:

```text
tools/audit_d2r33_structure.py
tools/audit_decompiler_layouts.py
```

実行例:

```text
python tools/audit_d2r33_structure.py --reference base
python tools/audit_decompiler_layouts.py
```

## 9. 参照

- ゲーム同梱DataGuide: `vanilla/D2R-3.3.93787/data/data/global/DataGuide/`
- Game Mode Split: `DataGuide/docs/game-mode-split.html`
- DataGuide changelog: `DataGuide/changelog.html`
- Blizzard Patch 2.4 Modding Update: https://news.blizzard.com/en-us/article/23788293/diablo-ii-resurrected-patch-2-4-ladder-now-live
- Blizzard Patch 2.7 Modding: https://news.blizzard.com/en-gb/article/23938388/diablo-ii-resurrected-ladder-season-4-has-concluded
- MODフォルダ起動例: https://github.com/kimsama/moddingdiablo2resurrected
- Steam静的CASC対応: https://github.com/ladislav-zezula/CascLib/pull/290
- Diablo IIアイテム保存形式の9bit stat ID: https://github.com/krisives/d2s-format
