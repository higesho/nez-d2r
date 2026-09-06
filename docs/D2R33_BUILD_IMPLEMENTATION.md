# Nezeramontias D2R 3.3 再構築 実装記録

更新: 2026-08-26  
対象: Diablo II: Resurrected 3.3.93787 / Reign of the Warlock

## 現在の到達点

固定構造から再復号した `extracted/redecoded` を入力に、D2R 3.3.93787純正データへNez差分を重ねる新ビルドを実装した。

出力:

```text
build/d2r33/nez/nez.mpq/
```

旧 `build/nez/nez.mpq` は旧統計復号物から作った比較資料であり、配備しない。

生成と検査:

```powershell
python tools/build_d2r33.py
python tools/verify_d2r33_build.py
```

現在の静的検査結果:

```text
PASS: D2R 3.3 headers/modes, Warlock content, 511 stats, references,
HD fallbacks, strings, and level 750 progression verified
```

## 結合方式

- `data/global/excel/base`: Classic / Expansion純正3.3を土台にする
- `data/global/excel`: Reign of the Warlock純正3.3を土台にする
- 1.10既存行はコード・名前・位置で純正行へ差分上書きする
- Nez独自行は3.3純正領域の後ろへ追加する
- `sounds.txt` / `SoundEnviron.txt` は仕様どおりトップ側だけへ出力する
- 出力ヘッダーは各モードの純正3.3ヘッダーと完全一致させる
- `levels.txt` のNez入力には `levels.bin + leveldefs.bin` を統合した `levels_merged.txt` を使う

Nez独自行は、後年追加された同名の純正行へ上書きしない。たとえばNezと純正3.3がそれぞれ使う `Runeword171` 系は、Nez側を `nez_Runeword171` のように名前空間へ退避した。

ユーザー提供の3.x調査資料を運用規則へ反映し、純正行順維持、末尾追加、root/base間の数値ID整合、Func番号の非割当、保存bit幅を前提とする監査を採用した。現行表の実測値と要監査領域は `docs/D2R33_ID_REGISTRY.md` に記録する。文字列JSONのID割当はTXT行番号IDとは別に検証する。

`D2R Data Guide (Corrected)` のKnown File Limitsには文字列ID 65,536以降の回り込みも記載されている。現行Nez ID 30,000～34,284と、3.3純正21,904エントリのIDを65,536で折り返したスロットを比較し、衝突0件を確認した。ビルダーは新規IDを30,000～65,535へ制限し、純正の剰余スロットを避ける。検証器も同条件を静的検査する。

## Warlockの扱い

トップ側の純正Warlock定義を保持したままNezを追加している。

- `warl` / `grim`: `Class=war`, `StaffMods=war`
- `knif`: Warlock staffmodを維持
- Grimoire `wa1`～`waf`: Warlock側で有効、Expansion側では無効
- 純正WarlockユニークID 408～419: Warlock側で有効、Expansion側では同じIDの無効プレースホルダ
- Experience: Amazonと同じNezレベル750曲線をWarlock列にも設定

Nez独自のWarlock専用品はまだ追加していない。Warlockは当面、純正Warlock専用品とNezの汎用品を利用する。

## ItemStatCost上限

D2R 3.3純正368行とNez独自152行を単純結合すると520行になり、保存形式の上限511行を超える。

外部参照がなく、安全に除外できることを確認したNez独自stat 9件を除き、ちょうど511行にした。対応する未使用property 8件も除外した。検査では除外名への残存参照と、全propertyのstat参照先を再確認する。

## HDフォールバック

- 純正3.3 `items.json` 692対応を値ごと維持
- 純正3.3 `monsters.json` 723対応を値ごと維持
- 全2,821アイテムコードにHD対応あり
- 旧ビルドで変換済みのNezスプライトと、純正ジオメトリを借りる地面モデルを再利用
- 未対応モンスター35件は既存モンスターのHDモデルへフォールバック

専用3Dモデルが完成した項目から、対応JSONと資産を差し替えればよい。ゲーム上のアイテム定義と3Dモデル制作は分離して進められる。

## 文字列

- 現行3.3の通常21ファイル・legacy 17ファイルを土台にする
- 全純正キーと純正IDを維持する
- 参照中のNez独自キーは、大文字小文字を統合して衝突しない4文字コード `z000` 形式へ圧縮する
- 4文字コードと元キーの逆引きは `build-report.json` の `namespaced_string_aliases` に保存する
- 新規4,285件のIDは通常・legacyで共通に管理し、両方で未使用のカスタム領域30,000～34,284へ割り当てる
- 純正本文上書き0件、純正IDの65,536剰余スロット衝突0件を検証する

D2R 3.xにはローカライズキー約460 KiB、本文約1.3 MiBの固定メモリ枠があることが報告されている。長いNezキーを数千件追加した旧構成はこのキー枠を越え、読込直後ではなく後続の汎用 `memcmp` でACCESS_VIOLATIONを起こしていた。4文字化は表示文・数値IDを変えず、キー占有だけを削減する対策である。

参考:

- https://us.forums.blizzard.com/en/d2r/t/modding-crashes-due-to-exceeding-hardcoded-strings-limits/174915
- https://diablo2.io/post4469033.html

## 配備・起動試験状況

### 2026-08-26 解消確認

4文字キー版を再生成・静的検査した後、`Launch-D2R-nez.bat` をAI側から実行し、`D2R` と `BlizzardError` のプロセスを監視した。クラッシュ版は7～8秒で `BlizzardError` が出るため、20～25秒のD2R生存を起動成功とした。

| 構成 | 結果 |
|---|---|
| 通常文字列4,285件 | ALIVE 20.4秒 |
| 通常＋legacy文字列 | ALIVE 20.3秒 |
| smoke（文字列＋HD＋旧資産、Excel 0表） | ALIVE 20.4秒 |
| G1（基礎14表） | ALIVE 20.4秒 |
| G1+G2（スキル・モンスターを含む34表） | ALIVE 20.4秒 |
| full（root 79表/base 78表＋全資産） | **ALIVE 25.0秒、BlizzardErrorなし** |

Steam側の現在配置はfull。自動試験終了時にD2Rプロセスだけ停止した。これにより起動時ACCESS_VIOLATIONの切り分けは完了。次の検証対象はタイトル画面以降の新規キャラクター作成、Expansion/Warlock両モード、町・戦闘・アイテム生成・セーブ再読込である。

以下は解消前の二分診断履歴として残す。各節の「現在配備」「次回」は当時の状態であり、現在状態は上の2026-08-26節を正とする。

2026-08-25にSteam版3.3へ配備した。配備先とローカル成果物は2,861ファイルで一致し、主要9ファイルのSHA-256も一致した。旧配備物は次へ退避してある。

```text
<Steam>/steamapps/common/Diablo II Resurrected/mods/nez/nez.mpq.pre-d2r33-20260825/
```

その後、ユーザーが `Launch-D2R-nez.bat` から実起動し、2026-08-25 20:10に約4秒でBlizzardErrorのACCESS_VIOLATIONを再現した。旧ビルドと同じ `D2R.exe+0x1561D12` だが、Minidumpの実行時コードではこの位置は汎用の `memcmp` だった。10バイト比較の有効側は `LevelUpNotification`、相手側ポインタは無効であり、表コンパイル中の直接例外ではなく、前段の読込で生じたメモリ破損がUI初期化中に顕在化した形と判断する。

切り分け用に `tools/prepare_d2r33_profile.py` を追加した。完全版を保持したまま、指定したExcel上書きだけを含む構成を作れる。

```powershell
python tools/prepare_d2r33_profile.py --profile smoke
python tools/prepare_d2r33_profile.py --profile g1
python tools/prepare_d2r33_profile.py --profile g1-g2
python tools/prepare_d2r33_profile.py --profile core
```

旧実績のG1+G2+Setsに相当する35表 `core` も、2026-08-25 20:39に4秒後・同じ `D2R.exe+0x1561D12` でクラッシュした。さらにG1の14表だけでも20:44に同じ結果となり、Excel上書き0表の `smoke` も20:46に同じ汎用 `memcmp` 内（今回は `D2R.exe+0x1561D93`）でクラッシュした。よって再復号Excelは今回の直接原因ではない。

Nez文字列・HD・旧グラフィック資産・Excel上書きを全て除いた3ファイル `bare` はクラッシュせず、ゲーム開始まで到達した。起動時のバージョン不整合は `DataVersionBuild.txt` が `93787 CR CR LF` の8バイトになっていた独立バグであり、公式と同じ改行なし5バイト `93787` へ修正した。ビルダーと検証器も同じ誤りを再発させないよう修正し、完全版は再生成・静的検査合格済み。

公式ゲーム表＋Nez文字列（通常21＋legacy17）だけの `strings-only` は4秒後・同じ汎用 `memcmp` 内でクラッシュしたため、原因は文字列系と確定した。新規ID重複は0件。通常とlegacyを分けるため、現在は通常表示用21ファイルだけの `strings-modern` を配備済み。

strings-modernも3秒後・同じ位置でクラッシュしたため意味差分を監査したところ、旧生成器がD2R 3.3公式文字列を8,053件も旧Nez本文で上書きしていたことが判明した。対象には `ui.json`、`vo.json`、`bnet.json` も含まれ、公式保持方針と矛盾する。生成器を、公式キー・ID・全locale本文を完全不変にしてNez名前空間キーだけ追加する方式へ変更した。検証器も全公式本文の完全一致を検査する。修正版は公式上書き0件、追加4,752件で、意味差分のある通常ファイルは6件だけ。現在はこの修正版strings-modernを再配備済み。

公式本文保持版も3秒後・同じ汎用 `memcmp` 内でクラッシュした。実働ESRは公式最大ID 251,780を超える追加IDが0件で、カスタムIDを低い空き領域に置く。一方、旧生成器は特殊な最大IDの直後251,781～256,533へ追加し、255,999超も534件あった。D2R 3.3公式の通常＋legacy ID和集合では30,000～99,999が完全未使用なので、新規4,753キーを30,000～34,752へ共通再採番した。検証器にもカスタムID範囲30,000～99,999を追加。現在はこの低ID版strings-modernを配備済み。

低ID版も4秒後・同じ位置でクラッシュした。追加集合には最終Excelから参照されない旧システム文字列（`X`/`x` のBattle.net文面など）も含まれていたため、最終Excelのローカライズ列から実際に参照されるキーと名前空間aliasだけに限定した。ItemStatCost説明、CharStats、SkillDesc等の文字列列も明示している。13,291候補から未参照5,324件を除外し、新規追加は4,288件へ縮小。現在は最大グループの `item-names.json` 単独（公式1,660件＋新規2,817件）を配備済み。

`item-names.json` 単独は正常起動したため、新規2,817件のアイテム名群は起動時クラッシュ原因ではない。続く `skills.json` 単独（公式2,328件＋新規755件）も正常起動した。現在は残り4ファイル中最大の `monsters.json` 単独（公式534件＋新規450件）を配備済み。

`monsters.json` 単独も正常起動したため、新規450件のモンスター名群も原因から除外した。成功版は `nez.mpq.monsters-alive-20260825` へ退避し、現在は残り3ファイル中最大の `item-nameaffixes.json` 単独（新規223件）を配備済み。

`item-nameaffixes.json` 単独も正常起動したため、新規223件の接辞名群も原因から除外した。成功版は `nez.mpq.item-nameaffixes-alive-20260825` へ退避し、現在は `item-runes.json` 単独（新規27件）を配備済み。

`item-runes.json` 単独も正常起動したため、新規27件のルーン文字列群も原因から除外した。成功版は `nez.mpq.item-runes-alive-20260825` へ退避し、現在は最後の `levels.json` 単独（新規16件）を配備済み。

`levels.json` 単独も正常起動し、意味差分を持つ通常文字列6ファイルはすべて単独正常と確定した。成功版は `nez.mpq.levels-alive-20260825` へ退避し、現在は小さい3ファイル `item-nameaffixes.json` + `item-runes.json` + `levels.json` の組み合わせ版を配備済み。

小さい3ファイルの組み合わせも正常起動した。成功版は `nez.mpq.modern-small3-alive-20260825` へ退避し、現在は大きい3ファイル `item-names.json` + `skills.json` + `monsters.json` の組み合わせ版を配備済み。

大きい3ファイルの組み合わせはクラッシュした。各ファイル単独は正常なので、原因は3ファイル間の相互作用に限定された。クラッシュ版は `nez.mpq.modern-large3-crash-20260825` へ退避し、現在は `item-names.json` + `skills.json` の2ファイル版を配備済み。

`item-names.json` + `skills.json` の2ファイルでもクラッシュした。両ファイル間のキー重複・数値ID重複・NUL入りキーは0件。完全ペアは `nez.mpq.item-names-skills-crash-20260825` へ退避し、現在はitem-names新規2,817件を維持したまま、skills新規755件の前半378件だけを含む二分診断版を配備済み。

item-names新規2,817件＋skills前半378件（合計3,195件）もクラッシュした。前半378件版は `nez.mpq.item-names-skills-half1-crash-20260825` へ退避し、現在はskills前半189件を加えた合計3,006件版を配備済み。item-names単独2,817件との件数境界を確認する。

合計3,006件版もクラッシュした。丸い件数上限を直接確認するため、現在はitem-names新規2,817件＋skills新規183件＝合計3,000件ちょうどの診断版を配備済み。3,006件版は `nez.mpq.custom-3006-crash-20260825` へ退避した。

合計3,000件版もクラッシュしたため、3,000件固定上限説は否定した。成功するskills追加0件とクラッシュする前半183件の中間として、現在はskills前半92件を加えた合計2,909件版を配備済み。prefix件数を二分し、最初にクラッシュを導入するskills追加エントリを特定する。

```text
<Steam>/steamapps/common/Diablo II Resurrected/mods/nez/nez.mpq.full-d2r33-20260825-2010/
<Steam>/steamapps/common/Diablo II Resurrected/mods/nez/nez.mpq.core-crash-20260825-2039/
<Steam>/steamapps/common/Diablo II Resurrected/mods/nez/nez.mpq.g1-crash-20260825-2044/
<Steam>/steamapps/common/Diablo II Resurrected/mods/nez/nez.mpq.smoke-crash-20260825-2046/
<Steam>/steamapps/common/Diablo II Resurrected/mods/nez/nez.mpq.bare-alive-version-warning-20260825/
<Steam>/steamapps/common/Diablo II Resurrected/mods/nez/nez.mpq.strings-both-crash-20260825-2057/
<Steam>/steamapps/common/Diablo II Resurrected/mods/nez/nez.mpq.strings-modern-overrides-crash-20260825-2100/
<Steam>/steamapps/common/Diablo II Resurrected/mods/nez/nez.mpq.strings-modern-highids-crash-20260825-2116/
<Steam>/steamapps/common/Diablo II Resurrected/mods/nez/nez.mpq.strings-modern-lowids-crash-20260825-2121/
<Steam>/steamapps/common/Diablo II Resurrected/mods/nez/nez.mpq.item-names-alive-20260825/
<Steam>/steamapps/common/Diablo II Resurrected/mods/nez/nez.mpq.skills-alive-20260825/
<Steam>/steamapps/common/Diablo II Resurrected/mods/nez/nez.mpq.monsters-alive-20260825/
<Steam>/steamapps/common/Diablo II Resurrected/mods/nez/nez.mpq.item-nameaffixes-alive-20260825/
<Steam>/steamapps/common/Diablo II Resurrected/mods/nez/nez.mpq.item-runes-alive-20260825/
<Steam>/steamapps/common/Diablo II Resurrected/mods/nez/nez.mpq.levels-alive-20260825/
<Steam>/steamapps/common/Diablo II Resurrected/mods/nez/nez.mpq.modern-small3-alive-20260825/
<Steam>/steamapps/common/Diablo II Resurrected/mods/nez/nez.mpq.modern-large3-crash-20260825/
<Steam>/steamapps/common/Diablo II Resurrected/mods/nez/nez.mpq.item-names-skills-crash-20260825/
<Steam>/steamapps/common/Diablo II Resurrected/mods/nez/nez.mpq.item-names-skills-half1-crash-20260825/
<Steam>/steamapps/common/Diablo II Resurrected/mods/nez/nez.mpq.custom-3006-crash-20260825/
<Steam>/steamapps/common/Diablo II Resurrected/mods/nez/nez.mpq.custom-3000-crash-20260825/
```

なお、完全版の `states.txt` は純正232行+Nez独自71行=303行である。1.10実装には256行以上への明示警告があり、状態IDの旧来制約から安全とは言えない。一方、旧255行版も同じ汎用比較位置で落ちた履歴があるため、これを単独原因とはまだ断定しない。coreの起動結果を得た後、必要ならG1/G2内を分割し、状態表の扱いも独立して検証する。

この二分手順は4文字キー化により解消済み。現在はfull版を配備し、25.0秒ALIVEまで確認済みである。
