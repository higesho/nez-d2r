# 独立監査 A: Nez 追加要素（アイテム・クラフト系）の移植状況（2026-09-06）

監査対象: Nez 1.10 一次データ（`extracted/data/global/excel/*.bin`、`extracted/data/local/lng/*.tbl` → `tools/mod-strings.json`）→ 復号 `extracted/redecoded/` → ビルド `build/d2r33/nez/nez.mpq/`（2026-09-05 23:46 の `build-report.json`、`nez-mod-20260905-2353.zip` 相当）。読み取り専用。作業スクリプトと中間ファイルは `build/audit2/A/`（付録）。数値はすべて実測。判定は 5 段階（✅移植済み＝実機確認あり／✅データ上は完全（未確認）／⚠️部分的／❌欠落／❓判定不能）。「実機確認済み」は `CURRENT_STATUS.md` に記録のあるものだけ。

前任の結論と食い違う所見は **太字** で示し、該当箇所（§）を明記した。

---

## 1. 判定表

| # | 要素 | 判定 | 根拠の要約 | リスク | 推奨対処 |
|---|---|---|---|---|---|
| 1 | Soul／Soul Hunter Medallion | ✅データ上は完全（ドロップ・合成・カウンタは実機確認済み §11.33） | ItemType `soul`/`gsol` は Body=1・BodyLoc rrin/lrin（指輪枠装備可）。Soul 基底 1,605 行・Soul ユニーク 1,605 行、prop 10,267 セルで未解決 0。召喚系 26 スキルの summon/pettype 全て存在。`0y5×2 → z872`（Medallion）、`shd + soul`（+1）、`shd + gsol`（+1024）、Soul→Jewel 1 件、Soul 入力 68 件が有効 | Soul 付与のアクティブスキルは横断所見 A-2（rightskill）の影響を受ける | 装備（指輪枠）と Soul 付与スキルの実機確認 |
| 2 | O-Skill（item_nonclassskill） | ⚠️部分的 | 付与先 381 スキル（5,751 セル）は全て skills/skilldesc/文字列/アイコン（≤156/157 枠）が揃い、Save Param Bits 10 で ID 968 まで保存可。**しかし Nez の全 540 スキルは `rightskill` が空欄**（1.10 は同列未使用、3.3 は右ボタン一覧の必須フラグ）。Nez 新規の付与先 226 のうち 123 は左右どちらにも割当不可、99 は左ボタン限定 | 重大（O-Skill 全般・Nez クラススキル・チャージスキルにも波及） | ビルダーで Nez 行の `rightskill` を補完（passive でなく skilldesc を持つ 407 行）。横断所見 A-2 |
| 3 | Unique 400+／Set 43／新 Affix | ✅データ上は完全（未確認） | Unique 2,441（Nez 原本 3,059 のうち index 空の 618 を除外）・SetItems 172・Sets 45・Prefix 285・Suffix 621・Automagic 637 が位置どおり全件出力。prop/par/min/max・base code・itype 全て解決。ID 幅（unique 12bit、affix 11bit）内。HD: 自前 invfile の Unique 214/214・Set 56/56 が uniques.json/sets.json に登録 | Nez で `enabled` 空欄の 460 行（うち 387 行は code あり）が D2R では `disabled` 空欄＝有効扱い（spawnable も空欄なのでランダム生成はされない）。文字列キー未登録 381 行はこの群の内側 | 460 行に `disabled=1` を明示（横断所見 A-3） |
| 4 | Cube クラフト（Stone／Socket Screw／Crowbar／Spirit Energy／Space Fragment） | ⚠️部分的 | Nez 1,688 行が全件出力、入出力トークン・mod 参照・class・version は D2R 文法で全て有効。Socket Screwer は `mod=sock 1-1`（item_numsockets 加算）、Crowbar は `useitem,rem`、SoJ 系は `sock=1` で成立見込み | **`op=15/18/6` の `param`（stat ID）が 1.10 行番号のまま 366 行**（横断所見 A-1）。公式 3×4 キューブに入らないレシピ 48 件（A-4）。`numinputs` 不一致 16 行は Nez 原本のバグ | `param` を stat 名経由で再番号付け |
| 5 | Rare Charm | ✅データ上は完全（未確認） | ItemTypes `char/scha/mcha/lcha` Rare=1（3.3 純正は空欄）。チャーム用 magic 接辞 prefix 264／suffix 128 は全て rare=1。RarePrefix/RareSuffix は itype `misc`（char の Equiv）で命名可 | D2R が `Rare` フラグをチャームにも適用するかは未確認 | 実機で Rare チャームの出現・命名を確認 |
| 6 | Ring／Amulet の Socket 化 | ✅データ上は完全（未確認） | ItemTypes `ring`/`amul` MaxSockets 1/1/1（純正 0）、boot/glov/belt 2、cloa 3。misc `rin` gemapplytype=0（武器系 mod）、`amu`=1（防具系）— ユーザー説明どおり。gems.txt は 3 系統のみで新列なし（D2R も同じ） | HD UI が指輪のソケット表示に対応しているか | 実機で指輪への宝石装着を確認 |
| 7 | Mystery Chest | ❌欠落（開封が成立しない） | Gheed 在庫 `0xs`(40)/`0xu`(2)/`0xv`(2)、Chest Key `0y9`(1、PermStore)。中身は msct 専用 suffix 359 行が隠しステータス `nez_stat400` に 1〜359 を書き、`msct + 0y9` の 359 レシピが `op=18 param=400 value=k` で判定する設計。**ビルドでは ISC 行 400 が `nez_stat395`（+Dexterity）なので全 359 レシピが一致しない** | 重大（機能全体） | A-1 の修正で解消 |
| 8 | Monster Gate | ✅データ上は完全（未確認） | `0y8`（type mgte、unique=1）＋ Unique 1 行 `charged nez_skill637 Lv250×1`。スキルは `srvmissile=imp spawn monsters`（Imp の召喚ミサイルと同じ経路）、leftskill=1、skilldesc/文字列あり。TC `Orbs` から落ちる | 右クリック割当不可（A-2、左のみ可） | 実機確認 |
| 9 | Portable Shrine | ✅データ上は完全（未確認） | `c12〜c16` は pSpell 6（純正の解毒薬と同じ関数）＋純正 state `shrine_*` ＋ stat/calc、`len=1750+stat(nez_stat505)`。TC `Shrines` に配置 | 傭兵への使用は D2R の傭兵ポーション UI 依存（pSpell 6 の効果が乗るか未確認） | 実機確認（自分／傭兵） |
| 10 | Golem Gear | ✅データ上は完全（未確認） | `ggr`（golg、2×2、Magic/Rare）、専用接辞 prefix 128／suffix 141／automagic 7、Unique 6、TC `Golem 3/6` 系 7 件、`swor + axe + m01×2 → ggr,mag`。Iron Golem は 1.10/3.3 とも `TargetItem=1` で itype 制限なし（任意アイテム消費） | なし | 実機確認 |
| 11 | Gem 拡張（Divine／Class／Diversity） | ✅データ上は完全（未確認） | gems.txt Nez 53 行（Divine 7、Faerie/Bone/Pearl/Amazonite/Opal/Tanzanite/Peridot 各 4、Materia 等）、全 mod プロパティ有効、misc 側 75 個の宝石型アイテム全てに gems 行あり、絵は全件 `nez/*` スプライト。公式宝石 34 行の Nez 改変（Sapphire=manasteal 等）が S1 修正後に反映済み | Diversity Stone は `levelreq 60〜200`（Nez 原設計） | 実機確認 |
| 12 | Rune／Runeword 拡張 | ✅データ上は完全（未確認） | 新 Rune 13（r34〜r46、gems 行・文字列・絵・TC・レシピあり）、新 Runeword 19（`z68l〜z694`、complete=1、rune/itype/prop 全て解決、文字列 19/19）、公式 Runeword 38 行の Nez 改変も反映 | なし | 実機で 1 本作成 |
| 13 | 恒久成長（Elixir／Book of Learning） | ❓判定不能 | Elixer 10 種（Akara 他 6 店、TC `Boosters`/`Elixer Set`）と All Knowing Book of Learning 4 段（ボスクエスト TC `Andarielq Base` 等、Picks −2）は全て **pSpell 3 に strength/maxhp/newskills 等を渡す**方式。D2R DataGuide は pSpell 3 の stat を hitpoints/hpregen/mana/manarecovery に限定と明記 | 効かない可能性（1.10 では動いていた） | 最優先で実機確認（Akara で購入可） |
| 14 | 特殊消耗品／Fruit／Boss Doll | ✅データ上は完全（未確認） | Money Bag（pSpell 6＋item_goldbonus 100、TC 14）、Fairy/Goddess Tears・Morsel・Meat（pSpell 5＝最大値比）、RIP（pSpell 6＋item_restinpeace）。Fruit 7 種（TC `Fruits`）→ `Cornucopia`（z1or）1 レシピ。Doll 22 種は全てボス TC に配置、絵あり | Doll の型が `herb`（1.10 と同じ）で装備不可 | 実機確認 |
| 15 | 新装備（Katana／Holy Water／Throwing Axe／Sorc Shoes／Elemental Orb） | ✅データ上は完全（未確認）※Orb は要注意 | Katana 3（swor/blde、両手可）、Holy Water `0xo`（hwtr→tpot、pal）、Barbarian 投斧 3（bart→taxe/barb）、Sorc 靴 6（sbot→boot/sorc）、Amazon 手袋 6、Cloak 3、銃 15 種 等。全て文字列キー解決、HD 絵 `nez/*` あり。**Elemental Orb（`fuk/egb/spg/cb1`＝fbal/lbal/pbal/cbal）は misc 表の Body=1・BodyLoc rarm/larm・Equiv misc**（盾枠ではなく武器／盾スロット両用の misc アイテム） | Orb の Equiv が `misc` のみ＝盾でも武器でもないため D2R の装備判定・HD スロット描画が未知 | Orb の装備を優先確認 |
| 16 | Magic Affinity | ✅データ上は完全（未確認） | `nez_stat359`（descfunc 4、Saved=1、SaveBits 12）は 508 枠内に残存。付与プロパティ `nez_prop271` は Unique 240・Set 8・Prefix 10・Automagic 15・Gems 3・Cube 2 で使用。スキル 261 行の `EDmgSymPerCalc` から参照（Fire Bolt 等） | 除外された `nez_stat360/361`（Day 表示）は参照 0 | 実機でダメージ増を確認 |
| 17 | Inventory 拡張（10×6／Cube 10×8） | ⚠️意図的逸脱の影響あり | `FORCE_OFFICIAL_LAYOUT` で 10×4／3×4 に固定。Nez の有効レシピのうち **最小必要マスが 13 以上のもの 48 件**（Doll 6〜7 個→Chain of Leaders 22 マス、scyt+ax04 系 17 マス、Hidden Class + trpg 16 マス 等）は公式キューブに入らない | 該当レシピは実行不能 | HD パネル対応まで、該当 48 レシピの入力を分割するか注記 |

---

## 2. 横断所見（重大度順）

### A-1【重大】cubemain の `param`（ItemStatCost の行番号）が 1.10 番号のまま — 366 行

- D2R DataGuide `cubemain.js`: op 3〜26 は「`param` を **ItemStatCost の stat ID** として」プレイヤー／入力アイテムのステータスを比較する。stat ID は ISC の行番号（3.3 の `*ID` はコメント列）。
- Nez の ISC は 1.10 純正 359 行の後ろに Nez 行が続く（`nez_stat359`＝行 359 …）。ビルドは 3.3 純正 368 行＋Nez 140 行（12+1 行除外）なので **Nez ステータスの行番号は +9 以上ずれ、さらに除外行でずれ幅が変わる**。ビルダーの `resolve_numeric_parameters()` は properties の param だけを名前化し、cubemain の `param` 列は素通し（`remap_cube_affix_ids()` は pre=/suf= のみ）。
- 実測（`a04b_cube_param.log`）:

| op | param | Nez 1.10 でのステータス | ビルドの行 param が指す先 | 行数 | 該当レシピ |
|---|---|---|---|---:|---|
| 18 | 400 | `nez_stat400`（Mystery Chest の中身番号） | `nez_stat395`（+Dexterity、メダリオン派生） | 359 | `msct + 0y9 -> <中身>` 全件 |
| 15 | 509 | `nez_stat509`（Stone の Required Level） | **行が存在しない**（ISC は 0〜507） | 5 | `any + ax14 -> useitem` |
| 6 | 483 | `nez_stat483`（+Min Damage） | `nez_stat487`（+Life） | 2 | `aqv + hpot`、`aqv` |
| 3 | 12 | `level` | `level`（純正領域は不変） | 319 | レベル制限レシピ（正常） |
| 15/18 | 59 | `poisonlength` | 同 | 10 | 正常 |

- 対処案: 復号→マージ前に cubemain の `param`（op 3〜26 の行）を Nez ISC の名前 `catalogs["itemstatcost"][param]` に置き換え、ISC 合流後に build 側の行番号へ戻す（`resolve_skill_index_sentinels()` と同じ二段階）。期待値: 400→405、509→505、483→479。検証器に「cubemain param が ISC 行数未満かつ名前一致」を追加。

### A-2【重大】Nez の全スキル 540 行で `rightskill` が空欄 — 3.3 では右ボタン一覧に出ない

- 1.10 の囮 skills.txt でも `rightskill` は 357 行全て空欄（1.10 エンジンは未使用、`leftskill` だけを見ていた）。復号器はバグではなく原本どおり空欄を出している（`a02c_skill_flags.log`: 既知 357 行で leftskill 一致、rightskill は原本・復号とも空欄）。
- D2R 3.3 の `skills.js`: 「rightskill=1 なら右マウスボタンの割当一覧に載る、0 なら載らない」。純正 3.3 は skilldesc を持つ非 passive スキル 253 行のうち 237 行が rightskill=1（左のみは 0 行）。
- 三方向マージは純正領域の空欄を 3.3 値で埋めるので**純正スキルは無事**だが、Nez 追加 540 行は全て `rightskill` 空欄のまま（`leftskill=1` は 178 行）。影響:
  - Nez クラススキル 42 行（各クラス 6）: アクティブ 23 行のうち右割当可 0、左のみ可 6（Shock Stream、Blur Spear、Automatic Fire、Plague Spray、Elemental Strike、Crusader Charge）、**どちらも不可 17**（Mass Cure、Summon Sword Familiar、Javelin Hail、Spirit of Stone、Divine Presence、Summon Dryad、Summon Ancient 等）。
  - O-Skill 付与先 381 のうち Nez 新規 226: 左のみ 99、**どちらも不可 123**（付与セル 2,081 件分）、passive 4。純正由来 155 は純正フラグどおり（neither 5 は元々モンスター用: Blood Mana／Defense Curse／FingerMageSpider／Siege Beast Stomp／MonCurseCast）。
  - チャージスキル・Monster Gate（nez_skill637 は左のみ可）・Soul 付与スキルも同様。
- 対処案: ビルダーで Nez 追加行のうち `passive≠1` かつ `skilldesc` あり（407 行）に `rightskill=1` を補完（純正の慣行に一致）。auras（aura=1 の 32 行）は純正でも rightskill=1。`leftskill` は原本のまま。検証器に「Nez 行の非 passive skilldesc 持ちは rightskill=1」を追加。**§11.34 の「O スキルは全て揃っている」は skills/skilldesc/文字列の有無としては正しいが、割当可否まで見ると不完全。**

### A-3【中】UniqueItems の Nez `enabled` 空欄 460 行が D2R では「無効化されていない」

- `apply_derived_columns()` は `enabled` が非空のときだけ `disabled`/`spawnable` を書く。Nez 原本で `enabled` 空欄の 460 行（見出し行 73＝code 空、テンプレート行 387＝`Checkmate` cm3・`Orb6` tet・`GG1` ggr・`Unique 2` skp 等）はビルドで `disabled` 空欄・`spawnable` 空欄。
- D2R では `spawnable` 空欄＝ランダム生成対象外なので実害は小さいが、TC から明示的に落とす経路があれば生成される（該当 TC 参照は本監査では未検出）。文字列キー未登録 381 行はこの群に含まれる（有効 1,981 行は 1,981/1,981 解決）。
- 対処案: `enabled` 空欄の Nez 行に `disabled=1` を明示。

### A-4【中】公式 3×4 キューブに入らない Nez レシピ 48 件（inventory 純正固定の副作用）

- 有効レシピ 1,813 件の入力に必要な最小マス数（各入力の invwidth×invheight×qty、型指定は同型の最小サイズ）を計算: 13 マス 23 件、14 マス 4 件、16 マス 12 件、17 マス 6 件、18／20／22 マス各 1 件（`a04b_cube_param.log`）。
- 例: `01d〜06d（Doll 6 個）→ Chain of Leaders` 22 マス、`07d+08d+09d+22d+23d+26d+21d → Soul of Support` 18 マス、`scyt + ax04 + m02 → useitem`（Scythe 2×4 ＋ 2×4 ＋ …）17 マス、`16d〜20d + trpg → useitem / sscr` 16 マス、`glov + mg6×2 + shld + 0xr → scg7/8`（Socket Screw 系）13 マス。
- Nez は Cube 10×8（80 マス）前提。HD パネル対応（再導入計画 A11）まで、この 48 件は実行不能として注記するか入力を分割する必要がある。

### A-5【低・Nez 原本】`numinputs` と入力個数の不一致 16 行（復号・ビルドとも同じ）

`rvl,qty=4 + m02 + p10 → p25`（numinputs 7、実 6）ほか、`armo/weap,bas + m02 + m03 + m04 → usetype`（5 vs 4）、`rn2/au2 + dgm1〜5 (qty=3) + m02,qty=4 → useitem`（5 vs 8〜10）。ゲームは個数不一致のレシピを成立させないので、Nez 1.10 でも動いていなかったはず。原本忠実の方針なら放置、直すなら numinputs を実数に。

### A-6【低】入力修飾子 `sock`（数値なし）3 行

`weap,sock`／`any,sock`（Crowbar のソケット回収 `any + 0wm → useitem,rem` と Hel ルーン系 `useitem,uns`）。D2R DataGuide は `sock=#` のみ記載だが、3.3 純正自身が `weap,sock`・`any,sock` を 2 行使っているので通る。

---

## 3. 各要素の詳細

### 3.1 Soul／Soul Hunter Medallion（残余確認）

- ItemTypes（`ItemTypes.txt`）: `soul`: Equiv1=misc、Body=1、BodyLoc1/2=rrin/lrin、Magic=1、Rare=1、VarInvGfx=3（black_materia／gem_greenprism／SaintElmosFire）。`gsol`（ビルダー新設）: 同じく rrin/lrin、VarInvGfx=0。`bodylocs` に rrin/lrin あり。→ **Soul は指輪枠に装備可能なデータ**（実機未確認）。
- misc: type=soul 1,605 行（unique=1、level 0、levelreq 0、rarity 3、spawnable 1、1×1、`invfile=gem_greenprism`）、gsol 1 行（`12o`、RedGem）。namestr は全て `z8u3`＝"ÿc1Soul"。
- uniqueitems: Soul 基底上のユニーク 1,605 行。prop 使用上位: oskill 2,291、skill 1,019、dmg-pois 294、hit-skill 280、res-pois 266、… 全 prop が Properties に存在、prop の stat が ISC に存在、スキル par は全て skills に存在（**未解決 0**）。
- 召喚・変身: Soul が付与する召喚スキル 26 種（Raise Skeletal Mage 82、Raise Skeleton 76、Hydra 21、nez_skill464 Lay Egg→nez_mon728、nez_skill492→nez_mon781、nez_skill639→nez_mon825、… Clay/Blood/Iron/Fire Golem）は summon 先 monstats・pettype が全て存在。`state` プロパティ（変身 nez_state230/219/245/221、monsterset）は states.txt に全て存在。
- レシピ（`cube_nez_build.tsv`）: `0y5,qty=2 → z872`（Medallion Shard ×2 → Soul Hunter Medallion、enabled=1、§11.16 A1 の書換え済み）。shd 入力 12 件: `shd + soul → useitem,uni`（mod nez_prop333 +1）、`shd + gsol`（nez_prop484 +1024）、`shd + ear`、`shd + 10u〜112`（Beast Foot 等 9 種の能力付与、nez_prop334〜344）。Soul 入力 68 件（Hidden Class 16d〜20d ＋ soul×5 or ×2＋bos 系 → useitem ＋ 12h、staf/scyt/palx ＋ soul×2 ＋ p27〜31（元素強化）、`soul + m02×2 + 0ya → jew,mod`＝Soul→Jewel 変換 1 件）。
- カウンタ: `nez_stat389`（Souls、SaveBits 20）と `nez_stat389b`（Kill Count、SaveBits 24）を op base とする派生行 27 行（Str/Dex/Vit/Enr/Exp/Gold/物理・魔法軽減/各元素マスタリー/min-max dmg 等）。`nez_stat482` は descfunc/op 空で非表示。**§11.33 の実装どおり。**
- 文字列: Soul ユニークの index キー 1,580/1,605 が build strings に存在。未登録 25 は `enabled` 空欄行（A-3 群）。
- HD: items.json `500`→`nez/gem_greenprism`、`12o`→`nez/redgem`。

### 3.2 O-Skill

- 付与プロパティ: `oskill`（func 22、stat item_nonclassskill）、`nez_prop324`（func 22×2: item_singleskill＋item_nonclassskill）、`nez_prop267`（func 12 範囲付与、min/max=スキル行番号 → §11.34 で 776 セル再番号付け済み）。
- 付与先: 381 スキル・5,751 セル（uniqueitems 2,667 セル、magicprefix/suffix の範囲付与 = "Frost/Flame/Bolt/Bone/Poison Skill Granting" 各 30〜38 行、setitems、sets、automagic、gems、runes、cubemain）。skills に存在しない名前 0。skilldesc 無し 0、`str name` 未解決 0、クラス無しの IconCel 最大 156（157 枠シート内）。
- 関数番号: 付与先の `srvdofunc/srvstfunc` は全て 3.3 純正スキルが使う番号の範囲内。Nez 全 540 行で純正が使わない番号は `cltdofunc=22`（nez_skill425）と `srvprgfunc1=36`（nez_skill618 Crusader Charge）の 2 件のみ。
- 保存ビット幅: `item_nonclassskill`/`item_singleskill`/`item_aura` は Nez 原本で Save Param Bits 10（純正 9）に拡張済み → スキル行 968 まで保存可（行 ≥512 の付与先 167 スキル・1,201 セルが該当）。`item_charged_skill` は 16 bit param（stuff 6 → ID 10 bit）。
- 割当可否（A-2）: 表 `oskill_targets.tsv`。Nez 新規 226: 左のみ 99・不可 123・passive 4。純正由来 155: L+R 57・R のみ 77・L のみ 2・不可 5（モンスター用）・passive 14。
- 上位付与先（セル数）: Skeleton Mastery 112（passive、問題なし）、nez_skill430 Unholy Bolt 105（左のみ）、Mace Mastery 82、nez_skill428 Teeth 77（左のみ）、nez_skill378 Frozen Armor 76（**不可**）、nez_skill394 Holy Fire 76（aura、**不可**）、nez_skill429 Bone Armor 76（**不可**）…

### 3.3 Unique／Set／Affix

| 表 | Nez 復号 | 既知 | Nez 追加 | ビルド出力 | 純正 3.3 | 位置一致 |
|---|---:|---:|---:|---:|---:|---|
| uniqueitems | 3,459 | 400 | 3,059（index 空 618 除外→2,441） | 2,879 | 438 | 2,441/2,441 |
| setitems | 299 | 127 | 172 | 312 | 140 | 172/172 |
| sets | 77 | 32 | 45 | 80 | 35 | 45/45 |
| magicprefix | 954 | 669 | 285 | 1,006 | 721 | 285/285 |
| magicsuffix | 1,368 | 747 | 621 | 1,406 | 785 | 621/621 |
| automagic | 681 | 44 | 637 | 681 | 44 | 637/637 |

- 追加行の列保存: lvl/lvl req/rarity/cost/version/carry1/nolimit は復号値と一致。prop 列の差分は全て par の名前化（`637`→`nez_skill637`）・`Sword Mastery`→`Blade Mastery`（83 件）・壊れた oskill 3 件の除去（§11.34）で、値の消失はない。
- 有効性: 全表で prop 未知 0、prop の stat 欠落 0（508 枠除外の 13 stat を参照する prop は事前に除外済み）、スキル par 未解決 0、base code 未知 0、itype/etype 未解決 0（`nez_type` 残滓 0）。
- Set: 45 セット（2〜6 点、`nez_set32` は 0 点＝Nez 原本の空セット）。部分ボーナス 41/45、全体ボーナス 44/45。SetItems の `add func` は 0/1/2。
- 接辞の枠: prefix 1,006・suffix 1,406 ≤ 2,047（11 bit）。Nez 行は全て rare=1・group あり・itype あり。level>99 の行 prefix 17／suffix 32／automagic 27（Nez のレベル上限 750 前提）。**S1 修正後の `etype1='orb'` は 5 行**（監査 09-05 時点 1,273）。
- 純正領域の Nez 改変: prefix 637 行・suffix 741 行が純正 3.3 と異なる（level/levelreq/frequency の全面改変＋itype 追加）— Nez の意図的なバランス変更で、三方向マージの規則どおり Nez 値が生きている。
- HD: Nez Unique の自前 invfile 214 件は全て uniques.json（index キー 212・名前 2）、Set 56/56 sets.json。残りは基底アイテムの items.json 経由（基底 code 未登録は code 空の 73 行のみ）。
- 文字列: Unique index 2,060/2,441・Set index 171/172（残 1 は見出し行 "Nez Mod"）・Set 名 45/45。重複 index キー 50（`Dark Lord Soul (Nor)` 等 Nez 内部重複＋`Azurewrath`/`Rings`/`Rainbow Facet`）は表示専用。
- RarePrefix 46／RareSuffix 155 は純正と同一（Nez 変更なし）。

### 3.4 Cube クラフト

- 行数: 復号 1,836（既知 148）→ ビルド 1,916（純正 227＋Nez 1,688＋ソウル補正 1）。Nez 復号の description は全件ビルドに存在。
- 文法検証（`a04_cube_validate.log`、D2R DataGuide の入出力コード表と照合）: 入力修飾子 `qty= nor mag rar uni crf set hiq upg bas exc eli nos noe low tmp sock`、出力 `nor crf uni mag set hiq pre= rar mod exc eli rep tmp suf= rch qty= sock= uns lvl= rem` — **全て D2R の表に存在**。未知アイテムトークン 0、mod の未知プロパティ 0、class は 7 職のみ、version 100/0、`min diff=2` 1 行、`firstLadderSeason=1` 4 行（Nez 1.10 の `ladder=1`）。numinputs 分布 2〜8 と 13〜14（A-4）。
- `pre=/suf=`: Nez 自身が使うのは 1.10 純正由来の 8 レシピ（pre 331 Prismatic 等）だけで、`remap_cube_affix_ids()` の対象（>669）は 0 行。公式 3.3 の 8 レシピは 1 始まり・Expansion 行除外の索引で意図どおり（Prismatic/Garnet/Cobalt/Coral/Jade/of Spikes/of the Leech/Savage）。
- 素材: Socket Screwer `mg6`（＋Rare/Set/Unique 版 rss/sss/uss）= `any,<品質> + mg6 → useitem` mod `sock 1-1` 5 件＋装備品合成 28 件。Crowbar `0wm`: `any,sock + 0wm → useitem,rem`（ソケット中身を取り出す＝D2R の `rem`）と `0wm + 0y2 → useitem`。Spirit Energy `m01`／Space Fragment `m02` は素材として多数（m02 は 168,068 G）。Stone 系（Blood Stone／Mana Rock／… `ax00〜`）は `nez_prop479/480`（`nez_stat509` Required Level 加算）を mod に使う 326 セル。**A-1 の `op=15 param=509` 5 行以外は成立見込み**。
- D2R 差: `ladder`→`firstLadderSeason/lastLadderSeason` へ写像済み。`op` は 1〜28 の範囲内。

### 3.5 Rare Charm

- ItemTypes: `char/scha/mcha/lcha` Magic=1・Rare=1（1.10 Nez と同値、純正 3.3 は Rare 空欄）。misc `cm1/cm2/cm3` level 28/14/1、rarity 4/8/12。
- 接辞: チャーム itype を持つ magic prefix 264／suffix 128（全て rare=1 → Rare 生成時に使われる）。RarePrefix 12 行・RareSuffix 1 行（`eye`）が itype `misc` を含み、`scha→char→misc` の Equiv 連鎖で命名可能。
- D2R 側: `Rare` 列の意味は 3.3 DataGuide で「1 なら Rare 品質で出現し得る」。チャームでの動作は未確認。

### 3.6 Ring／Amulet の Socket

- ItemTypes MaxSockets1/2/3: ring 1/1/1、amul 1/1/1、nrin/namu/rin2/cros/crs2/bbrn/dupc 1/1/1、boot/glov/belt 2/2/2、cloa 3/3/3（純正はいずれも 0）。1.10 Nez の `MaxSock1/25/40` から写像（`apply_derived_columns` が閾値 25/40 も補完）。
- misc: `rin` gemsockets=1 gemapplytype=0（武器 mod）、`amu` gemsockets=1 gemapplytype=1（防具 mod）、`cro/cr2/rn3` gemapplytype=0、Nez 独自の `13d/smu/14d/27d` は 1。純正 3.3 の rin は gemapplytype=1 なので **Ring=武器系は Nez の変更が保存されている**。
- gems.txt: 3.3 も weapon/helm/shield の 3 系統のみ（列追加なし）。指輪＝gemapplytype 0 → weaponMod、アミュレット＝1 → helmMod が適用される設計で、D2R でも同じ列を読む。

### 3.7 Mystery Chest

- アイテム: `0xs`（Gheed 40 個、18,000 G）、`0xu`（lvl 5、2 個）、`0xv`（lvl 23、2 個）、`0xt`（type pbox、別用途: `weap + m002 → useitem,mag` の str+1）。Chest Key `0y9`（Gheed 1 個、PermStoreItem=1、6 G）。ItemTypes `msct`: Magic=1、Rare=1、Equiv 空、StorePage weap。
- 中身の決め方: magicsuffix に itype msct 専用 359 行（Name キー `z56y`＝空文字列、group 58、level 1、frequency 1〜20、mod1 `nez_prop347`＝`nez_stat400` を 1〜359 に固定）。開封: `msct + 0y9 → <出力>` 359 行が `op=18`（入力アイテムの stat == value）で分岐（出力: 弾薬 4 種×8、aqv/cqv/hp1、amu/rin/cm1-3/jew/cro/cr2/tet、Diversity Stone、Elixer、Book of Learning bos/0w8/0w9/0wa、Bag of Experience、ggr mag/rar/uni …）。suffix の値 359 個とレシピの value 359 個は 1 対 1 で完全に対応している。
- **欠陥は A-1 のみ**（param 400 → ビルドでは `nez_stat395`）。TC 経由のドロップは無し（Gheed 専売、Nez 原設計）。

### 3.8 Monster Gate

- `0y8` Monster Gate（mgte→char、Magic、unique=1、1×1、絵 `town_portal`、3,200 G）。Unique 1 行（index 空欄・rarity 1・spawnable 1）に `charged nez_skill637 Lv250 ×1`。TC `Orbs` 1 件。
- `nez_skill637`（skilldesc nez_skdesc469 "Monster Gate Call"）: srvdofunc 空、`srvmissile=imp spawn monsters`（Imp が使う純正ミサイル: 着弾点にモンスターを生成）、Param1=12、leftskill=1、reqlevel 1。D2R でも同ミサイルは純正 Imp が使用中なので動作見込み。ただし右ボタンには載らない（A-2）。

### 3.9 Portable Shrine

- `c12` Armor（item_armor_percent 100）、`c13` Combat（min/max dmg% 100・tohit% 100）、`c14` Skill（item_allskills 3、state `shrine_skill` は純正の setfunc 9/remfunc 6 付き）、`c15` Mana Recharge（manarecoverybonus 600）、`c16` Experience（item_addexperience 150）。全て pSpell 6、cstate1=同じ state（更新用）、`len=1750（c16 は 2500）+stat('nez_stat505'.accr)`（nez_stat505 "Extra duration to portable shrines" は 508 枠内）。belt=1、TC `Shrines`。
- 同方式の Laurel/Inf Mana/RIP（nez_state239〜241、overlay は純正名へ置換済み §11.28）。
- D2R 差: pSpell 6 は 3.3 純正の解毒薬・解凍薬（`yps`/`wms`: state＋stat1/2）が現役なので stat 適用込みで動く。傭兵への使用は D2R の傭兵ポーション UI 経由になるが、pSpell 6 が傭兵に効くかは未確認。

### 3.10 Golem Gear

- `ggr`（golg→misc、2×2、level 1、rarity 5、Magic/Rare、VarInvGfx 3: golemgear1/2/Disc04）。接辞 prefix 128（att-skill 20・att 14・mana 11 …）／suffix 141（aura 23・hp 9・abs-* 27 …）／automagic 7。Unique 6（GG1／Unicron's Hunger／Cvalda／Reinventing the Steel／Angry Machines／Terminator）。TC 7（`Orbs`、`Golem 3/6` ×難易度）。レシピ `swor + axe + m01×2 → ggr,mag`、Mystery Chest から mag/rar/uni。
- Iron Golem: 1.10 Nez／3.3 純正とも `srvdofunc 57`・`TargetItem=1`・itypea/itypeb 空（任意アイテム）。Nez の calc1 は `stat('nez_stat388'.accr)+skill('Golem Mastery'.ln12)+…` で参照先は全て存在。

### 3.11 Gem 拡張

- gems.txt: 復号 121（既知 68）→ ビルド 121（純正 68＋Nez 53）。Nez 53 行の mod プロパティは全て有効、misc 側の宝石型アイテム 75 個は全て gems 行を持つ。
- 系統: Divine 7（`gdv/gdy/gdb/gdg/gdr/gdw/skd`、type gem5、level 55／levelreq 100）、Class Gem＝Faerie（sor）・Bone（nec）・Pearl・Amazonite・Opal・Tanzanite・Peridot 各 4 段、Diversity Stone 5 段（`0wo〜0ws`、gema、levelreq 60/135/200/9/94）、Materia 等。BetterGem 連鎖あり。
- 純正宝石 34 行の Nez 改変（Sapphire weaponMod2=manasteal、Emerald=dex、Skull weaponMod1=nez_prop443、r33 に nez_prop271 等）は復号修正（S1）後にビルドへ反映済み。
- gems.txt の `name` 列はコメント（ゲーム未使用、DataGuide）。アイテム名は misc namestr で全て解決。HD 絵は 53 件全て `nez/*` スプライト。D2R 側の gems.txt 行数制限は DataGuide に記載なし。

### 3.12 Rune／Runeword

- Rune 13 種 `r34〜r46`（Shift/Force/Stone/Sound/Water/Fire/Sunlight Glyph、Fortune/Gale/Killer/Prosperity/Sunbeam/Ultimate Rune）: misc・gems 行・`letter`・文字列 `z5wc〜z5wo`・TC 各 1・レシピ（合成 in/out）・HD 絵あり。
- Runeword 19（runes.txt 200 行＝純正 181＋19、`z68l〜z694`）: complete=1、Rune1〜6・itype・T1Code 全て解決、名前は `Ancient's Curse`／`Chaos|Depression's Triumph`／`Uberl00t`／`Halo`／`Shrines Forever` 等。`Runeword###` 名前空間衝突は §11.13 の別名化で回避（純正キーは保護）。純正 Runeword 38 行の Nez 改変（Black／Brand／Death／Destruction …）も反映。complete=1 は純正 99/181 → ビルド 118/200。

### 3.13 恒久成長

- Elixer 10 種（`ex0〜ex9`、type mpot、useable 1、**pSpell 3**、state manapot、stat1=strength/dexterity/maxhp/maxstamina/maxmana/各 resist、calc1=1 or 2、spelldesc 1 "Adds a one point permanent boost to strength" 等）。店: Akara／Lysander／Drognan／Ormus／Malah／Jamella 各 1。TC `Boosters`／`Elixer Set`。Mystery Chest 出力。
- All Knowing Book of Learning（`bos/0w8/0w9/0wa`、mpot、**pSpell 3**、stat1=`newskills` calc `1|3|6|9 × (1+stat(nez_stat453))`）: ボス初回撃破報酬は TC `Andarielq Base`／`Mephistoq Base`／`Diabloq Base`／`Baalq Base`（Picks −2＝確定 1 個）と各難易度版、`Radamentq`。**ユーザーまとめの「Act Boss 初回撃破の Skill Book」はこの経路**（純正の `ass` Book of Skill ではない）。
- D2R 側: DataGuide misc.js pSpell 3（SkillItemHealPotion）は「stat は hitpoints/hpregen/mana/manarecovery のいずれかであることを要求」と明記。1.10 では stat1 に任意のステータスを渡すと恒久加算されていた（Nez の動作根拠）。D2R で同じかは**データからは判定不能** → 実機最優先。代替は pSpell 8（SkillItemElixir: 純正 `elx` と同じ「item の mod class から stat を取り出して加算」）だが、その場合は mod class 側の設計が必要。
- Bag of Experience 17 段（pSpell 3、stat1=experience、TC 90 件）も同じ関数依存（§11.29 で紫表示は確認済みだが加算は未確認）。

### 3.14 特殊消耗品／Fruit／Boss Doll

- Money Bag `0y4`（fpot、pSpell 6、nez_state191、item_goldbonus 100、len 1500、TC 14: Act 2〜5 Junk）。Fairy Tear `0x7`（pSpell 5、mana 50%、TC 5）、Goddess Tears `0xc`（mana 100%、TC 1）、Morsel `0y7`（hitpoints 50%＋stamina 50%）、Meat `0y6`（100%）、RIP `c11`（pSpell 6、item_restinpeace、TC 4）。全て belt=1、絵 `nez/*` あり。pSpell 5 は「stat の maxstat 比」で純正 rvs と同じ。
- Fruit: `00f` Bananas／`01f` Cherries／`02f` Grapes／`03f` Orange／`04f` Pineapple／`05f` Radish／`06f` Pear（herb、lvl 3、TC `Fruits`/`Fruits2`）。`00f+01f+…+06f → z1or`（Cornucopia、Unique チャーム）1 件と各 `+ 0y3(magm) → useitem` 7 件。
- Boss Doll 22 種（`01d〜31d`, `0vm`、type herb、1×1）: Andariel/Duriel/Mephisto/Diablo/Baal は自ボス TC 6 件（各難易度）、Blood Raven/Griswold/Radament/Izual/Hephasto/Nihlathak/Summoner/Coldworm/Chimera/Damien/Lazarus/Countess/Marilith/Ariel 各 3、Tyrael・Demogorgon は TC 0（レシピ素材のみ）。Doll を使うレシピ: 5 体→Chain of Leaders 等（A-4 のマス数超過に注意）。絵は全件 `nez/*`（Demogorgon は countessdoll 流用）。
- Mystery Egg `0yb`（egg8、automagic 125 行の charged 召喚、pettype nez_pet59）と Eggomoter `0wy` も存在（対象外だが参照解決済み）。

### 3.15 新装備

- 武器 50・防具 66 行が全件出力、namestr 全て解決、HD 絵は `nez/*`（一部は純正 `amulet/amulet` 代替: Jewel Sword jsd、Glory Axe axg、Teeth tet、Shining Poison spg）。
- Katana `kat/9kt/7kt`（swor→blde、1or2handed、sockets 5、Unique 3/1/1）。Holy Water `0xo`（hwtr→tpot、class pal、投擲、絵 holywater1/2）。Barbarian 投斧 `0wl/0w3/0w2`（bart→taxe/barb、class bar）。Sorceress 靴 `0xw〜0y1`（sbot→boot/sorc、class sor、component 16、alternategfx lbt/vbt/mbt）。Amazon 手袋 `0vw〜0w1`（aglv）。Cloak `ck1〜3`（cloa、class ass）。Mythril/Laconium/Adamantium 一式、Robe 6、Staff 6、銃 15 種（gun0〜7、Equiv bow、弾薬 bul0〜7）。
- **Elemental Orb**: `fuk` Burning Orb／`egb` Energy Ball／`spg` Shining Poison／`cb1` Chill Ball（＋`tet` Teeth）は **misc 表**の type `fbal/lbal/pbal/cbal`（Body=1、BodyLoc rarm/larm、Equiv1=misc、class 空、Magic=1、level 1）。専用接辞 prefix 340／suffix 265（res-fire 等）、Unique 各 3、TC あり。1.10 では「両手どちらにも装備できる misc」として動いたと推定されるが、Equiv が `weap`/`shld` ではないため D2R の装備判定・HD スロット描画は未知（`sorw`＝Spectral Sword 系は mele/sorc の通常武器）。
- ItemTypes の `nez_typeNNN` 残滓は 0（§11.13 で解決済み、a03 で再確認）。

### 3.16 Magic Affinity

- `nez_stat359`（descfunc 4 "Magic Affinity Bonus"、Saved=1、Save Bits 12）はビルド ISC 行 368 に残存。除外は `nez_stat360/361`（Day 表示、参照 0）。
- 付与: `nez_prop271`（Unique 240・Set 8・Prefix 10・Automagic 15・Gems 3・Cube 2）。参照: skills 261 行の `EDmgSymPerCalc`（例 Fire Bolt `…+stat('energy'.accr)/3+stat('nez_stat359'.accr)`、`DmgSymPerCalc` に `nez_stat508` も使用）。skilldesc の説明行からの参照は 0（表示は stat 側の descfunc のみ）。
- staff 系 automagic での付与は 0 行（Unique/Prefix 側で付与）。

### 3.17 Inventory 拡張

- 復号: Amazon〜Assassin 10×6、Transmogrify Box 10×8。ビルド: 全職 10×4、Transmogrify Box 3×4（純正）。→ A-4 のとおり有効レシピ 48 件が入力不能、Nez の所持枠前提（Soul 1,605 種の収集、Doll・素材の保持）に対し所持容量が 2/3。

---

## 4. D2R 側の枠・仕様差で問題になり得る一覧

| 項目 | 3.3 の仕様／枠 | 本ビルドの実測 | 影響 |
|---|---|---|---|
| cubemain `param`（op 3〜26） | ItemStatCost の行番号 | Nez 1.10 の行番号のまま 366 行（A-1） | Mystery Chest 全滅、Stone 5 行、2 行 |
| skills `rightskill` | 右ボタン一覧の必須フラグ（純正はアクティブ 237/253 行が 1） | Nez 540 行全て空欄（A-2） | Nez アクティブスキルの大半が割当不可 |
| uniqueitems `disabled`/`spawnable` | `enabled` 列は無く `disabled`（1=無効）＋`spawnable` | `enabled` 空欄 460 行が両方空欄（A-3） | ランダム生成はされないが明示生成は可 |
| ItemStatCost 行数 | 実機で 509 行目から接続停止（§B1） | 508 行（368＋140、`nez_stat389b` 含む）ちょうど満杯 | 新規 stat 追加不可 |
| item_nonclassskill 等の Save Param Bits | 純正 9（ID ≤511） | Nez 原本で 10（≤1023）、charged は 16 bit/stuff 6 | 行 968 まで保存可（問題なし） |
| 接辞 ID | 11 bit（≤2047） | prefix 1,006／suffix 1,406 | 余裕あり |
| Unique／Set ID | 12 bit | 2,879／312／80 | 余裕あり |
| Expansion 区切り行 | 純正 TXT の `Expansion` 行は ID に数えない（`*ID` 列で確認） | ビルダーは除去して出力、`pre=` は除外索引で一致 | 問題なし |
| 入力修飾子 `sock`（数値なし） | DataGuide 未記載、純正 3.3 が 2 行で使用 | Nez 3 行 | 通る見込み |
| pSpell 3 の stat 制約 | hitpoints/hpregen/mana/manarecovery に限定と明記 | Elixer 10・Book of Learning 4・Bag of Experience 17 が strength/newskills/experience 等を使用 | 恒久成長系が無効の可能性（要実機） |
| pSpell 6 の stat 適用 | 純正 yps/wms が stat1/2 付きで現役 | Portable Shrine 5・Money Bag・Laurel・Inf Mana・RIP | 成立見込み |
| Horadric Cube 3×4 固定 | HD パネル固定（A11） | 48 レシピが 13〜22 マス必要 | 実行不能 |
| ItemTypes `Rare`／`MaxSockets*` | 列あり（DataGuide 記載） | char 系 Rare=1、ring/amul 1、boot/glov/belt 2、cloa 3 | HD 表示は未確認 |
| gems.txt | weapon/helm/shield の 3 系統のみ（1.10 と同じ） | 指輪=gemapplytype 0、アミュ=1 | 設計どおり |
| Elemental Orb の Equiv | 装備判定は Equiv 連鎖（weap/shld 等）を見る | `fbal` 等は Equiv1=misc・Body=1・rarm/larm | 装備可否・HD スロット描画が未知 |
| misc `compactsave` | 純正 64% が 1 | Nez 2,013 行の 95% が空欄 | セーブ肥大のみ（動作影響なし） |
| ItemTypes `UICategory` | 戦利品フィルタ／年代記用 | Nez 84 型は空欄 | フィルタ分類が「その他」になるだけ |

---

## 5. 実機で確認すべき項目（優先順）

1. **Elixer of Strength を Akara から購入して使用** → Str が恒久 +1 されるか（pSpell 3 の D2R 挙動を確定。NG なら Book of Learning／Bag of Experience も同時に NG）。
2. **A-1 修正後**: Gheed で Mystery Chest と Chest Key を買い、キューブで開封できるか（修正前は必ず失敗する）。
3. **A-2 修正後**: Nez クラススキル（例 Sorceress の Mass Cure、Necromancer の Leoric's Possession）を右クリックに割り当てられるか。O-Skill 付与アイテム（Frost Skill Granting 接辞の Frozen Armor 等）が割当・発動できるか。
4. Soul を指輪枠に装備できるか、Soul 付与スキル（召喚 Raise Skeletal Mage 等）が使えるか。
5. Elemental Orb（Burning Orb `fuk`）を装備できるか、HD でどのスロットに描かれるか。
6. Rare チャームの出現と名前表示、指輪への宝石装着（Ring=武器 mod、Amulet=防具 mod）。
7. Portable Shrine の効果と持続、傭兵に渡した場合の挙動。Money Bag／Fairy Tear／Morsel。
8. Monster Gate（左クリック割当）で敵が召喚されるか。Golem Gear を Iron Golem に消費できるか。
9. Runeword を 1 本（例 `Hotfoot`: r08+r39 in boots）作成し名前・効果を確認。新 Rune の絵。
10. Divine／Class／Diversity Gem の装着効果（gem5 型の Divine 系、gemf Faerie）。
11. Katana／Holy Water／Barbarian 投斧／Sorceress 靴の装備・表示。
12. Doll 6 個 → Chain of Leaders 等、13 マス超レシピが本当に不能か（A-4）。

---

## 付録: 再現手順と成果物（すべて `build/audit2/A/`、`python <script>.py` で再実行可、共通ローダは `common.py`）

| スクリプト | 内容 | 出力 |
|---|---|---|
| `a00_report_and_guide.py` | build-report の全ログ、DataGuide cubemain の op／入出力コード表 | `a00_report_and_guide.log` |
| `a00b_guide_misc.py` | DataGuide misc.js pSpell 表、skills/skilldesc/Runes/UniqueItems/ISC の該当列説明 | `a00b_guide_misc.log` |
| `a01_misc_dump.py` | Nez 追加 misc/weapons/armor 行の全列ダンプと型別集計 | `nez_misc_build.tsv` ほか、`a01_misc_dump.log` |
| `a01b_soul.py` | Soul の ItemType・ユニーク prop 検証・召喚参照・レシピ・カウンタ | `a01b_soul.log` |
| `a02_oskill.py` | O-Skill 付与先の収集と各スキルの条件列 | `oskill_targets.tsv`、`a02_oskill.log` |
| `a02b_oskill_detail.py` | 左右割当フラグ・関数番号の内訳 | `a02b_oskill_detail.log` |
| `a02c_skill_flags.py` | skills の真偽値列: 復号 vs 1.10 囮 vs ビルド（rightskill の検証） | `a02c_skill_flags.log` |
| `a03_unique_set_affix.py` | Unique/Set/Affix の行数突合・列保存・参照解決・HD/文字列 | `a03_unique_set_affix.log` |
| `a04_cube_validate.py` | cubemain の D2R 文法検証、Nez レシピの名前付きダンプ | `cube_nez_build.tsv`、`a04_cube_validate.log` |
| `a04b_cube_param.py` | op/param の stat ID 突合、pre/suf 対応、numinputs、キューブ容量 | `a04b_cube_param.log` |
| `a04c_affix_ids.py` | pre=/suf= の索引規則（Expansion 行）の確定 | `a04c_affix_ids.log` |
| `a05_features_1.py` | Rare Charm／Socket／Mystery Chest／Monster Gate／Shrine／Golem Gear | `a05_features_1.log` |
| `a11_gems_runes.py` | Gem 拡張、Rune／Runeword | `a11_gems_runes.log` |
| `a13_consumables_equipment.py` | Elixir／消耗品／Fruit／Doll／新装備／Magic Affinity | `a13_consumables_equipment.log` |
| `a13b_boss_reward.py` | ボス報酬（Book of Learning）の TC 経路、Mystery Egg | `a13b_boss_reward.log` |
| `a20_new_required_columns.py` | 3.3 が埋める列で Nez 行が空の列、Nez スキルのクラス別フラグ | `a20_new_required_columns.log` |
| `a21_disabled_check.py` | uniqueitems/setitems の enabled→disabled 写像 | `a21_disabled_check.log` |
