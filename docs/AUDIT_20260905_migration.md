# 独立監査: Nez 1.10 BIN → D2R 3.3 移植の整合性（2026-09-05）

監査対象: `extracted/data/global/excel/*.bin`（一次データ）→ `tools/authoritative_bindec.py`（復号）→ `extracted/redecoded/`（復号結果）→ `tools/build_d2r33.py`（三方向マージ）→ `build/d2r33/nez/nez.mpq/data/global/excel/`（配備データ）。
前任の結論（CURRENT_STATUS §11.13/§11.26/§11.33、`docs/NEZ_BIN_AUTHORITATIVE_REDECODE.md` 追記）は前提とせず、BIN の生値から再計算した。読み取り専用。作業スクリプトと中間ファイルはすべて `build/audit/` にある（末尾の付録参照）。数値はすべて実測。

---

## 1. 結論サマリ（重大度順）

| # | 重大度 | 所見 |
|---|---|---|
| S1 | **重大** | **復号器の「囮TXTアンカー優先」が treasureclassex 以外の 58 フィールド・1,970 セルで BIN 値を別名に書き換えている。** 1,970 セル全てが復号出力に誤名で出ており、うち 1,909 セルがそのまま配備データに載っている。内訳: magicsuffix 1,269（`etype1='orb'` が 1,273 行に付き、ほぼ全接尾辞がオーブに付かない）、levels 257（モンスター配置）、hireling 152（傭兵スキル）、monprop 98、monstats 80、monequip 36、gems 30、他 48。§11.33 が直した treasureclassex の +161 と同じ構図（Nez が公式行の参照先を変えているのにアンカーが隠す）が全リンカ参照に残っている。 |
| S2 | **重大** | **配備版の Levels.txt は 40 レベル・330 セルで Nez の BIN と異なるモンスターを置いている。** BIN では一度も配置されない 86 体が配備版のレベルに現れ（うち 76 体が §11.33 の「ソウルを落とさない末尾番号亜種」）、逆に Nez が配置した 7 体（fallenshaman5, nez_mon748, nez_mon833/834/835, nez_mon939, succubuswitch4）が消えている。→ **調査項目 A の「88 体問題」は Nez の原設計ではなく S1 の産物**。goatman8-10 等は Nez の原本ではどのレベルにも置かれていない。 |
| S3 | **重大（局所）** | superuniques 61〜65 行（Baal のウェーブ）が復号で純正に戻されている。BIN では Achmel(baalhighpriest)／Bartuc(unraveler5)／Ventar(venomlord)／Lister(baalminion1)／**Lilith(nez_mon790)** だが、配備版は純正の Colenzo/Achmel/Bartuc/Ventar/Lister の Class・Name。Nez のウェーブ改変（第5波 Lilith）が失われている。 |
| S4 | 中 | 復号器の第2の欠陥: 参照値 0（= 索引 0 の実体: skeleton1 / Attack / ac / whit / DT / strength / ama）を「空欄」として出力する列がある。magicprefix.transformcolor 79 セル、skills.summode 8、uniqueitems prop9/11・setitems prop4/5 の `ac`（+防御）5、monstats Skill1/3 の Attack 2、misc.stat1 1、itemtypes.staffmods 1。levels では mon8 以降の skeleton1 が空欄になり、ゲームは最初の空欄でリストを打ち切るため後続が無効化される（例: Lv4 石の原 mon 列 14 枠中 7 枠しか効かない）。 |
| S5 | 中 | monstats の `hcIdx` が配備版で 47 件重複（nez_mon704〜750 が公式の 704〜750 = uber*/demonspawner 等と同値）。検証器は hcIdx の一意性を見ていない。 |
| S6 | 中 | 三方向マージの「Nez==1.10 なら 3.3 値を通す」規則で 12,923 セルが 3.3 値に置換されている。大半はコメント列・文字列キー・`.flac` だが、ゲーム値も含む: weapons minstack/spawnstack 60、setitems（Bul-Kathos' Sacred Charge prop4 knock→dmg%）、sets（Civerb's 15→25）、uniqueitems（Bane Ash min/max）、monstats（Leap→MonLeap 8 行、druidhawk HP）、itemstatcost（Save Bits 6・Save Add 5・Send Param Bits 7）、hireling（Def/Lvl・HP/Lvl・SubType）、itemtypes（swor Equiv1 mele→blde）、superuniques（dark elder zombie5→darkelder）。設計上の判断だが「受け入れた逸脱一覧」として明文化されていない。 |
| S7 | 低〜中 | base（クラシック）側 `skilldesc.txt` に重複名 30 件（703 行）。公式 base の行順が root と全 232 行で異なるため、行番号でのモード補完が別名の行を継ぎ足している。lvlprest の Def 1090/1091 が公式（Pandemonium Finale / Colossal Summit）と Nez（Act2 Tomb gauntlet）で重複。 |
| S8 | 低 | Nez 原本由来の未解決参照 6 件（TC の Item に `Act 1 (N) HTH A`, `Act 1 (H) HTH A`, `Act 1 (N) Bow C`, `Act 1 (H) Bow C`, `cm4`, `Experience Bags A`）。1.10 でも解決していなかったので挙動は原作と同じ。 |
| S9 | 検証器の穴 | 今回の 2 件と S1〜S5 はいずれも「BIN の生値と配備値の突き合わせ」が無いため検出できない。識別子の一意性検査は root のみ・hcIdx/lvlprest Def/levels/hireling は対象外。 |

**問題なしと確認した主要点**（§5 に詳細）: treasureclassex の +161 は独立に再確認（1,261 件が一致、対立仮説は全て棄却）。他のリンカ参照の索引空間（行番号カタログ）は BIN 内の自己識別情報で全表一致。POSITIONAL 表と cubemain の行整列は 3.3 と一致。配備版の参照解決は S8 以外ゼロ。

---

## 2. 調査項目 A: 末尾番号亜種がソウルを落とさない件

### 2.1 索引空間 +161 の独立再検証（`build/audit/a_tc_index.py` → `a_tc_index.log`）

生値の読み取り: monstats.bin 1,404 行（424 B）、TreasureClass1..4 × 3 難易度は u16 でオフセット 134〜156（D2MOO `MonsterTbls.cpp` の `pTbl` と layout.json が一致）。superuniques.bin 85 行（52 B）、TC/TC(N)/TC(H) は u16 でオフセット 44/46/48。treasureclassex.bin 2,801 行（名前は先頭 32 B）。itemtypes.bin 187 行、`+0x1D` の TreasureClass フラグ付きは **5 種**（bow, weap, mele, armo, abow）。

1.10 ランタイム挙動（D2MOO で確認）: `DATATBLS_CreateItemTypeTreasureClasses()` が (1) 空の既定エントリ 1 行 → (2) フラグ付き型ごとに `do { … nLevel += 3; } while (nLevel <= 96)` で 32 段 → その後 `DATATBLS_LoadTreasureClassExTxt()` が bin 行を追加（**名前が空の行で `break`**）。名前→索引は `FOG_GetRowFromTxt(pTreasureClassExLinker)` で、TXT→BIN コンパイル時の NAMETOWORD もこのリンカ索引を書くので **BIN 値 = ランタイム索引**。Nez の bin に名前空行は 0 件なので打ち切りは起きない。よって理論値は 1 + 5×32 = 161。

データによる確認（モンスター名は囮TXTではなく **TBL 文字列**から取得）:

| テスト | 結果 |
|---|---|
| 全 TC 生値 16,848 セル: 0 が 9,363、65535（空）が 10、**1〜160 の値は 0 件**、非ゼロ最小値 218 | 生成クラス領域を指す参照なし |
| TC1 系 2,490 セルについて k=0..200 を掃引し、`tc_name[v−k] == "<TBL名> Soul (Normal/Nightmare/Hell)"` の完全一致数 | **k=161: 1,261 件**、k=177: 6、k=160: 1、他 0 |
| 同じく「名前を含む」緩い一致 | k=161: 1,688、k=160: 180、k=162: 170（隣接は部分一致の雑音） |
| 公式行の TC2/TC3（チャンピオン/ユニーク。囮TXT名→bin 行番号）と生値の差 | 12 列とも **446 件が差=161**、23 件は差 158〜168（Nez が隣接クラスへ変更: 例 thornhulk4 `Act 4 Champ A`→`Act 3 Champ C`、bin に両名が別行で存在） |
| TC4（クエスト）: andariel/mephisto/diablo 等 4 行が `Andarielq`(844) でなく `Andarielq Base`(847) | 差 164 だが両名が別 bin 行にあるので Nez の変更、索引ズレではない |
| superuniques: `<名前> Soul` 完全一致 | k=161 のみ 9 件。公式名との一致 61/61/61、不一致 6 は Coldworm/Corpsefire が自前クラス `Coldworm`/`Corpsefire` を指す Nez の変更 |

棄却した対立仮説: +160（空エントリなし）… 完全一致 1 件、+1／+0（生成クラスなし）… 0 件、生成分を末尾に置く旧方式… 0 件、型 4 種／6 種（+129／+193）… 0 件、「一部の行だけ別オフセット」… ソウル無し 226 体のうち k∈[−400,400] のどこかで `<名前> Soul (Normal)` に当たるのは 9 体だけで k は −392, −240, −369, −379, −250 とばらばら（偶然の一致）。

### 2.2 亜種の生値

| 系統 | TC1 生値（番号: 値 → +161 の名前） |
|---|---|
| goatman | 1:1466 Moon Clan Soul, 2:1467, 3:1468, 4:1469, 5:1470 Death Clan Soul, **6:613, 7:613 → Act 5 H2H A**, **8:614, 9:614 → Act 5 H2H B**, **10:615 → Act 5 H2H C** |
| clawviper | 1〜5: 1486〜1490（各自の Soul）、6,7: 613、8,9: 614、10: 615 |
| quillrat | 1〜5: 1476〜1480、6,7,8: 981 → `Quill 1` |
| skmage_pois / skmage_fire | 1〜4: 各自の Soul、5,6: 648 `Act 2 Cast B` / 655 `Act 5 Cast A` |
| succubus | 1〜5: 1713〜1717、6,7: 613 |
| fallen / skeleton | 1〜5: 各自の Soul、fallen6-8: 613、skeleton6,7: 605 `Act 2 H2H A` |

1〜5 番は連番の専用クラス、6 番以降は系統をまたいで同じ値（613/614/615）を共有する。単一の値がどの k でも系統名入りのクラスに化けることはないので、**これらの亜種が汎用クラスを指しているのは BIN の生値そのもの**（§11.33 の記述どおり）。同名ソウルクラスを持ちながら TC1 がソウルでないモンスターは 168 体、うち末尾番号 5 以上は 133 体（`build/audit/a_no_soul_monsters.tsv`）。

### 2.3 判定

「Nez の原設計としてソウルを落とさない」は **TC 値としては正しいが、ゲーム上の問題としては誤り**。

- Nez の BIN の levels（mon/nmon/umon 25 枠、`-1` で打ち切り）・monpreset・superuniques を走査すると、**末尾番号亜種は 1 体も配置されていない**（配置されているソウル無し個体 28 体はボスと Nez 固有モンスターで、それぞれ自前クラスを持つ）。23 体は他モンスターの minion/spawn として参照されるが、その親（fallenshaman6-8 等）自身も未配置。
- 配備版の Levels.txt に現れる「BIN では一度も配置されない 86 体」のうち 76 体がこの亜種（clawviper6-10, goatman8-10, quillrat6-8, skmage_*5-6, succubus6-7, fallenshaman6-8, cr_archer6-7, cr_lancer6-7, sandraider7/9/10, unraveler7-9, willowisp5-7, wraith6/8, vampire6/8 …）。原因は S1（levels の mon/nmon/umon 257 セルが囮アンカーで別モンスターに復号された）。例: 値 580 は BIN では `bighead6` だがアンカーが `quillrat6` と学習していた。
- したがって §11.33 の「未対応の判断事項: 亜種 88 体にラッパーを流用させるか」は不要。復号器を直せばこれらはレベルから消え、Nez が置いたモンスター（自前ソウル付き）に戻る。

Nez の MPQ 構成: `extracted/` は `nez109.mpq` 単一由来で、excel は bin 90／txt 63。txt は純正 1.10 と同内容（囮）で `-direct` 用の Nez 改変 TXT は無い。1.10 は BIN を読むので、ゲームが実際に見ていたのは bin。

---

## 3. 調査項目 B/C/D の所見

### 3.1 B: 復号器のリンカ参照（`build/audit/b_enum_refs.py`, `b_anchor_vs_catalog.py`, `b_alignment.py`, `b_impact.py`, `b_misc.py`, `b_zero.py`, `b_build_impact.py`）

**参照フィールドの総数**: ref-u8/u16/u32/i32 型 550 フィールド（@tbl 66、properties 92、monstats 88、itemtypes 87、skills 42、sounds 39、missiles 36、itemstatcost 27、overlay 16、treasureclassex 15、他）。

**索引空間の検証**（BIN 内の自己識別情報で「bin 行 i = 囮TXT 行 i」を確認）:

| 対象カタログ | 根拠 | 結果 |
|---|---|---|
| monstats | hcIdx(u16@0)==行番号 / BaseId 参照の一致 | 1404/1404 / 704/704 |
| skills | Id(u16@0)==行番号 | 357/357 |
| itemtypes / weapons / armor / misc | コード文字列（@0 / @0x80） | 103/103, 306/306, 202/202, 139/139 |
| items（weapons+armor+misc 連結） | gems.code（items リンカ i32）→ 囮コード | 68/68 |
| properties | bin の stat1 → itemstatcost 名 が D2R 3.3 の同名 property の stat1 と一致 | 237/237 |
| overlay / setitems / levels / superuniques | filename@2 / index@2 / Id@0 / hcIdx@8 | 293/293, 127/127, 133/133, 85/85 |
| treasureclassex | 名前@0 | 囮と 845/846 不一致 = 既知（Nez が並び替え）。名前で扱うので影響なし |
| monsounds, montype, monprop, monstats2, states, missiles, sounds, colors, events, bodylocs, hitclass, storepage, elemtypes, plrmode, monmode | 自己識別なし。アンカー（囮）とカタログの値→名前を比較して不一致ゼロ、または Nez 追加行（nez_*）のみ | 一致 |

→ **treasureclassex 以外に索引空間の取り違えは無い**。問題は索引空間ではなく、アンカーの優先順位にある。

**S1 の機構**: `make_decoder()` は `if value in anchors: return anchors[value]` をカタログより先に評価する。アンカーは「囮TXT の文字列 ↔ 同じ行の BIN 値」から学習するが、Nez が公式行の参照先を変えていると「新しい値 ↔ 古い名前」を学習してしまい、その値を持つ全行（Nez 追加行も含む）が古い名前で出力される。`b_anchor_vs_catalog.py` でアンカー名≠カタログ名となる (フィールド, 値) を機械的に列挙し、`b_impact.py` で該当セルを数えた:

| 表 | セル数 | 代表例（行: 出力された名前 ← BIN が指す名前） |
|---|---:|---|
| magicsuffix | 1,269 | etype1: 値 0 を `orb` と学習 → 1,273 行に `orb`（配備版 MagicSuffix.txt でも 1,273 行。BIN の etype1 で実際に `orb`(68) を指す行は 0、値 0=空欄が 1,269 行） |
| levels | 257 | mon/nmon/umon: 709 `skeleton1`←`nez_mon709`、478 `fallen3`←`succubuswitch5`、580 `quillrat6`←`bighead6`、53 `foulcrow1`←`goatman1`、557 `goatman3`←`baalhighpriest` |
| hireling | 152 | Rogue Scout Skill1 `Inner Sight`←`nez_skill737`、Skill2 `Fire Arrow`←`nez_skill670`、`Cold Arrow`←`nez_skill671`、Eastern Sorceror Skill3 `Ice Blast`←`nez_skill525` |
| monprop | 98 | prop1 `stupidity`←`deadly`、prop1(N/H) `cast2`←`nez_prop325`、prop2(N/H) `swing2`←`nez_prop271` |
| monstats | 80 | MonType 52: andariel/duriel/mephisto `demon`←`nez_mtype64/65/66`；Skill1 9: unraveler1 `Resurrect2`←`nez_skill445`；Skill5 4: succubuswitch4/5 `SuccubusBolt`←`nez_skill451`；MonProp 6: blunderbore `blunderbore`←`nez_mprop220-222`；spawn 5: evilhole1-3 `fallen1`←`quillrat1-3`；minion1: cantor4 `zealot3`←`nez_mon793` |
| monequip | 36 | monster `valkyrie`←`flyingscimitar`/`nez_mon1016`/… |
| gems | 30 | Sapphire weaponMod2 `cold-max`←`manasteal`、Emerald `pois-max`←`dex`、Perfect Sapphire weaponMod3 `cold-len`←`dmg-cold/lvl`、Skull weaponMod1 `manasteal`←`nez_prop443` |
| skills | 8 | pettype BloodGolem/IronGolem/FireGolem `golem`←`nez_pet20-22`；PrimeLightning srv/cltmissile `monsterlight`←`nez_mis884`；Cold Mastery passivestat1 `passive_cold_pierce`←`passive_cold_mastery`；Venom aurastat3 |
| setitems / sets | 8 / 7 | prop3 `charged`←`oskill`；Trang-Oul FCode5 `state`←`regen-mana` |
| magicprefix / weapons / armor / misc / montype / superuniques | 7 / 6 / 3 / 2 / 2 / 5 | itype6 `amul`←`nez_type117`；Scythe 系 type `pole`←`nez_type113`；Bone Helm 系 `helm`←`nez_type114`；herb stat1 `velocitypercent`←`item_restinpeace`；councilmember/succubus equiv1 `demon`←`nez_mtype63/62`；**superuniques Class 5（下記）** |

合計 58 フィールド・**1,970 セル**（公式領域 1,182、Nez 追加行 788）。復号出力 `extracted/redecoded/*.txt` では 1,970/1,970 がアンカー名で出ている。配備版 root TXT との突合（`b_build_impact.py`、キー／位置で行を対応付け）: **1,909 セルが誤名のまま配備**、17 は別値（hireling の派生処理）、44 は行対応不能（monequip 36 は整列不可で別扱い、setitems 7、magicsuffix 1）。一覧: `build/audit/b_anchor_impact_cells.tsv`, `b_build_impact_detail.tsv`。

**S3 superuniques の詳細**（`b_misc.log`）: bin 61〜65 行は hcIdx 61〜65 のまま Name(TBL)/Class が `Achmel the Cursed`/baalhighpriest、`Bartuc the Bloody`/unraveler5、`Ventar the Unholy`/venomlord、`Lister the Tormentor`/baalminion1、`Lilith`/nez_mon790。bin 68 行目に `Colenzo the Annihilator`/fallenshaman5 が移されている。復号出力・配備版とも Class は囮の fallenshaman5/unraveler5/baalhighpriest/venomlord/baalminion1、Name は `Baal Subject 1..5`（純正の Colenzo〜Lister）。Baal のウェーブは hcIdx 61〜65 固定なので Nez の第5波 Lilith は出現しない。同様に Vinvear Molech の Class succubuswitch1（Nez）が succubuswitch2（純正）に戻っている。

**S2 levels の詳細**（`b_build_impact.log`, `b_levels_diff.tsv`）: BIN の levels.bin（1.10 ランタイムは各リストを最初の −1 まで数える: D2MOO `LevelsTbls.cpp:250`）と配備版 Levels.txt を比較。差のあるレベル 40、セル 330。例: Lv9 Cave 2 の BIN は `nez_mon709, baalminion2, nez_mon770, …` だが配備版は `skeleton1, zombie2, cr_archer1, …`；Lv18 Crypt 1 の `nez_mon748, nez_mon813` が `skeleton1, zombie2`；Lv6 umon の `quillbear2` が `foulcrow2`。配備版だけに現れる 86 体・BIN だけに現れる 7 体は §1 S2 のとおり（nez_mon939 は Lv8 の `LEVELS_FIELD_FALLBACKS` で意図的に落とした分を含む）。

**S4 値 0 の欠落**（`b_zero.log`）: 空欄がセンチネル（−1）で符号化されるフィールドで、値 0 が「空欄」として出力されているもの: magicprefix.transformcolor 79（`whit`）、skills.summode 8（`DT`）、setitems.prop5 2 / prop4 1・uniqueitems.prop9 1 / prop11 1（`ac`）、monstats.Skill1 1 / Skill3 1（`Attack`）、misc.stat1 1（`strength`）、itemtypes.staffmods 1（`ama`）。levels では mon1〜7 に skeleton1 のアンカーがある列だけ 0 が `skeleton1` になり、mon8 以降は空欄（Lv4 石の原 mon 列: BIN は 14 枠、配備版は 8 枠目が空欄で実効 7 枠。Lv20 Tower 2 も同様）。

**意味的スポットチェック**: 上記の「BIN が指す名前」はいずれも文脈に整合する（ボス 3 体の専用 montype、Scythe 系の専用 itemtype、ゴーレム 3 種の専用 pettype、Nez 傭兵の専用スキル、宝石の Nez 改変 mod、Cold Mastery のマスタリー化）。逆にアンカー名は「Nez の変更を 1.10 純正へ戻した」形になっており、これは §11.33 の TC と同じ症状。

### 3.2 C: ビルダーのマージ規則（`build/audit/c_dupes.py`, `c_builder_rules.py`, `c_detail.py`, `c_base_pad.py`）

**識別子の重複（配備版 root）**: gameplay 識別子（skills.skill, states.state, missiles.Missile, monstats.Id, itemtypes.Code, properties.code, itemstatcost.Stat/ID, sets/setitems.index, superuniques.Superunique, overlay, monsounds/montype/monprop/monai, weapons/armor/misc code, levels Id/Name, charstats, skilldesc, npc, treasureclassex, gems, runes.Name）は重複なし。重複があるのは:

| 表.列 | 件数 | 評価 |
|---|---:|---|
| monstats.hcIdx | 47（nez_mon704〜750 ↔ 公式 704〜750: ubermephisto/uberdiablo/uberizual/uberandariel/uberduriel/uberbaal/demonspawner/demonhole…） | **S5**。公式 3.3 は 751 行（hcIdx 0〜750）。Nez の BIN の hcIdx=行番号をそのまま持ち込んでいる。エンジンが hcIdx でモンスターを特定する経路があれば Nez 行が Uber 扱いになる可能性。要一意化 |
| lvlprest.Def | 1090, 1091 | **S7**。公式 3.3 の新規行（Act 5 - Pandemonium Finale / Colossal Summit）と Nez の Act2 Tomb `gauntlet.ds1`/`gauntletpz.ds1`（LevelId 55/59、DS1 は配備済み）が同じ Def。Def 参照はどちらか一方しか引けない |
| skilldesc（base のみ） | 30 | **S7**。公式 base の行順が root と全行異なる（先頭 `attack` vs `abyss`）ため、行番号でのモード補完が別名行を継ぎ足す |
| uniqueitems.index | 48（Nez 内部の同名 47 + `Rings`） | 表示キー。ゲームは行番号で扱うので実害小 |
| monequip (monster,oninit,level) | 29 | 既知（整列不可・全上書き） |
| magicprefix/suffix・automagic・cubemain description・UniqueAppellation | 表示名／説明文 | 識別子ではない |

**merge_table の各方針の実データ検証**:

1. custom 行のキーが公式行と衝突する表（treasureclassex と同じ構図）: treasureclassex 172（修正済み）、monpreset 51、monequip 26、runes 12、lvlprest 2、uniqueitems 1。runes は `namespace_changed_string_keys` により `z68l` 等へ改名されるので出力上の衝突なし。monpreset は公式の act 内順序（1.10 と同順）が prefix として保たれ、Nez 行は末尾追加（act5 は 57+75 行）。ただし Nez が act1〜4 の途中に挿入した行（act1: Nez 62 行に対し配備版 47 行）は捨てられている。Nez の DS1 を使わない現方針では無害だが、記録しておくべき。lvlprest は S7。
2. `strip_legacy_values()` の露出（Nez==1.10 だが 3.3≠1.10 のセル = 3.3 値が通る）: 合計 12,923 セル。上位: sounds 4,782（`.flac` 等）、skilldesc 2,492（str short 219・descline 系）、skills 1,904（`*Param Description` 等コメント列）、missiles 644、monai 442、properties 408、itemstatcost 366（descval 177・descfunc 152・**Save Bits 6・Save Add 5・Send Param Bits 7**）、hireling 364（HireDesc 96・SubType 39・Def/Lvl 28・HP/Lvl 25）、overlay 286、misc 276、levels 156（EntryFile 118）、weapons 144（minstack/spawnstack 各 30）、setitems 133（`*item` 127・Bul-Kathos prop4/min4/max4）、monstats 107（Skill1 Leap→MonLeap 8、druidhawk HP）、shrines 98、gems 38、objects 37、magicprefix 35（transformcolor）、sets 34、uniqueitems 34（min/max）、npc 32、monsounds 20、runes 16、armor 15、magicsuffix 8、pettype 5、itemtypes 4（swor Equiv1 mele→blde）、monstats2 3、lvlprest 2、states 2（skilldelay setfunc/remfunc）、superuniques 2（dark elder Class）。これは設計どおりの挙動だが、ゲーム値の分（weapons スタック、set/unique の数値、monstats HP、hireling 成長、itemstatcost の保存ビット）は「3.3 の値を採用した」一覧として文書化が必要。
3. POSITIONAL 表の行整列（1.10 行 i と 3.3 行 i の識別）: magicprefix 669/669、magicsuffix 747/747、monumod 43/43、objects 573/573、shrines 23/23、uniqueappellation 25、uniqueprefix 53、uniquesuffix 69 で不一致 0。cubemain は説明文の文言が 117 行違うが input1〜4/output の組で比較すると 148/148 一致（Nez の改変 14 行は input/output が異なるので区別できる）。books は囮側が `unused` で比較不能（3 行、影響なし）。
4. `KEY_COLUMNS` にあって 1.10→3.3 でキーが変わった既知行: skills/skilldesc `Sword Mastery`（RENAMED_SKILLS で対応済み）、states `swordmastery`→`blademastery`、missiles `nehlithak*`→`nihlathak*` 11 行、itemstatcost `unused183`〜`unused212` 22 行（3.3 では実在 stat に改名）。states と missiles は Nez が値を変えていないので損失なし。itemstatcost は Nez が unused183/184/185/187/189〜193 の descstr と **unused186（Send Bits 32・Saved 1・Divide 1024・direct 1 に再利用）** を変えているが、unused186 はビルダーが意図的に退役させ、他は参照する property が 0 件。inventory 4 行は公式固定（FORCE_OFFICIAL_LAYOUT）。monequip 24／monpreset 56／treasureclassex 171 は上記。
5. モード補完（root/base の行番号継ぎ足し）: 公式 base と root で同一行番号の識別が食い違う表は skilldesc（232/232 行）と objects（4 行、行数同じなので補完なし）のみ。skilldesc が S7。

**検証器 `verify_d2r33_build.py` の穴（S9）**: (a) BIN の生値との突合が一切無く、復号器の意味誤りは通過する（今回の 2 件も S1〜S4 も検出不能）。(b) 一意性検査は root の固定 18 表のみで hcIdx・lvlprest Def・levels・hireling・base 側を見ない。(c) 参照解決は itemtypes と properties.stat のみ（monstats→TC/skills/missiles、skills→missiles/states/overlay、levels→monstats 等は未検査。ただし今回それらは S8 以外解決している）。(d) levels の mon リストが BIN と一致することを見ない。

### 3.3 D: 移行後データの整合性（`build/audit/d_refs.py`, `d_stats.py`）

**参照解決**（root 33 種・base 同）: 未解決 root 79 / base 57。内訳は全て公式 3.3 自身の慣行（`horse`/`pig` の monsounds、`self heal` skilldesc、`RecklessAttacksAOE`、`*enr`/`Gelid-Affix1` 等 PropertyGroups 経由の名前、`PreCrafted …`/`Annihilus` の TC Item、monequip の `*end*`）で、Nez 由来は TC の Item 6 名（S8）のみ。monstats→TC 12 列／skills／missiles／states／overlay／monsounds／montype／monprop／monstats2／levels→monstats／superuniques→monstats・TC／hireling→skills／cubemain の pre/suf（検証器）等は **未解決 0**。

**統計的な兆候**: Nez 行の monstats Exp は Lv 帯中央値の 20 倍超／1/20 未満が 14 行（nez_mon763 Lv32 Exp1705 など、ボス相当で説明可能）。「通常 TC1 から MonLvl+30 超の levelreq に到達する殺害可能モンスター」31 体のうち、例示 10 体中 6 体（thornhulk5, slinger7/8/9, cr_archer6/7: Lv6 で `Act 5 H2H A`→levelreq 65）は S2 の誤配置亜種で、復号修正で消える。uniqueitems は Nez のレベル上限 750 に合わせた lvlreq（100〜294）が多数（605 行）で索引ズレの指標にならない。weapons/armor に levelreq>level+40 は 0、misc は Nez 宝石 27 件（gdv 等 level 55 / levelreq 100、原作設計）。

---

## 4. 推奨修正（優先順）

1. **復号器 `authoritative_bindec.py` `make_decoder()`（S1/S3/S4）**: 行番号カタログが検証済みの全ターゲットで **カタログをアンカーより優先**する（現在 treasureclassex だけに入れている分岐を全リンカ参照に広げる）。アンカーは (a) カタログが引けない値、(b) `@tbl`、(c) 整合性チェックの用途に限定。値 0 は、その列の空欄符号化がセンチネル（囮の空欄セルが −1 で格納されている）なら `catalog[0]` を出す。再復号後の期待差分: 1,970 セル + 値 0 の約 100 セル + levels の skeleton1 枠。`verify_authoritative_redecode.py` に「アンカー名≠カタログ名の件数 = 0」を追加。
2. **再ビルド後の再評価**: levels の 40 レベル（Nez の配置に戻る。Lv8 の fallback は別途判断）、Baal ウェーブ（Lilith）、傭兵スキル、宝石 mod、ボス montype、magicsuffix の `orb` 除外解消、monprop、`check_soul_drop_rate()`／§11.33 の到達性集計（88 体問題は消える見込み）。
3. **ビルダー（S5/S7）**: Nez 行の monstats `hcIdx` を公式最大値（750）より上へ振り直す（または少なくとも衝突ゼロを検証）。lvlprest の Nez Def 1090/1091 を未使用番号へ。モード補完は行番号ではなくキーで行う（少なくとも skilldesc）。monpreset の act1〜4 挿入行は「捨てている」と明記。
4. **検証器（S9）**: (a) BIN 生値→配備値の往復検査: monstats.bin の TC/Skill/MonType/MonProp/spawn、levels.bin の mon 枠、superuniques.bin の Class/TC、hireling.bin の Skill を直接読み、カタログで名前化して配備 TXT と比較（今回の `build/audit/b_build_impact.py` の方式）。(b) 一意性: hcIdx、lvlprest Def、levels Id、base 側の名前解決表。(c) 参照解決を monstats/skills/levels/superuniques/hireling まで拡張（公式が元々未解決の名前は許容リスト化）。
5. **文書化（S6）**: 「Nez==1.10 のセルは 3.3 を採用」で置き換わったゲーム値（weapons スタック、setitems/sets/uniqueitems 数値、monstats HP/Skill、hireling 成長、itemstatcost 保存ビット、itemtypes Equiv、superuniques Class）を受け入れ済み逸脱として CURRENT_STATUS に列挙する。`build/audit/c_builder_rules.log` に表・列別の件数と例がある。

---

## 5. 今回問題なしと確認できた範囲

- **treasureclassex の索引 +161**: D2MOO のロード順、BIN 生値の分布（1〜160 の値なし、非ゼロ最小 218）、TBL 名との完全一致 1,261 件（対立仮説は 0〜6 件）、公式 TC2/TC3 の 446 件一致、superuniques 9/9 で確定。§11.33 の修正は正しい。
- **他の全リンカ参照の索引空間**: monstats/skills/itemtypes/weapons/armor/misc/overlay/setitems/levels/superuniques は BIN 内の自己識別情報で行整列を確認、properties は D2R 3.3 と stat1 が 237/237 一致、items 連結索引は gems 68/68 で確認。自己識別の無いターゲット（monsounds, montype, monprop, monstats2, states, missiles, sounds, colors, events, bodylocs, hitclass, storepage, elemtypes, plrmode, monmode, pettype）はアンカーとカタログの不一致が Nez 追加行以外ゼロ。
- **配備版の識別子一意性**: skills/states/missiles/monstats Id/itemtypes/properties/itemstatcost/overlay/superuniques/montype/monsounds/monprop/monai/levels/npc/treasureclassex（重複修正後）/runes/gems/weapons・armor・misc（表をまたいでも重複 0）。
- **POSITIONAL 表と cubemain の行整列**、**monpreset の公式順序**、**1.10→3.3 改名キー（states/missiles）に Nez 変更なし**、**runes の名前衝突は名前空間化で回避済み**。
- **配備版の参照解決**: Nez 由来の未解決は TC Item の 6 名のみ（原作でも未解決）。
- 検証器 `verify_d2r33_build.py` が見ている範囲（ヘッダ、行幅、508 stat、itemtypes 参照、properties.stat、root の識別子、cube pre/suf、経験値表、HD 対応、文字列、アニメフラグ、TC 名重複、ソウル率）は本監査でも矛盾を見つけていない。

---

## 付録: 再現手順と成果物（すべて `build/audit/`）

| スクリプト | 内容 | 出力 |
|---|---|---|
| `a_tc_index.py` | A: TC 索引の掃引・生値・公式行・superuniques・亜種 | `a_tc_index.log`, `a_no_soul_monsters.tsv`, `a_monstats_tc_raw.tsv` |
| `b_enum_refs.py` | layout.json の参照フィールド全列挙 | 標準出力 |
| `b_anchor_vs_catalog.py` | 全リンカ参照でアンカー名 vs カタログ名 | `b_anchor_vs_catalog.tsv/.log` |
| `b_impact.py` | 不一致セルの復号出力・properties/itemtypes/monstats/skills の索引確認 | `b_anchor_impact_cells.tsv`, `b_impact.log` |
| `b_alignment.py` | 行番号カタログの自己識別による整列確認 | `b_alignment.log` |
| `b_misc.py` | superuniques 61〜65、gems 整列、亜種の配置 | `b_misc.log` |
| `b_zero.py` | 値 0 の欠落 | `b_zero.log` |
| `b_build_impact.py` | 不一致セルの配備状況、levels BUILD vs BIN | `b_build_impact.log`, `b_build_impact_detail.tsv`, `b_levels_diff.tsv` |
| `c_dupes.py` | 配備版の識別子重複（root/base） | `c_dupes.log` |
| `c_builder_rules.py` | strip_legacy 露出／POSITIONAL 整列／改名キー／custom 衝突 | `c_builder_rules.log`, `c_builder_rules.json` |
| `c_detail.py` | hcIdx・lvlprest・base skilldesc・runes・monpreset・改名キー・cubemain | `c_detail.log` |
| `c_base_pad.py` | モード補完の行順不一致 | `c_base_pad.log` |
| `d_refs.py` | 配備版の参照解決（公式との突合付き） | `d_refs.log` |
| `d_stats.py` | レベル帯の統計チェック | `d_stats.log` |

実行: `python build/audit/<script>.py`（`PYTHONIOENCODING=utf-8` 推奨。`c_*.py` の一部は `tools/build_d2r33.py` を import する）。
