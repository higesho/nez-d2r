# Nezeramontias BIN 固定構造による再復号

調査日: 2026-08-25  
入力: `extracted/data/global/excel/*.bin`（Nezeramontias 1.10 MPQ由来）  
出力: `extracted/redecoded/`

## 結論

ClaudeCodeの説明のうち「配布TXTにない大量のMODデータがコンパイル済みBINに存在する」は正しかった。しかし「BINから復元できないので、ゲームデータをMPQ外から補完しなければならない」という理解は誤りだった。

Diablo II 1.10fの固定構造とTXTコンパイラ定義を使って復号し直した結果、MPQ内にある**全86固定長Excel表、37,335レコード**を読み出せた。囮・旧式・欠落TXTとの比較では、76,995セルがBIN値と異なり、うち27,199セルはTXTが空欄なのにBINには非空値が存在した。

したがって、移植に必要なゲームデータの大部分はMPQ内に残っている。MPQ外で補う必要があるのは、コンパイル時に捨てられたコメントや一部の人間向け識別名、D2Rで新設された行・列・文字列・HD資産であり、Nezの数値バランスや参照値そのものではない。

今回の出力はNez 1.10の原値を保管する一次復元物である。D2R 3.3の表へはまだ投入していない。

## 復号根拠

D2MOOが再構築しているDiablo II 1.10fの次の定義を使用した。

1. `D2UniqueItemsTxt`、`D2SkillsTxt`、`D2MonStatsTxt`、`D2CubeMainTxt`などの固定レコード構造
2. TXTコンパイラへ渡される `D2BinFieldStrc` の列名、型、バイトオフセット、参照先
3. `CUSTOMLINK` 列の実際のコンパイラ処理（monpreset、monstats2、cubemain）

各BINは先頭の件数とファイル長から1レコードのサイズを算出し、構造体サイズと照合した。既知TXT行からの統計的なオフセット推定は使用していない。

数式は `skillscode.bin`、`misscode.bin`、`skilldesccode.bin` の後置式を復号した。括弧境界、符号付き定数、比較・三項演算、`skill`、`miss`、`stat`、`sklvl` を処理し、未解決の `__calc_*` は残っていない。

## 復号範囲

固定構造復号器85表と、ソース定義どおりの専用パーサーを使う `cubemain` 1表を出力した。主な表は次のとおり。

| 分類 | 表 |
|---|---|
| アイテム | weapons、armor、misc、uniqueitems、sets、setitems、runes、gems、itemtypes、itemstatcost、properties、qualityitems、lowqualityitems |
| 接辞 | magicprefix、magicsuffix、automagic、rareprefix、raresuffix |
| モンスター | monstats、monstats2、monprop、monlvl、monumod、monequip、monsounds、montype、monai、monseq、monpreset、superuniques |
| スキル・飛翔物 | skills、skilldesc、missiles、states、skillcalc、misscalc、events |
| レベル・配置 | levels、leveldefs、lvltypes、lvlprest、lvlwarp、lvlmaze、lvlsub、automap、objects、objgroup、objtype、objmode、shrines、overlay |
| ドロップ・レシピ | treasureclassex、cubemain、gamble、itemratio、monitempercent |
| プレイヤー・NPC | charstats、chartemplate、hireling、hiredesc、npc、experience、difficultylevels、inventory、belts |
| 補助リンク表 | sounds、compcode、composit、plrtype、plrmode、monmode、playerclass、bodylocs、colors、elemtypes、hitclass、storepageほか |

代表的な件数と復号列数は次のとおり。

| 表 | レコード | 1件のサイズ | 配布TXTとの差分行数 | 復号列 |
|---|---:|---:|---:|---:|
| treasureclassex | 2,801 | 736 | 1,955 | 29 |
| cubemain | 1,836 | 328 | 1,688 | 103 |
| uniqueitems | 3,459 | 332 | 3,059 | 67 |
| skills | 897 | 572 | 540 | 239 |
| monstats | 1,404 | 424 | 700 | 254 |
| weapons / armor / misc | 356 / 268 / 2,152 | 424 | 50 / 66 / 2,013 | 158 / 156 / 160 |
| magicprefix / magicsuffix / automagic | 954 / 1,368 / 681 | 144 | 285 / 621 / 637 | 40 / 38 / 39 |
| sets / setitems | 77 / 299 | 296 / 440 | 45 / 172 | 67 / 92 |
| levels / leveldefs | 133 / 133 | 544 / 156 | 0 / 0 | 141 / 42 |
| automap | 3,309 | 44 | 23 | 9 |
| monlvl | 451 | 120 | 340 | 30 |
| experience | 752 | 32 | 651 | 8 |
| monpreset | 305 | 4 | 76 | 2 |
| monseq | 1,216 | 6 | 206 | 5 |

「配布TXTとの差分行数」はBIN件数から比較用TXT件数を引いた値であり、必ずしも末尾追加だけを意味しない。`monpreset` のようにAct区間の途中へNez行が挿入され、以後の行位置がずれる表もある。

## 重要な訂正

### levels.bin と leveldefs.bin

`levels.txt` は `levels.bin` と `leveldefs.bin` に分割されるため、両方を復号して `levels_merged.txt` に再統合した。

旧Nez TXTの列は `mon10` / `nmon10` / `umon10` で終わるが、`levels.bin` には25枠の配列が存在した。実データがあった範囲は次のとおり。

- `mon11`～`mon21`（例: mon11は45行）
- `nmon11`～`nmon21`（例: nmon11は45行）
- `umon11`～`umon14`（umon11は8行）

これらは補完値ではなく、BINのオフセット0x4A以降から解決したmonstats参照である。

### monpreset.bin

旧 `monpresetdec.py` は4バイトを `[種類, Act, ID]` と解釈し、種類4も想定していたが誤りだった。`DATATBLS_MonPresetPlaceLinker` が書く実形式は次である。

```text
[Act:u8, 種類:u8, ID:u16]
種類 0 = monplace、1 = monstats、2 = superuniques
```

新出力では305行すべてのPlace参照を解決した。旧デコーダの出力は使用しない。

### cubemain.bin

旧 `cubedec.py` には次の構造誤読があったため修正した。

- unique/set参照は1始まりなのに、そのまま0始まりの行番号としていた
- 出力のflagsをquantityとして扱っていた
- prefix/suffix各3個を32bit値として混在させていた
- modを `(property, param|min, max:u32)` と読み、符号付きmin/maxとchanceを失っていた

正しい出力mod構造は `property:i32, param:u16, min:i16, max:i16, chance:u16` である。入力7個、出力3個、各出力の5 modを全1,836レシピについて再生成した。

### 空欄アンカー

旧方式では、TXTの空欄と同じBIN数値を「空欄の対応値」と記録してしまい、BINだけに存在する参照まで空欄化する場合があった。空欄は参照アンカーに採用しないよう修正した。levelsの11～25枠を回収できたのはこの訂正による。

## 旧成果物から増えた代表値

以下は表全体の非空欄数である。新値はBINの固定オフセットから読んだ原値である。

| 表.列 | 旧 `decompiled` | 新 `redecoded` |
|---|---:|---:|
| uniqueitems.lvl | 376 | 2,443 |
| uniqueitems.lvl req | 376 | 2,410 |
| skills.anim | 334 | 838 |
| skills.maxlvl | 210 | 739 |
| monstats.Level | 554 | 1,095 |
| monstats.Exp | 507 | 1,003 |
| runes.Rune1 / Rune2 | 46 / 46 | 90 / 90 |
| monequip.monster | 45 | 314 |
| monequip.item1 | 36 | 300 |
| skilldesc.str name / str long | 221 / 221 | 661 / 661 |
| itemstatcost.Add / Multiply | 185 / 227 | 319 / 321 |
| properties.stat5 / stat6 / stat7 | 1 / 1 / 1 | 8 / 2 / 2 |
| states.stat / offsound | 55 / 2 | 66 / 13 |

空欄が残るセルには、BIN上の0、`-1`、最大値センチネルをTXTの空欄へ戻したものを含む。空欄があるだけでは未復号と判定していない。

## 復元できないもの

BINへコンパイルされない次の情報は、原理的にBIN単体から元の文字列へ戻せない。

- コメント、説明、計算補助などの非コンパイル列
- 名前を数値インデックスへ変換した後、元TXTもTBL文字列も残っていない識別名
- D2Rで後から追加された行、列、ローカライズ文字列、HD定義

`monseq` のNez追加sequence ID 60～73は元名が残っていないため、`nez_sequence_60`～`nez_sequence_73` という安定名を付けた。これはゲーム上の数値参照を失ったという意味ではなく、人間向けの元ラベルだけが失われた状態である。同様の合成IDは、参照元と参照先で一貫して使う。

## 検証

`tools/verify_authoritative_redecode.py` は次を検査する。

- 全86表の原BIN件数と固定レコードサイズ
- BIN件数と出力TXT行数の一致
- 復号器エラーが0件であること
- `__calc_*`、未解決参照、未解決TBL IDが0件であること
- 主要10表の非空欄数
- `levels_merged` の隠れモンスター枠
- `monpreset` の種類・ID参照が全件解決済みであること

2026-08-25時点の結果:

```text
PASS: 86 tables, all BIN row counts/sizes match; no unresolved fields or calc expressions
```

再実行:

```powershell
python tools/authoritative_bindec.py
python tools/verify_authoritative_redecode.py
```

## 生成物

- `tools/authoritative_bindec.py`: 固定構造復号器
- `tools/calcdec.py`: Fog数式blob復号器
- `tools/cubedec.py`: cubemainのソース定義準拠パーサー
- `tools/verify_authoritative_redecode.py`: 全表完全性検査
- `extracted/redecoded/*.txt`: 復号した原値
- `extracted/redecoded/*.layout.json`: 列ごとの型、オフセット、参照先
- `extracted/redecoded/report.json`: 件数と比較結果

旧 `extracted/decompiled/` は比較用に残し、上書きしていない。現行 `build/` にもまだ投入していない。

## 次工程

1. D2R 3.3純正 `excel/base` を土台に、Nez差分を表ごとに移植する
2. D2R追加行とNez固定IDの衝突方針を決め、全参照を同時に書き換える
3. `ItemStatCost` 511件制約、現行文字列JSON、HD資産を統合する
4. 生成物の静的検査後、空MODから依存グループ単位で起動試験する

クラッシュ原因の二分探索は、旧 `decompiled` を前提に再開してはいけない。まず新しい `redecoded` からD2R用データを再構築する。

## 参照実装

- D2MOO Items structures / compiler fields: https://github.com/ThePhrozenKeep/D2MOO/blob/master/source/D2Common/include/DataTbls/ItemsTbls.h
- D2MOO Skills structures / compiler fields: https://github.com/ThePhrozenKeep/D2MOO/blob/master/source/D2Common/include/DataTbls/SkillsTbls.h
- D2MOO Monster structures / compiler fields: https://github.com/ThePhrozenKeep/D2MOO/blob/master/source/D2Common/include/DataTbls/MonsterTbls.h
- D2MOO Horadric Cube structures: https://github.com/ThePhrozenKeep/D2MOO/blob/master/source/D2Common/include/DataTbls/HoradricCube.h
- D2MOO Fog calculation AST: https://github.com/ThePhrozenKeep/D2MOO/blob/master/source/Fog/include/Calc.h

## 追記 2026-09-05: treasureclassex 参照の索引空間（161行のズレを修正）

monstats（TreasureClass1〜4 × 3難易度）と superuniques（TC/TC(N)/TC(H)）が BIN に持つ u16 は、treasureclassex.bin の行番号ではなく **1.10 ランタイムの宝箱クラス表の索引**である。その表は次の順に並ぶ。

1. 空エントリ 1 行（値 0 = 参照なし。全モンスターで 0 以外の 161 未満の値は出現しない）
2. 自動生成クラス: ItemTypes で TreasureClass フラグ（レコード +0x1D）が立つ型（Nez では bow/weap/mele/armo/abow の 5 種）× Lv3〜96 の 3 刻み 32 段 = 160 行
3. treasureclassex.bin の全行（Nez 2,801 行）

よって **参照値 = bin 行番号 + 161**。旧デコーダは 2. を末尾に付けていたため Nez 行の参照が 161 行ズレた別名に復号されていた（fallen1 の 1436 → 正しくは 1275「Fallen Soul (Normal)」、nez_mon735 Rogue の 1243 → 1082「Rogue 1」）。公式行が正しく見えていたのは配布 TXT から学習した値→名前アンカーが BIN カタログより優先されていたためで、Nez は全モンスターの TC1 を「<名前> Soul (難易度)」に差し替えているのでアンカーの前提（公式行は不変）が成り立たなかった。修正後は treasureclassex 参照だけアンカーより BIN カタログを優先する。再復号で monstats 805 行・superuniques 20 行が変化。CURRENT_STATUS §11.33 参照。
