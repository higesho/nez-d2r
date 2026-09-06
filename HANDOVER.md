# Nezeramontias → Diablo II: Resurrected 移植プロジェクト 引継ぎ書

> **最新状況は `CURRENT_STATUS.md` を正とする（2026-09-03、§11が最新）。** 本書は技術知見（§3）・ツール一覧（§4）の参照用。下記「起動時クラッシュ解消 8/26」の追記はプロセス生存のみの判定で、CURRENT_STATUS §10で撤回済み。

作成: 2026-08-24 / 前任: Claude (Fable 5)
状態（前任記録）: ~~移植データ生成は概ね完成。フル構成での起動時クラッシュ(ACCESS_VIOLATION)が1件未解決。~~

> **起動時クラッシュ解消 2026-08-26:** D2R 3.xのローカライズ処理にはキー約460 KiB・本文約1.3 MiBの固定メモリ枠がある。Nezの長い文字列キーを数千件追加するとキー枠を越え、後続の汎用 `memcmp` でメモリ破損が顕在化していた。参照中のNez独自文字列を、大文字小文字を統合した衝突なし4文字キー `z000` 形式へ再割当し、逆引きを `build-report.json` に保持した。新規は4,285件、IDは30,000～34,284、純正上書き0件。通常文字列、通常＋legacy、smoke、G1、G1+G2、最終79表フル版をBATで順次自動試験し、フル版は**25.0秒ALIVE、BlizzardErrorなし**。Steam側にはフル版を配備済みで、試験終了時にD2Rプロセスのみ停止した。静的検査もPASS。クラッシュ原因切り分けは完了し、次はタイトル画面以降の新規キャラクター作成・各モード・実プレイ検証へ進む。

> **Codex再調査 2026-08-25:** 上記完成判定を否定。現成果物はD2R 3.3のゲームモード配置、純正列・固定ID、文字列・HD基準に未解決事項がある。クラッシュ切り分け前に再構築が必要。構造監査は `docs/D2R33_MOD_STRUCTURE_AUDIT.md`、固定構造でやり直したBIN復号と検証結果は `docs/NEZ_BIN_AUTHORITATIVE_REDECODE.md` を正とする。旧 `extracted/decompiled` の「全復元済み」判定と旧専用デコーダの構造説明は撤回し、**全86表・37,335レコードを再復号した `extracted/redecoded`** を使用すること。

> **Codex再構築 2026-08-25:** D2R 3.3純正のExpansion/Warlock各表を土台にする `tools/build_d2r33.py` を実装し、`build/d2r33/nez/nez.mpq` を生成した。Warlock公式装備、ItemStatCost 511行、全アイテムHD割当、純正文字列・HD対応の保持、レベル750曲線を `tools/verify_d2r33_build.py` で静的検証済み。Steam版へ配備済みで、旧配備は `nez.mpq.pre-d2r33-20260825` に退避。主要ファイルのハッシュ一致も確認した。自動起動3方式はいずれもD2Rプロセスが現れない `NOSTART` で、**MOD読込後の実ゲーム試験はまだ行えていない。** 詳細は `docs/D2R33_BUILD_IMPLEMENTATION.md`。

> **実起動結果 2026-08-25 20:10:** ユーザーが `Launch-D2R-nez.bat` から起動し、約4秒でBlizzardErrorのACCESS_VIOLATIONを再現。命令位置は旧版と同じ `D2R.exe+0x1561D12`。Minidumpの実行時コードを調べると、ここは10バイトの `memcmp` で、有効側は `LevelUpNotification`、比較相手の文字列ポインタが破損していた。UI名そのものではなく、前段のデータ読込によるメモリ破損が後で顕在化した可能性が高い。現行復号物で切り分けを再開し、現在のゲーム側配備は `tools/prepare_d2r33_profile.py --profile core` で作ったG1+G2+Setsの35表診断版。フル版配備は `nez.mpq.full-d2r33-20260825-2010` に回収可能な形で退避した。

> **切り分け更新 2026-08-25 20:39:** 現行復号物の35表coreでも4秒後に同じ `D2R.exe+0x1561D12` で再現。原因は残り表ではなくG1/G2側にある。coreは `nez.mpq.core-crash-20260825-2039` へ退避し、現在はG1の14表だけを含む診断版を配備済み。次の実起動で、G1基礎アイテム表側かG2スキル・状態・モンスター表側かを判定する。

> **切り分け更新 2026-08-25 20:44:** G1の14表だけでも4秒後・同じ `D2R.exe+0x1561D12` で再現。G1は `nez.mpq.g1-crash-20260825-2044` へ退避し、現在はExcel上書き0表の `smoke` を配備済み。smokeでも再現する場合、原因範囲は再復号Excelではなく、全構成に共通する文字列・HD・旧グラフィック資産へ移る。smokeが起動する場合だけG1の14表を分割する。

> **切り分け更新 2026-08-25 20:46:** Excel上書き0表のsmokeでも4秒後、同じ汎用 `memcmp` 内（今回は `D2R.exe+0x1561D93`）で再現。よって再復号Excelは今回の直接原因ではない。smokeは `nez.mpq.smoke-crash-20260825-2046` へ退避し、現在は `modinfo.json`、`DataVersionBuild.txt`、診断manifestだけの3ファイル `bare` を配備済み。bareにはNez文字列・HD・旧グラフィック資産・Excel上書きが一切ない。

> **切り分け更新 2026-08-25 bare ALIVE:** bareはクラッシュせず、そのままゲーム開始まで到達した。表示されたバージョン不整合は別件で、生成物の `DataVersionBuild.txt` が公式5バイト `93787` ではなく `93787 CR CR LF` の8バイトだったことが原因。`tools/build_d2r33.py` をバイナリ5バイト出力へ、検証器を完全一致検査へ修正し、完全版を再生成・再検証済み。現在は公式ゲーム表＋Nez文字列だけの `strings-only`（41ファイル、HD・旧グラフィックなし）を配備済み。

> **切り分け更新 2026-08-25 strings CRASH:** 通常21＋legacy17のNez文字列だけで4秒後・同じ汎用 `memcmp` 内にクラッシュし、文字列系が原因と確定。新規ID重複は0件。新規キーの大文字小文字重複 `nez_Holy` / `nez_holy` を1組確認したが、公式にも同種重複があるため単独原因とは未確定。両方版は `nez.mpq.strings-both-crash-20260825-2057` へ退避し、現在は通常表示用21ファイルだけの `strings-modern` を配備済み。

> **文字列生成修正 2026-08-25 21:00:** strings-modernも3秒後・同じ汎用 `memcmp` でクラッシュ。意味差分を調べると、旧生成器はNez追加だけでなく、3.3公式文字列を8,053件（ui/vo/bnet等を含む）旧Nez文面で上書きしていた。これは公式3.3保持方針に反する構造バグ。生成器を「公式キー・ID・全locale本文は完全不変、Nez名前空間キーだけ追加」へ修正し、検証器も全公式本文の不変を検査するよう強化。修正版は公式上書き0件、公式衝突8,053件を保持、追加4,752件（意味差分はitem-names/skills/monsters/item-nameaffixes/item-runes/levelsの6ファイルのみ）。現在、この修正版strings-modernを配備済み。

> **文字列ID修正 2026-08-25 21:16:** 公式本文保持版も3秒後・同じ `memcmp` 内でクラッシュ。実働ESRと比較すると、ESRは公式最大ID 251,780を超える追加が0件なのに対し、旧生成器は特殊な公式最大IDの直後へ採番し、30,000～99,999が完全未使用にもかかわらず新規IDを251,781～256,533へ置いていた（255,999超が534件）。通常＋legacy公式IDの和集合で空いている30,000～34,752へ4,753キーを共通再採番。検証器にカスタムID範囲検査を追加し、現在この低ID版strings-modernを配備済み。

> **文字列選別・分割 2026-08-25 21:21:** 低ID版strings-modernも4秒後・同じ `memcmp` 内でクラッシュ。追加集合にExcelから参照されない旧システムキー（例: `X`/`x` のBattle.net文面）が混入していたため、最終Excelのローカライズ列から参照されるキー＋名前空間aliasだけへ制限。ItemStatCost説明、CharStats、SkillDesc等の列も明示。全13,291候補中5,324件を未参照として除外し、選択7,967件（公式衝突保持3,592、新規4,288）へ縮小。現在はさらに `item-names.json` 単独（公式1,660＋新規2,817）の4ファイル診断版を配備済み。直前版は `nez.mpq.strings-modern-lowids-crash-20260825-2121` へ退避。

> **文字列分割更新:** `item-names.json` 単独（新規2,817件）と `skills.json` 単独（新規755件）はともに正常起動したため、両群は起動時クラッシュ原因ではない。成功版はそれぞれ `nez.mpq.item-names-alive-20260825`、`nez.mpq.skills-alive-20260825` へ退避。現在は残り4ファイル中最大の `monsters.json` 単独（公式534＋新規450）の4ファイル診断版を配備済み。起動すれば残り3ファイル、クラッシュならmonsters内を分割する。

> **文字列分割更新:** `monsters.json` 単独（新規450件）も正常起動した。成功版は `nez.mpq.monsters-alive-20260825` へ退避。現在は残り3ファイル中最大の `item-nameaffixes.json` 単独（新規223件）を配備済み。起動すれば `item-runes.json`、クラッシュなら接辞名223件を分割する。

> **文字列分割更新:** `item-nameaffixes.json` 単独（新規223件）も正常起動した。成功版は `nez.mpq.item-nameaffixes-alive-20260825` へ退避。現在は `item-runes.json` 単独（新規27件）を配備済み。起動すれば最後の `levels.json`、クラッシュならルーン文字列27件を分割する。

> **文字列分割更新:** `item-runes.json` 単独（新規27件）も正常起動した。成功版は `nez.mpq.item-runes-alive-20260825` へ退避。現在は最後の `levels.json` 単独（新規16件）を配備済み。これも起動する場合、意味差分を持つ通常文字列6ファイルはすべて単独正常であり、複数ファイルの組み合わせ条件を調べる。

> **文字列分割・3.x資料反映:** `levels.json` 単独（新規16件）も正常起動し、通常文字列6ファイルはすべて単独正常と確定。成功版は `nez.mpq.levels-alive-20260825` へ退避し、現在は小さい3ファイル `item-nameaffixes.json` + `item-runes.json` + `levels.json` の組み合わせ版を配備済み。ユーザー提供の `D2R_3x_TXT_ID_Mod_Guide_with_Sources.md` を運用方針へ反映し、実測ID台帳を `docs/D2R33_ID_REGISTRY.md` に追加した。文字列JSON IDとTXT行番号IDは別問題として扱う。

> **文字列組み合わせ更新:** 小さい3ファイル `item-nameaffixes.json` + `item-runes.json` + `levels.json` の組み合わせも正常起動した。成功版は `nez.mpq.modern-small3-alive-20260825` へ退避。現在は大きい3ファイル `item-names.json` + `skills.json` + `monsters.json` の組み合わせ版を配備済み。これも起動すれば、6ファイル全同時でのみ発生する組み合わせ条件を調べる。

> **文字列組み合わせ更新:** 大きい3ファイル `item-names.json` + `skills.json` + `monsters.json` の組み合わせはクラッシュした。各ファイル単独は正常なので相互作用が原因。クラッシュ版は `nez.mpq.modern-large3-crash-20260825` へ退避し、現在は `item-names.json` + `skills.json` の2ファイル版を配備済み。起動結果から3組のどの組み合わせが問題かを確定する。

> **文字列組み合わせ更新:** `item-names.json` + `skills.json` の2ファイルでもクラッシュし、問題の組を確定した。2ファイル間の大文字小文字を無視したキー重複、数値ID重複、NUL入りキーはいずれも0件。完全ペアは `nez.mpq.item-names-skills-crash-20260825` へ退避し、現在はitem-names新規2,817件を全て保持しつつ、skills新規755件の前半378件だけを含む二分診断版を配備済み。前半版が起動すれば後半377件を試し、両半分が起動するなら総数条件を二分する。

> **文字列件数境界更新:** item-names新規2,817件＋skills前半378件（合計3,195件）もクラッシュした。成功しているitem-names単独2,817件との間を絞るため、現在はskills前半189件を加えた合計3,006件版を配備済み。前半378件版は `nez.mpq.item-names-skills-half1-crash-20260825` へ退避。3,006件版がクラッシュし、次の2,911件版が起動する場合は約3,000件の件数境界が強く疑われる。

> **Known File Limits反映:** 原文ではTXT上限とは別に、文字列ID 65,536以降が低位IDへ回り込む既知制約も記載されている。現行Nez新規IDは30,000～34,287で範囲内。3.3純正21,904エントリを含めてIDの65,536剰余衝突を監査し0件だった。`tools/build_d2r33.py` と検証器を新規ID上限65,535＋純正剰余スロット回避へ強化し、静的検査PASS。詳細は `docs/D2R33_ID_REGISTRY.md`。現在配備中の3,006件境界版は変更していない。

> **文字列件数境界更新:** 新規合計3,006件版もクラッシュした。item-names単独2,817件との間に境界がある。丸い上限を直接検証するため、現在はitem-names新規2,817件＋skills新規183件＝**3,000件ちょうど**の診断版を配備済み。3,006件版は `nez.mpq.custom-3006-crash-20260825` へ退避。3,000件が起動すれば直ちに3,001件版を試す。

> **文字列二分更新:** 新規合計3,000件版もクラッシュし、3,000件固定上限説は否定。成功しているskills追加0件と、クラッシュするskills前半183件の間を二分し、現在はitem-names新規2,817件＋skills前半92件＝合計2,909件版を配備済み。3,000件版は `nez.mpq.custom-3000-crash-20260825` へ退避。prefix件数を二分して、初めてクラッシュするskills追加エントリを1件単位で特定する。

---

## 1. プロジェクトの目的

D2 1.10用の大型MOD「Nezeramontias 1.09 (nez109.mpq)」を D2R (Steam版) に移植する。
原本: `C:\Project2\nez109\Nez mod 1.10\nez109.mpq`(104MB, MPQ v1)

## 2. 環境(重要)

| 項目 | 値 |
|---|---|
| **対象ゲーム** | Steam版 D2R **3.3.93787**「Infernal Edition」 `<Steam>\steamapps\common\Diablo II Resurrected\` (AppID **2536520**) |
| mod配置先 | `E:\...\Diablo II Resurrected\mods\nez\nez.mpq\`（フォルダ。現在は**79表・両renderer文字列・HDフォールバックを含むフル版**。2026-08-26 BAT自動試験で25.0秒ALIVE） |
| 起動 | `steam://run/2536520//-mod nez -txt -w/` または D2R.exe直接(Steam経由で再起動される)。`tools\launchtest.ps1` が自動起動+クラッシュ判定 |
| D:\のD2R | Battle.net版3.0。**Eastern Sun Resurrected (ESR)** が入っており、**3.x対応の実働modとして最重要の参照資料**。`D:\Diablo II Resurrected\mods\Eastern_Sun_Resurrected\Eastern_Sun_Resurrected.mpq\` |
| セーブ | modinfo.json `savepath: "nez/"` → `保存したゲーム\Diablo II Resurrected\mods\nez\` に隔離 |
| ユーザー環境 | Windows 11 / 日本語ロケール(jaJP)。D2R 3.3には**Warlockクラスが存在**(新クラス) |

## 3. 最重要の技術的事実(これを知らないと二度手間になる)

### 3.1 MPQ内のtxtは古い・欠落・不一致
nez109.mpq内のTXTは、バニラ相当、旧版、列不足、またはBINと行順が一致しないものを含む。移植の一次資料として単独では信用できない。

**本物のMOD値は主にBINに残る**: uniqueitems 3,459 / cubemain 1,836 / monstats 1,404 / skills 897 / misc 2,152行。

2026-08-25に1.10fの固定構造から全86表を再復号した。正しい一次出力は `extracted\redecoded\`。旧統計推定出力 `extracted\decompiled\` は比較専用であり、ビルド入力にしない。

### 3.2 1.10 bin形式(逆コンパイラが実装済みの知見)
- 全excel bin: `u32 件数 + 固定長レコード`。文字列はインラインまたは参照インデックス
- **アイテム参照はグローバル番号**(weapons→armor→misc連結順)
- **文字列参照はtbl ID**(string.tbl=idx+0 / patchstring=idx+10000 / expansionstring=idx+20000)
- **計算式はバイトコード**。セルはi32オフセット(-1=空)で `*code.bin` を参照
  - opcode: `00`=END, `01 n`=call(0=min,1=max,2=rand,3/5=skill(id.field)), `04 v`=変数, `07 b`=u8定数, `08 lo hi`=u16定数, `10`=+, `11`=-, `12`=*, `13`=/, `0A`=<, `15`=単項マイナス, `16`=三項演算子(暫定: 0B>,0C<=,0D>=,0E==,0F!=)
  - 変数表(skills文脈): 0..16=ln12,dm12,ln34,dm34,ln56,dm56,ln78,dm78,par1..par8,lvl / 17=edmn,18=edmx,20=toht,38=edns,40=ulvl,41=blvl,49-53=enma,exma,edma,enms,exms
- **levels.txt は levels.bin + leveldefs.bin に分割**コンパイル。新復号器が `levels_merged.txt` へ統合する。旧TXTにない `mon11-21`、`nmon11-21`、`umon11-14` にBIN実値あり。
- **treasureclassex.bin**: name char[32] / picks i32@32 / ヘッダu16群@36-55 / **Item1-10=char[64]×10 @56+64i** / **Prob1-10=u32×10 @696**
- **cubemain.bin** (328B): enabled/ladder/min diff/class/opはu8、param/valueはi32、numinputsはi8@16、versionはu16@18。入力7×8Bは `[flags:u16, entity:u16, one-based ref:u16, quality:u8, quantity:u8]`。出力3×84Bは flags/base item/ref/quality/quantity/type/lvl/plvl/ilvl、prefix u16×3、suffix u16×3、mod5枠。各modは **`property:i32, param:u16, min:i16, max:i16, chance:u16`**。旧cubedecの参照1行ずれ、flags/quantity、prefix/suffix、max/chance解釈は誤り。
- **monpreset.bin** (4B): **`[Act:u8, 種類:u8, ID:u16]`**。種類0=monplace、1=monstats、2=superuniques。旧 `monpresetdec.py` の `[種類,Act,ID]` と種類4は誤り。新出力は305件すべて解決済み。

### 3.3 D2R 3.3固有の制約(クラッシュ実績あり)
1. **文字列IDの衝突・上限外採番は禁止** — 現行ビルドは通常・legacyを横断して未使用のカスタム領域30,000～34,284へ新規キーを共通採番する。特殊な純正最大ID 251,780の後ろへ追加しない
2. **文字列キー用固定メモリを越えない** — D2R 3.xはキー約460 KiB、本文約1.3 MiBの固定枠を持つ。Nez独自キーは衝突なし4文字コード `z000` 形式へ圧縮し、長い元キーへ戻さない。逆引きは `build-report.json` の `namespaced_string_aliases`
3. **itemstatcost は511有効行(9bit、511は終端値)が上限** — 現行ビルドは純正368行 + 参照中のNez独自143行 = 511行。未使用9 statと対応8 propertyを除外しており、行を追加する場合は同数の再統合が必要
4. `data\global\dataversionbuild.txt` に **93787**(ビルド番号のみ)が必要(ないと「バージョン不整合」警告)
5. 行数がID固定参照される表は3.x範囲まで必要。旧buildではESR末尾をTAIL_BACKFILLしたが、同一IDの意味衝突を解決していないため「補完済み」と扱わない。新移植では参照書換えを含め再設計する
6. 文字列キー欠落は**警告のみ**(「文字列が見つかりません」ダイアログ→続行可)。クラッシュ要因ではない

## 4. ツールチェーン(`C:\Project2\nez109\tools\`)

一次復号の再生成・検証:
```
python tools\authoritative_bindec.py
python tools\verify_authoritative_redecode.py
```

期待結果: `PASS: 86 tables, all BIN row counts/sizes match; no unresolved fields or calc expressions`

`build.py` は旧 `extracted/decompiled` 前提なので再実行・配備しない。現行工程は `build_d2r33.py` を使用する。

D2R 3.3用ビルド・静的検証:

```
python tools\build_d2r33.py
python tools\verify_d2r33_build.py
```

新出力は `build\d2r33\nez\nez.mpq\`。旧 `build\nez\nez.mpq\` は比較専用で配備しない。

| ファイル | 役割 |
|---|---|
| mpqlib.py / pkexplode.py | MPQ v1読み込み+PKWARE explode(展開済みなので通常再実行不要) |
| bindec.py / bindec_all.py | 旧統計推定器。比較専用、ビルド入力生成には使用禁止 |
| authoritative_bindec.py | 1.10f固定構造による全固定長BIN復号。cubemainも呼び出す |
| calcdec.py | calc式バイトコード逆コンパイラ |
| cubedec.py | ソース構造準拠のcubemain専用デコーダ。旧構造誤読を修正済み |
| tcexdec.py / monpresetdec.py | 旧専用デコーダ。使用禁止（新固定構造復号器へ統合済み） |
| verify_authoritative_redecode.py | 全86表の件数・サイズ・行数・未解決値を検査 |
| build.py | 旧復号物を前提とするD2Rビルド。再設計まで使用保留 |
| build_d2r33.py | 純正3.3のExpansion/Warlock各表へNez差分を結合する現行ビルド |
| verify_d2r33_build.py | Warlock、511 stat、モードID、参照、HD、文字列、レベル750を静的検査 |
| prepare_d2r33_profile.py | 完全版を変更せず、指定したExcel表だけを含む起動切り分け版を生成 |
| dc6sprite.py | DC6→SpA1スプライト変換(フォーマット解読済み) |
| audit.py | **静的監査**(行数vs ESR、参照整合、数値異常)— 起動前に必ず実行推奨 |
| launchtest.ps1 | 起動+判定(CRASH=BlizzardError検出 / ALIVE / EXIT / NOSTART) |
| layouts/*.json | 導出済みレイアウト(参考) |

## 5. 旧ビルドで修正済みとされた項目（新復号物では再検証が必要）

1. 文字列ID衝突 → 300000+へ移動 ✅(文字列構成で起動確認済み)
2. itemstatcost 512上限 → 511行のまま出荷 ✅(単体構成で起動確認済み)
3. dataversionbuild.txt 追加 ✅
4. itemtypes参照表の取り違え(表示名→コード列に修正。接辞2,276件の宙ぶらりん解消)✅
5. TCex専用デコード → 新固定構造復号器で置換済み。旧tcexdecは使用しない
6. cubemain v2 → さらに構造誤読が見つかり、2026-08-25版で再修正済み。旧decompiled出力は使用しない
7. overlay名の位置ベース復元(states/missilesの参照切れ解消)✅
8. gems.txt空化バグ(整列キーをname列に変更)✅
9. uniqueitemsの負パラメータ(u16誤読)✅ / charstatsの'0'アイテム空欄化 ✅
10. levels系のID域補完(3.xはlevels 208行。Uber Tristram等の固定ID参照対策)✅

## 6. 旧ビルドの ACCESS_VIOLATION（履歴。現時点では切り分け再開禁止）

以下は旧 `extracted/decompiled` から作ったビルドの記録である。入力データ自体に構造誤読が確認されたため、再現しても移植版のクラッシュ原因を示すとは限らない。新 `redecoded` からD2R 3.3差分を再構築し、静的検査を通すまで二分探索を再開しない。

### 症状
- フル62ファイル構成で起動後**約9秒でBlizzardError**(AV)。全ダンプで**同一命令オフセット**(例: 0x7FF6A74E1D12、ベース差はASLR)= 単一のクラッシュ箇所
- ダンプ: `%USERPROFILE%\AppData\Local\Temp\BlizzardError\<日時>\`(Minidump.dmp + Crash.txt)と `%USERPROFILE%\AppData\Local\CrashDumps\`
- ダンプ内スタックバッファに文字列ロード痕跡(bnet.json等のパス、nezのキー'skillxname33'系、nez文字列本文)

### 起動テスト結果マトリクス(信頼できる結果のみ)
| 構成 | 結果 |
|---|---|
| グラフィックのみ | ALIVE |
| +文字列(ID修正後) | ALIVE |
| +hd | ALIVE |
| +excel G1(itemstatcost,itemtypes,properties,weapons,armor,misc,gems,elemtypes,events,compcode,plrmode,monmode,misscalc,skillcalc) | ALIVE |
| +G2(treasureclassex,states,overlay,missiles,skilldesc,skills,pettype,monstats,monstats2,monsounds,montype,monprop,monai,monumod,monequip,monlvl,monseq,monpreset,monplace,superuniques) | ALIVE(タイトル画面到達を目視確認)|
| +sets | ALIVE |
| **フル62ファイル** | **CRASH(AV, 9秒)** |
| フル − levels系(levels,lvltypes,lvlprest,lvlsub,lvlmaze,objects,experience) | CRASH |
| フル − levels系 − cubemain | CRASH |

※ ただし ALIVE 判定の一部は**監査修正前の旧ファイル**で取ったもの。修正後に旧ALIVE構成の再確認はしていない(重要な盲点)。

### 残り容疑(未単独検証)
`uniqueitems, setitems, runes, magicprefix, magicsuffix, automagic, uniqueprefix, uniquesuffix, uniqueappellation, gamble, belts, books, npc, shrines, itemratio, inventory(decoy), charstats, hireling, difficultylevels` + 「修正後のG1/G2ファイルの回帰」

### 注意: 判定のワナ
- **EXIT**(BlizzardErrorなしで終了)= データ検証死(参照切れ等)。**CRASH**(BlizzardError)= AV。別物
- Steam起動はフレークあり: **NOSTART/EXITは1回では信用せず再試行**(G2で2回EXIT誤判定→実はタイトル到達の実績あり)
- ゲーム内容のスクリーンショットはPrintWindowでは黒画面(D3D12)。全画面キャプチャは他ウィンドウが写るので注意(過去に事故あり)

### 後継への推奨手順
1. `python tools\audit.py` を実行し現状確認(現在の残差: weapons type2 '122'×3、gems mod3系12セル、TCexの'armoNN'参照は**正規**の自動生成グループTCなので無視)
2. **ALIVE-35構成を現行ファイルで再確認**(回帰チェック)。ALIVEなら残り27ファイルを2分割で追加(~5回で特定可能)
3. 特定後はこのプロジェクトの流儀: **binの生バイトを既知のバニラ行と突き合わせて構造を確定**してから直す(推測で直さない)
4. ダンプのAV箇所は毎回同じ → 特定ファイルを入れた時だけAVになるファイルが犯人

## 7. クラッシュ以外の既知の残課題

- **monlvl / experience / monpreset / inventory / automap**: 原BINから再復号済み。旧build.pyのDECOY_ONLYを廃止し、新出力へ接続する必要がある
- charstats、npc、difficultylevels、itemratioも固定構造で再復号済み。旧暫定値を流用しない
- 演算子0B/0C/0D/0E/0F(比較系)は出現例が少なく暫定割当
- fn3とfn5は両方skill()として出力(意味差未確認)
- TCexの`level`列は固定オフセット0x26で確定。旧統計推定の確度記録は破棄する
- 文字列は2.x時代のバニラJSONがベースのため**3.3の新キー(倉庫タブ、戦利品フィルタUI等)が欠け**「文字列が見つかりません」表示 → ESRの21ファイル構成から3.3キーを移植するのが正道(ESRのstringsフォルダ参照)
- HDスキルアイコン未変換(HDのスキルツリーでバニラ絵/空白の可能性)。アイテムHD化は完了(sprite 459個+items.jsonエイリアス1,670件)
- D:\のBattle.net版 `mods\nez` に旧ビルドの残骸あり(不要なら削除可)

## 8. 主要パス一覧

```
C:\Project2\nez109\
  Nez mod 1.10\nez109.mpq      原本
  extracted\                    MPQ全展開(2,095ファイル)
  extracted\decompiled\         旧統計推定出力（比較専用・使用禁止）
  extracted\redecoded\          固定構造で再復号した全86表（一次入力）
  vanilla\                      参照: pinkufairy(2.7 txt), SeonEngineer(2.x strings),
                                act1-pal.dat, hd-monsters.json, esr-itemstatcost.txt
  build\nez\nez.mpq\            旧復号物からのビルド（参考・再配備禁止）
  build\d2r33\nez\nez.mpq\      純正3.3差分方式の現行ローカルビルド
  tools\                        全ツール
  docs\nez-d2r-report.html      ユーザー向けレポート(artifact公開済み)
  HANDOVER.md                   本書
<Steam>\...\mods\nez\   デプロイ先(完全ビルド配置済み)
D:\Diablo II Resurrected\mods\Eastern_Sun_Resurrected\  3.x実働mod(最重要参照)
```

## 9. 参考リンク

- D2RMM文字列ID作法: https://github.com/olegbl/d2rmm/blob/master/DOCS.md
- ID一意性の議論: https://d2mods.info/forum/viewtopic.php?t=67360
- dataversionbuild: https://us.forums.blizzard.com/en/d2r/t/data-version-mismatch-detected-but-its-actually-not/162403
- HD monsters.json実例: https://github.com/DarkMasterMan0/DMMoD
- HD sprite/items.json実例: https://github.com/HighTechLowIQ/ModdingDiablo2Resurrected
- SpA1形式: https://github.com/eezstreet/D2RModding-SpriteEdit
- DC6/パレット: https://github.com/dschu012/dc6png
