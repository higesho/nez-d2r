# 独立監査 B: Nez 追加要素の移植状況 — スキル・モンスター・マップ・ルール系（2026-09-06）

対象: `extracted/data/global/excel/*.bin`（Nez 一次データ）→ `extracted/redecoded/*.txt`（復号）→ `tools/build_d2r33.py`（三方向マージ）→ `build/d2r33/nez/nez.mpq/`（配備データ、`dist/nez-mod-20260905-2353.zip` 相当）。
前任の結論（CURRENT_STATUS §11.5〜§11.34、`docs/AUDIT_20260905_migration.md`）は前提とせず、Nez 復号値・1.10 純正（囮 TXT）・3.3 純正・ビルド出力の四者を全セルで突き合わせ、疑わしい所は BIN 生値まで戻って確認した。読み取り専用。作業スクリプトと中間ログはすべて `build/audit2/B/`（付録参照）。数値はすべて実測。

判定記号: ✅済＝実機確認済み／✅完＝データ上は完全（実機未確認）／⚠️＝部分的／❌＝欠落／❓＝判定不能。

---

## 1. 判定表

| # | 要素 | 判定 | 根拠の要約（実測） | リスク | 推奨対処 |
|---|---|---|---|---|---|
| 1a | Nez 追加スキル 540 行 | ✅完 | skills 897→969 行、Nez 行 540/540 配備。Nez 行のセル差は 6 件のみで全て意図的（`nez_type` 解決 3、オーバーレイ純正化 2、`unused186` 除去 1）。関数番号は全列で 1.10↔3.3 の対応が同一（再番号無し）。 | 低 | — |
| 1b | 公式スキルへの Nez 変更（Zeal／Fury 等） | ⚠️ | Nez が値を変えた 263 スキル 3,012 セルは保持。**Nez が「消した」448 セル（323 スキル）は 3.3 値が復活**: 前提スキル `reqskill1/2` 171 セル（BIN 生値 65535＝Nez は全 897 行で前提条件を全廃）、Fury `interrupt`、Twister `Param1`、AndrialSpray `HitShift`、Frozen Armor `aitype`。`range` 270 は表記差のみ。 | 中（Nez の「前提無し・高 reqlevel・可変スキルポイント」設計が半分だけ再現） | ビルダーに「Nez で空欄＝Nez の値」列を追加（`AUTHORITATIVE_BLANK_COLUMNS` の skills.reqskill1-3 拡張）。他表も同方針で再検討（§2-1） |
| 1c | 3.3 値への置換（strip_legacy S6）のゲーム値 | ⚠️ | skills でゲーム値 200 セル超（Param/EMin/mana/delay/aurastat 等、例: Exploding Arrow mana 10→20、Immolation Arrow delay 25→15、Thorns `aurastat1` thorns_percent→item_attackertakesdamage）、monstats 160 セル（spiritwolf HP 60-82→130 等）。設計どおりだが Nez 未変更スキルは 3.3 バランス。 | 低〜中 | 受け入れ逸脱として明記（詳細 §3.1.3） |
| 1d | 関数番号の意味変更 | ✅完（例外 1） | skills 6 列・missiles 8 列・states 2 列・skilldesc 3 列・monstats 4 列・objects 4 列を 1.10↔3.3 同名行で照合。再番号は無く、差は Blizzard の個別調整のみ。Nez 行が使う番号は全て 1.10 純正が使う番号（3.3 DataGuide に同名で存在）。**例外**: missiles `pSrvHitFunc=64948／pCltHitFunc=64952`（1.10 TXT の `*12`/`*16` をコンパイルしたゴミ値）が royalstrikechainlightning・nez_mis712・nez_mis786 に残存（3.3 は空欄）。 | 中（範囲外関数番号。Royal Strike／nez_skill618 の着弾で未定義動作） | 3 行の両列を空欄に正規化（3.3 と同じ） |
| 1e | 数値スキル ID 参照 | ❌（monprop）/ ✅完（他） | 直接参照列（skills/charstats/hireling/monstats/states/missiles/skilldesc）は数値 0。func-12 範囲 776 セルは §11.34 で修正済み。**monprop の Nightmare／Hell 列 `par1-6 (N)/(H)` は未変換**: スキル番号 187+188 セル、状態番号 62+62 セルが Nez 行番号のまま（＝3.3 では −72／−48 ずれた別スキル・別状態）。201 monprop、252 モンスター、うち配置済み 136 体（arach/batdemon/blunderbore/bonefetish/corruptrogue/baalhighpriest…）。 | **高**（NM/Hell で Nez モンスターのオーラ・被弾スキル・状態が全て別物） | `related_code_column()` に `par{n} (n)/(h)` → `prop{n} (n)/(h)` を追加して再ビルド。検証器 `check_numeric_skill_references()` に monprop 全 18 列を追加 |
| 1f | Corpse Mine（nez_skill751） | ✅完 | 行番号 823（Nez 751+72）。srvst/srvdo/cltst/cltdo=15/31/20/31（Raise Skeleton 系＝死体対象召喚）、summon nez_mon1011（Wake of Destruction 複製、AI AssassinSentry、Skill1 nez_skill752 S2）、物理 40-80(+18-20/lvl)＋火 7-11(+3-4/lvl)、`TargetCorpse=1`、pettype assassintrap、`petmax 5+stat('nez_stat384')`。全セル一致（`itypea1` の nez_type185→`crpm` 解決のみ）。 | 低 | 実機で「死体に設置→爆発（物理＋火）」を確認 |
| 1g | Monster Gate（nez_skill637／アイテム `mgat`） | ✅完／❓挙動 | 行 709。`ItemEffect=1`（使用時に srvmissile を発射）→ missile `imp spawn monsters`（`pSrvHitFunc 39` = 3.3 DataGuide「HitImpSpawnMonsters: そのエリアで許可されたモンスターを生成」）。全セル一致。プレイヤー所有の imp 生成ミサイルが 1.10 同様に働くかは実機依存。 | 中 | 実機で使用→周囲に出現するか |
| 2a | スキルアイコン | ✅済（ツリー）/ ✅完 | クラス別シート 7 枚 72〜74 フレーム@102px（最大 IconCel 70〜72）、汎用 157 フレーム（最大 156）。汎用は 32 アイコン削除・390 番号振替（到達不能のみ）。Warlock シートは非上書き（純正）。 | 低 | — |
| 2b | ツリー配置 | ⚠️ | 各クラス 36 枠（純正 30）＝Nez が 6 スキル/クラス追加。衝突 1: Druid p2/r5/c3 に Shock Wave と nez_skill494「Earthquake Stomp」（Nez 原本の重複）。 | 低 | Nez 原本どおり。表示崩れがあれば Earthquake Stomp を移動 |
| 2c | ツールチップ（descline 関数） | ❓（要優先確認） | Nez 行は 1.10 の記述関数番号（1:260 セル、5:299、2:143、10:125、3:117、9:98、11:89、63:142…）を使用。3.3 純正データが使う番号は {12,13,18,31,34,36,40,41,56,74〜79} のみで、DataGuide の表も 10 番号しか載せない。旧番号が D2R で実装されているかはデータからは判定不能。calc 式の識別子は全て 3.3 で有効（未知スキル参照 0）。文字列キーは 8,214 セル全て解決。 | **高**（外れなら Nez スキル 440 件のツールチップ本文が空／誤表示） | 実機で Nez スキル数件のツールチップ本文を確認。外れなら descline を 74/75/76 系へ機械変換 |
| 3a | 新モンスター 700 行 | ✅完 | monstats 1,404→1,451 行、Nez 行 700/700。Nez 行の差は NameStr 別名化 412、MonStatsEx 複製 22（§11.10）、Rogue 系 AI 6 行（§11.31）のみ。AI は全て公式名（Idle 143、MaggotEgg 128、Mephisto 25…、未解決 0）。MonType/MonProp/MonSound/MonStatsEx/spawn/minion 参照は未解決 0。 | 低 | — |
| 3b | 公式モンスターへの Nez 変更 | ⚠️ | 値変更は保持（差 0）。**Nez が消した 90 セルは 3.3 値が復活**（BIN 生値 0 で確認）: diablo `Drain` 100/50、ゴーレム 4 種の耐性（claygolem ResDm25/ResLi20/ResCo50、irongolem ResLi50/ResPo100、firegolem ResFi100、bloodgolem ResMa20）、wolfrider1-3 の TC 12 セル（Nez は無ドロップ）、andariel aip4・TCQuestCP、sk_archer6-8 hUndead、firebeast/iceglobe/poisonorb killable/switchai、camel/act2guard1 npc、trap-melee HP、zombie4 El1Dur、bonewall noAura、izual threat。 | 中 | 1b と同じ方針で「空欄も Nez 値」列を指定 |
| 3c | Nez の missiles ダメージ消去 | ⚠️ | 36 公式ミサイル 459 セル（EType/EMin/EMax/MinDamage 等）を Nez が 0 にし、ダメージをスキル側（bighead1→nez_skill710、油瓶→nez_skill704 等）へ移した設計。ビルドは 3.3 のミサイル側ダメージを復活＝二重計上。対象: bighead1-5（overseer1-5 使用）、shafire1-4、andarielspray/andypoisonbolt、投擲ポーション 6 種、unholybolt1、monbliz1-4、monsterlight、poisonball、diablight/diabfire/diabwall、mephisto、monbonespirit、highpriestlightning（council/baal）、impfireball、imp charged bolt、frozenorbbolt/nova `GetHit`、viper_bonespear `SrcDamage`。 | 中〜高（ボス・射撃系モンスターと投擲ポーションが設計より強い／属性が付く） | 同上（missiles の該当列を「空欄も Nez 値」に） |
| 3d | monlvl 451 行・Lv750 | ✅完／❓ | 451 行全て Nez 値（公式 0〜110 行も全て Nez が改変）。Nez モンスター Level(H) 最大 420（255 超 120 行）、Levels MonLvlEx(H) 最大 339（255 超 8 レベル）。BIN は u16 で欠損なし。**D2R が 110 超の monlvl 行と 99/255 超のレベルを扱うかは不明**（3.3 の 110 行目は特殊値 2100/6532/10000 の上限行）。 | 中 | 実機: Hell の Kagero で敵レベル表示と HP を確認 |
| 3e | monequip（ボス装備） | ❌（43 行） | 1.10 と同キーの 45 行は 3.3 値、**Nez がボスに与えた段階装備 43 行（Andariel/Duriel/Diablo/Baal/Blood Raven/Flying Scimitar、level 0/53/80/150/155/165/180）が落ちる**。Nez 追加 270 行は配備。 | 中 | A7: (monster, oninit, level) で整列せず、公式 45 行を Nez 45 行で置換 |
| 3f | monstats2・COF 整合 | ✅済 | 37 フラグ落とし（§11.12 の規則）、Nez 消去 40 フラグ（gorgon isSel/isAtt、firebeast corpseSel/revive、boneprison noOvly/shiftSel）は 3.3 値。 | 低 | — |
| 3g | HD 表示（別名） | ✅完 | monsters.json 1,455 件、Nez 700 行すべて別名あり。偏り: zealot1 132 体（旧 gorgon1 置換）、maggotegg1 128 体。Blow Up Doll→suicideminion1、Magic Vortex→druidbear、Black Hole→willowisp1、Monster Generator→sucker1。 | 低（見た目） | — |
| 4a | Levels（Nez 改変 129 レベル 3,784 セル） | ⚠️ | 3,722 セル保持。失われた 62 セル: `LEVELS_FIELD_FALLBACKS` 32（Lv1 の 8 番目出口 Vis7=39／Warp7=19＝**町→Moo Moo Farm 入口**、Lv8 の 15、Lv13/73/93 のサイズ）、Lv55 Gauntlet の MonUMin/Max・cmon/cpct 11（Nez は消去、3.3 が復活）、Act 5 の `rangedspawn` 19 レベル（Nez は 0、3.3 で 1 復活）。Kagero 1〜6（21→22→30→36→9→18）は Vis/Warp 連結・MonLvlEx・LevelType・lvlmaze（部屋数増）とも保持、入場文字列は合成済み。 | 中 | Lv1 Vis7/Warp7 と Lv8 は実機で再テストして fallback を外す。cleared 列は 1b 方針 |
| 4b | lvlprest／lvltypes／lvlmaze／lvlsub | ✅完 | Nez 変更 70/6/66/0 行、全て配備（Def 1090/1091→1092/1093 のみ振替）。Act 1 荒野の縁プリセット 55 件 `Populate=1`、Crypt/Cave の部屋数 2〜4 倍、Def 107 CaveRoom6、Def 353 Harem1、Def 480 Serpent1 19×28。 | — | — |
| 4c | Nez 同梱 DS1（Pit 2／Gauntlet／Prize Room） | ❌ | 13 件残存・53 件削除は妥当。**残った DS1 のモンスタープリセットは Nez の monpreset 索引を参照するが、ビルダーは Nez が Act 1〜3 に挿入した monpreset 56 行を捨てている**（act1 47/62、act2 59/90、act3 39/49）。CaveRoom6.ds1（Pit 2）33 体中 6 体（索引 47〜53: Fiona Sureshot、Larry/Curley/Moe、nez_mon814/815）、gauntlet.ds1／gauntlet2.ds1 418 体（索引 60〜80、20 種すべて Nez）、gauntletpz.ds1 35 体（索引 81〜88、Leviathan/Belial 含む）が**空索引**。さらに D2R が MOD 同梱 DS1 を読むか自体が未検証（§11.29）。 | **高**（Gauntlet は無人、Pit 2 のボス不在、最悪は範囲外索引） | monpreset を act ごとに「公式順序＋Nez 挿入行」で再構成（Nez 順序を維持）。D2R が同梱 DS1 を読むかの実機実験（Pit 2 入場）を先行 |
| 4d | Nez 新規 superunique 19 体 | ❌（17 体） | superuniques 19 行は配備（Class/hcIdx 66〜84、Name 別名）。配置経路は monpreset のみで、Act 1〜3 の 15 体は 4c で消失、Act 5 の Lazarus/Ariel は索引 66/73→123/130 にずれ（Act 5 に Nez の monpreset 75 行が丸ごと重複追記、計 132 行）。Colenzo(68)/Balafus(69) は Nez 原本でも未配置。 | 高 | 4c と同じ |
| 4e | Harem（Lv50）／Serpent1（Lv61）／Duriel（Lv73） | ❌／⚠️／⚠️ | Harem: lvlprest 353 が `Harem1.ds1` を参照するが Nez MPQ にも D2R にも無い（B5 既知）→ 進入不能見込み。Serpent1: Nez 行 19×28 を配備し DS1 も同梱、しかし D2R は同名の自前 16×16 を読む（§11.29 の機構）→ Claw Viper Temple 2 で Halt の恐れ。Duriel: Nez 249×249 の再設計は fallback で消失（DS1 も削除）。 | 高（Act 2 進行） | Harem: Harem2 へ戻すか DS1 を用意。Serpent1: Def 480 を公式値へ（fallback 追加）。 |
| 4f | Monster Generator 系 | ⚠️ | nez_mon908-913「Monster Generator」= suckernest 型の固定トラップ（AI GargoyleTrap、Skill1=nez_skill637 Monster Gate を seq_summonerskill で連射）。データは完全だが配置は monpreset のみ（912 が Act 4 索引 28、913 が Act 5）で、参照元 DS1 は削除済み→事実上未配置。Blow Up Doll(868)は Kagero 4/5/6 に、Magic Vortex(869)/Black Hole(870)は Lv127 に mon 列で配置＝到達可。 | 中 | 4c の再構成後に再評価 |
| 5a | difficultylevels | ✅完 | ResistPenalty −10/−125/−250、DeathExpPenalty 0/0/0、MonsterSkillBonus 1/8/15、Unique/Champion 95-225/95-165、Gamble 5 列すべて Nez 値。3.3 新列は純正値（Mercenary/PrimeEvil/Pet %、ResistFloor −100）。**Nez の `HireableBossDamagePercent=100` は 3.3 の `MercenaryDamagePercentVSBoss`（50/35/25）へ写像されず消失。** | 低 | 列別名を追加 |
| 5b | experience／charstats | ✅完／❓ | 752 行・MaxLvl 750（Warlock も複製）、単調増加、最大 3.29e9 < u32。charstats: ManaRegen 200、Walk/Run 8-9/13-14、RunDrain 70-90、StatPerLevel 6、BlockFactor 7-15、初期 box/mdsd(→0y5) 全て保持。**D2R のキャラレベル上限（セーブヘッダは 1 バイト＝255）は未確認。** | 中 | 実機で Lv100 到達テスト（`check_level_750` は行数のみ保証） |
| 6 | 傭兵 | ✅完 | Nez 変更 120 行（Skill1〜6 に nez_skill737/670-673/510-542 等、Gold 48、Exp/Lvl 60-64、Resist→Resist* 4 列に展開）を全て保持。Version 0/100 の 2 行組も両方 Nez 値。HireDesc は 3.3 キー（同義）。Nez の傭兵行追加は無し。 | 低 | 実機で Rogue 傭兵のスキル表示 |
| 7 | 文字列 | ✅完（配備）／⚠️（再ビルド） | skilldesc 8,214・levels 411・monstats 1,392・superuniques 85・charstats/pettype/shrines/itemstatcost の全キーが配備 JSON で解決（欠落 0）。Kagero 入場 17 件は合成済み。**検証器 FAIL 15 件の原因: `tools/mod-strings.json`（09-06 08:25 更新）が再び二重エンコード `Ã¿c`（C3 83 C2 BF）に戻っている**。配備済みビルドは正しい `ÿc` だが、次回ビルドで退行する。 | 中 | `tbl2json.py` にデコード修正を組み込むか、mod-strings.json を再修復 |

---

## 2. 前任の結論と食い違う／補足する所見（重大度順）

| # | 所見 | 前任の記述 | 本監査 |
|---|---|---|---|
| B1 | **Nez 同梱 DS1 のプリセット索引が空を指す**（判定表 4c/4d/4f） | 前回監査 §3.2-1「monpreset の act1〜4 挿入行は捨てられている。Nez の DS1 を使わない現方針では無害」 | Pit 2（CaveRoom6.ds1）・Gauntlet（gauntlet/gauntlet2/gauntletpz.ds1）は Nez DS1 を使う設計で残しており、無害ではない。Gauntlet 418 体・Prize Room 35 体・Pit 2 の 6 体（superunique 4）・Nez 新規 superunique 17 体が出現しない |
| B2 | **monprop の (N)/(H) パラメータ未変換**（1e） | §11.34「`apar`/`pparam`/`fparam` も名前化」 | `par1-6 (N)/(H)` 499 セルが Nez 行番号のまま。Normal のみ正しい |
| B3 | **「Nez が消した値」の一括喪失**（1b/3b/3c/4a） | §11.34 S6 は「Nez==1.10 → 3.3 値」のみを逸脱として記録 | 「Nez≠1.10 かつ Nez=空欄」の 1,186 セル（skills 448、missiles 459、monstats 90、monseq 97、monstats2 40、levels 30、states 10、pettype 6、skilldesc 6）は `project_row` が空欄を上書きしないため 3.3 値が通る。前提スキル全廃・ミサイル二重ダメージ・ボス耐性復活はこの機構による |
| B4 | levels の BIN 差 | §11.34「BIN との差はレベル 8（意図的）の 3 セルだけ」 | mon 列に限れば正しい。全列では 62 セル（fallback 32、Lv55 の 11、rangedspawn 19）が Nez と異なる |
| B5 | monequip | build-report「full Nez overlay kept」 | 実際は公式 45 行が 3.3 値で残り、Nez のボス装備 43 行が落ちている（A7 未着手と整合） |
| B6 | reanimate（アイテム側、監査 A へ申し送り） | §11.34 で数値パラメータを名前化 | `property_param_kinds()` は func 24 を一律「states」と判定するため、`reanimate` の monstats 番号 45 セルが状態名（resistlight/runeword/…）に化け、255 以上の 46 セルは未振り直し（例 Lady Lazarus 790=nez_mon790 Lilith → 3.3 では nez_mon743） |
| B7 | descline 関数 | 再導入計画 A3「ツールチップは反映確認済み」 | 確認済みなのはアイコン。3.3 純正データは旧番号 1〜11/19/63 等を一切使っておらず、Nez 行の本文行が出るかは未確認（判定表 2c） |
| B8 | 検証器の現状 | §11.34「検証 PASS」 | 現時点の `verify_d2r33_build.py` は **FAIL**（文字列 15 件、原因は mod-strings.json の退行。配備ビルド自体は正常） |

---

## 3. 各要素の詳細

### 3.1 スキルシステム拡張（`s1_funcs.py`, `s2_diff.py`, `s2b_raw.py`, `s3_skillids.py`, `s3b_params.py`, `s5_trace.py`, `s5b_funcs.py`）

**3.1.1 行数と Nez 行の忠実度**: skills.txt は Nez 復号 897 行（公式 357＋Nez 540）、3.3 純正 429、ビルド 969（＝429＋540）。skilldesc 661→703（263＋440）、missiles 945→1,003（742＋261）、states 255→303（232＋71）、pettype 61→63（22＋41）、overlay 320→361（334＋27）。Nez 追加行の全セルをビルドと突合した差:

| 表 | Nez 行の差セル | 内容 |
|---|---:|---|
| skills | 6 | itypea1 `nez_type165/169/185`→`mhel/hwtr/crpm`（§11.5 の解決）、srvoverlay `nez_ovl313`→`handofgod`（A6）、nez_skill675 aurastat1 `unused186`→空（§11.20 の設計変更） |
| skilldesc | 369 | IconCel の汎用シート圧縮（§11.23、設計どおり）。文字列キーは別名化のみ |
| missiles | 22 | CelFile 19（A5 純正化）、ProgOverlay 3（A6） |
| states | 25 | overlay1/2・castoverlay の純正化（A6） |
| overlay | 27 | Filename 純正化（A6） |

3.3 に無い列で Nez 行が値を持つもの: skills `general`（nez_skill367 のみ）、missiles `LevRange` 8 行・`Qty` 16 行・`SpecialSetup` 3 行、skilldesc `str mana` 440 行（3.3 はマナ表示を内蔵）・`ListPool` 2 行。いずれも 1.10 でも実効性の薄い列で、影響は限定的。

**3.1.2 公式スキルへの Nez 変更**（Zeal／Fury 等）: Nez は公式 357 スキル中 263 に値変更 3,012 セル（Twister/Tornado 各 40、Blade Fury 39、War Cry 34、Meteor 31…）。ビルドは別名解決後で差 0。代表例（Nez 値＝ビルド値）: Zeal reqlevel 12→18、maxlvl 20→99、mana 2→6＋lvlmana 6、Param2 100→25、Param6 5→13、`skpoints=max(1,min(8-stat('nez_stat383'.accr),blvl/7+3-…))`（可変スキルポイント）。Fury reqlevel 30→45、mana 4→7、cost mult 896→112。Whirlwind reqlevel 45、Param3 2。Corpse Explosion aurarangecalc に `stat('energy'.accr)/80` 加算、delay 20。Blessed Hammer EDmgSymPerCalc に `nez_skill618`・`energy`・`passive_mag_mastery` 加算。

**失われたもの（Nez が消した 448 セル、323 スキル）**: BIN 生値で確認（`s2b_raw.log`）。`reqskill1` 146 セル＋`reqskill2` 25 セル（1.10 で前提を持つ公式スキル 146 の全て。Nez BIN の reqskill1〜3 は 897 行すべて 65535）→ ビルドは 3.3 の前提（Zeal←Sacrifice、Fury←Rabies、Whirlwind←Leap Attack/Concentrate…）を復活。Fury `interrupt` 1→0、Twister `Param1` 3→0、AndrialSpray `HitShift` 8→0、Frozen Armor `aitype` 1→0。`range` 270 は「none」と空欄の表記差で無害。

**3.1.3 3.3 値への置換（strip_legacy）でゲーム値が変わった公式スキル**（Nez==1.10 のセル、設計上の逸脱）: skills 2,385 セル中、コメント列を除くゲーム値の主なもの — Param1 38／Param8 33／Param2 30／Param3 25／calc1 21／Param7 17／Param5 15／calc2 15／leftskill 14／LevToHit 14／aitype 13／EMin・EMinLev1-5 各 13〜15／mana・manashift（Exploding/Immolation/Freezing Arrow の mana 10→20、12→24、18→36）／delay（Immolation Arrow 25→15、Hydra 50→空、FoH 25→10）／SrcDam（Strafe 96→128、Blade Sentinel 48→96、Blade Shield 32→96）／aurastat（Thorns・Iron Golem `thorns_percent`→`item_attackertakesdamage`、Impale に velocitypercent/attackrate/other_animrate 追加）／passivestat（Valkyrie/Revive/Hydra/Raise Skeleton の immunity pierce 追加、Sanctuary の undead 系）／srvstfunc（Double Swing 68・Frenzy 67）／srvdofunc（monfrenzy/bloodlordfrenzy 109→9）／cltstfunc（Impale 55、baal corpse explode 82→空）。skilldesc は 3,549 セル（descline/desccalc/desctext：3.3 の新ツールチップ）。これらは「Nez が触らなかったスキルは 3.3 のバランス・表示」を意味する。

**3.1.4 関数番号**（`s1_funcs.log`）: 1.10 純正 TXT と 3.3 純正 TXT を同名行で照合し、差があった行を列挙した。skills `srvstfunc` 4 行、`srvdofunc` 2、`cltstfunc` 6、`cltdofunc` 2、`ItemEffect` 10、`aitype` 13、`restrict` 3（全て Blizzard の個別調整、番号体系の変更ではない）。missiles `pSrvHitFunc` 1、`pSrvDmgFunc` 2、`pCltDoFunc` 2（corpseexplosion 11→69、vine beast death 11→70 は 3.3 が新関数を割り当てたもの）、`pCltHitFunc` 4（空欄化）。states `setfunc/remfunc` は skilldelay の 1 行のみ（§11.7 で対処済み）。skilldesc `descdam` 7、`descatt` 4。objects 4 列は差 0〜3。Nez 行が使う番号は全列で 1.10 純正が使う番号の部分集合（srvdofunc 上位: 119 DruCreateTotem ×148、22 ×23、19 ×16、28 ×15、66 ×15、30 ×15、8 ×13、65 ×11、144 SorDoHydra ×9、31 NecDoRaiseSkeleton ×8…）で、3.3 DataGuide の同番号名と 1.10 の使用スキルが一致。例外は `srvprgfunc1=36`／`cltprgfunc1=10`（1.10 では隣の列で使用、有効）と、`pCltHitFunc=20`（3.3 表に名前無しで存在、Nez 1 行）、そして **64948/64952**（1.10 TXT の `*12`/`*16` がコンパイルされた値。1.10 純正行 royalstrikechainlightning にもあったので原作と同じ挙動だが、3.3 は空欄にしている。Royal Strike と nez_skill618 の srvmissileb/cltmissileb が該当）。

**3.1.5 数値スキル ID（`s3_skillids.log`, `s3b_params.log`）**: layout.json の ref 型列は復号で全て名前化され、ビルドの直接参照列に数値は 0。properties の func 別（3.3 表）: 9/11/19/22 系がスキル番号、12 が範囲、24 は「param をそのまま使う」（`reanimate`＝monstats 番号、`state`＝states 番号）。ビルドの param 系セルを全走査した結果:

| 表.列 | 問題 | 件数 |
|---|---|---:|
| monprop `par1-6 (N)`／`(H)` | Nez 行番号のまま（スキル 187+188、状態 62+62） | 499 |
| uniqueitems/setitems `par` の `reanimate` | 状態名に誤変換 45、未振り直し 46（監査 A 領域） | 91 |
| magicsuffix/uniqueitems 公式 3.3 行の数値 | 3.3 自身の番号で正しい（誤検知） | 9 |

monprop の base 列は 173（スキル）＋62（状態）が名前化されており、(N)/(H) だけが `related_code_column()` の正規表現（`par(\d+)` 完全一致・`param` 部分一致）に掛からない。影響する monprop 201 件を 252 モンスターが参照し、うち 136 体が levels に配置（arach1-5、batdemon1-5、blunderbore1-4、bonefetish1-4、corruptrogue1-5、baalhighpriest…）。Nightmare 以降で例えば nez_mprop21 の state 184（nez_state184）は 3.3 の 184 = `uberminion`、nez_mprop65 の aura 437（nez_skill437）は `nez_skill365` になる。

**3.1.6 Corpse Mine／Monster Gate**（`s5_trace.log`, `s5b_funcs.log`）: 判定表 1f/1g のとおり。Corpse Mine の爆発側 nez_skill752 は srvdofunc 125・srvmissile/cltmissile nez_mis926・anim SQ・monanim S2 で、summon 先 nez_mon1011 の monstats2（wakeofdestruction）は DT/NU/S1/S2/DD を保持（S2 COF は純正 e9 トークンにある）。Monster Gate 側は `imp spawn monsters`（pSrvHitFunc 39、ResultFlags 4、Range 12、ExpArrowExplode）で全列一致。

### 3.2 スキルアイコン・表示（`s4_skilldesc.log`）

- シート実測（`.sprite` ヘッダ）: Am/Ne/Pa/Ba/Dr/As 72 フレーム、So 74、幅 7,488〜7,696px、高さ 102px。汎用 `SubMenu/Skillicon.sprite` 157 フレーム 16,328px（上限 16,384）。各クラスの最大 IconCel（70/72/70/70/70/68/70、汎用 156）はフレーム数未満。Warlock は非上書き。lowend 版も存在。
- 汎用シートの圧縮: 32 アイコン削除・390 番号振替（build-report）。IconCel 37 を 125 スキル（nez_skill761〜 等の Nez 元値 131 のモンスター用スキル群）が共有するのは Nez 原本の共有アイコンで、削除の副作用ではない。
- descline: Nez 440 行が使う番号と件数は §1 2c。3.3 純正 263 行の使用番号は 12(2)/13(23)/18(33)/31(3)/34(5)/36(386)/40(138)/41(1)/56(4)/74(391)/75(135)/76(295)/77(6)/78(1)/79(4)。DataGuide の `descline#` 表は 13/31/34/36/40/56/74〜77 の 10 件のみで、純正が使う 12/18/41/78/79 すら載っていない＝表は不完全で「旧番号が消された」証拠にはならない。判定不能として実機確認を最優先に置く。
- calc: Nez 行だけが使う識別子 29 種は全て `stat('…'.accr)` のステータス名（energy 312、nez_stat359 173、nez_stat383 51、nez_stat388 51、strength 25…）と `skill('…')`/`sklvl('…')` のスキル名で、未知スキル参照 0、skillcalc 未定義コード 0。
- 文字列: `str name/short/long/alt`・`desctext*`・`dsc2/3text*` 8,214 セル全て配備 JSON か 3.3 純正で解決。

### 3.3 モンスター（`s2_diff.log`, `s2b_raw.log`, `s2c_missiles_cleared.log`, `s8a_monequip.log`, `s8b_misc.log`）

- **保持を確認**: Nez 700 行の Level/HP/AC/Exp/ダメージ/AR/速度/耐性/TC/Skill1-8/MonProp/MonType/minion/spawn は全セル一致。範囲: Level 1〜160、Level(N) 〜260、Level(H) 〜420、HP 〜8,500、AC 〜800、A1MaxD 〜800、A1TH 〜650、Exp 〜3,200。monlvl は Nez が公式 0〜110 行も全て改変（例 L99 HP(H) 5844→5313、DM(H) 111→154、XP(N/H) 46814/70221→38303/57454）、111〜450 行追加、ビルド完全一致。
- **失われた Nez 消去 90 セル**（判定表 3b）と **missiles 459 セル**（3c）: 生値で 0 を確認（`s2b_raw.log`）。missiles の一覧と使用者は `s2c_missiles_cleared.log`。
- monequip: Nez 315 行（公式領域 45 を全面書換＋270 追加）。ビルド 315 行＝公式 45（3.3 値）＋Nez 270。Nez の (monster, oninit, level, loc, mod) キー 43 件がビルドに無い（andariel ×3、baalcrab ×3、bloodraven ×2、diablo ×3、duriel ×3、flyingscimitar…）。
- monpreset: 3.3 は 1.10 に `horse`（act 5 索引 56）を 1 行追加。Nez は act1 に 15、act2 に 31、act3 に 10、act4 に 1、act5 に 19 行を追加（各 act の末尾に挿入、公式部分の順序は同一）。ビルドは act1〜4 が 3.3 順序（act4 のみ Nez 行 nez_mon912 が末尾に付く）、act5 が 57＋Nez の act5 リスト 75 行の再追記＝132 行。
- Rogue 系 6 行の AI 差替え（GoodNpcRanged→CorruptArcher、aidel/aip1-5/aip8 も cr_archer1 値）は §11.31 の意図的変更。
- 囮アンカーの残滓（前回監査 S1〜S4、§11.34 で修正）は再発なし: 公式行で Nez が値を変えたセルは monstats/skills/missiles/states/levels（mon 列）/superuniques（Baal 第 5 波 Lilith を含む）とも別名解決後の差 0。索引 0 参照の空欄出力は skeleton1 BaseId/MonStatsEx（10 セル）と Bonebreak Class（1）に残るが、いずれも 3.3 値と同じ実体なので実害なし。
- hcIdx 重複 47 は `*hcIdx`（コメント列）で実害なし。MonSound `horse`/`pig` 未解決は 3.3 純正由来。

### 3.4 マップ・Monster Generator（`s6_levels.log`, `s6b_monpreset.log`）

- Nez の levels 改変は 129/132 レベル・3,784 セル（MonLvl2Ex/MonLvl3Ex 127、MonDen 126、MonUMin/Max 119〜123、NumMon 90、mon/nmon/umon 枠多数）。失われた 62 セルの内訳は判定表 4a。Kagero: Lv21(Kagero 1, LevelType 4 crypt)→22(Kagero 2, 4)→30(Kagero 3, 8 jail)→36(Kagero 4, 10 catacombs)→9(Kagero 5, 3 cave)→18(Kagero 6, 4 crypt)。入口は Lv17 Burial Grounds Vis0→21。全て DrlgType 1（迷路）で D2R 自前の DS1 を使うため生成は成立見込み。MonLvlEx 48/118/255 〜 55/145/311。lvlmaze Rooms は Nez 値（Crypt 1 A 26/34/40 等）。Tower Cellar は Lv23〜25 へ移動（25 は 30×30 プリセット）。
- Nez 同梱 DS1 66 件のうち残存 13 件: `act1/Caves/CaveRoom6.ds1`（Pit 2、Def 107、129×77、モンスタープリセット 33、オブジェクト 135）、`ACT2/Tomb/gauntlet.ds1`／`gauntlet2.ds1`（Def 1092、201×201、各 418／81）、`gauntletpz.ds1`（Def 1093、33×48、35／7）、`serpent1.ds1`（Def 480、20×29、1／—）、`poolroom07/08.ds1`・`xicetemp.ds1`（Act 5、モンスター 0）、DT1 5 件。DS1 のモンスタープリセット参照と monpreset の対応は `s6b_monpreset.log`（Nez 順序では全て解決、ビルド順序では act1 索引 47〜53・act2 索引 60〜88 が None）。
- 3.3 の `objects.txt` は Nez と行数一致（573、Expansion 行除く）。Nez の objects 変更は行 0 の Token（NU0→NU）のみで、Monster Generator はオブジェクトではなくモンスター（3.4 判定表 4f）。shrines/objgroup は Nez 変更なし。
- Harem: Nez は lvlprest 353 の File1 を Harem2.ds1→Harem1.ds1 に変え Lv50 を 16×32・SaveMonsters=1 にしたが、Harem1.ds1 は Nez MPQ に含まれず D2R にも無い。

### 3.5 難易度・経験値・キャラ初期値（`s8b_misc.log`）

判定表 5a/5b の値を全て 1.10／Nez／3.3／ビルドの四者で確認。3.3 新列（ResistPenaltyNonExpansion 0/−20/−50、PlayerDamagePercentVS* 17/100/100、Mercenary* 17/25/50-35-25、PrimeEvil* 100/200/400、Pet 17、MonsterFireEnchantExplosionDamagePercent 75/50/13、ResistFloor −100）は純正値のまま。`MonsterSkillBonus` 1/8/15 は Nez 値で、3.3 の Warlock 系新スキルにも掛かる。charstats の 3.3 新列（SkillsPerLevel、LightRadius、MinimumCastingDelay、HealthPotionPercent 等）は純正。experience の ExpRatio は Nez 値（L98/99 で 784、L200 で 256、L500 で 4、L749/750 で 1）。

### 3.6 傭兵（`s8b_misc.log`, `s8c_hire.py`）

Nez の hireling 120 行は 1.10 と同キー（Version 0/100 の組）で、Skill1 78 行・Skill2〜6 60〜66 行・Level/LvlPerLvl・Gold 120・Exp/Lvl 120・Resist 30 行等を変更。ビルド 135 行（3.3 の +15 行は純正）で、Nez 行の値は全て保持（当初の差は Version 0/100 の同キー 2 行を私の突合が取り違えたもの）。Act 1 Rogue は Skill1 `nez_skill737`（全 24 行）、Ice 型は Skill2 `nez_skill670`（NM 以降）等。`Resist`/`Resist/Lvl` は `ResistFire/Cold/Lightning/Poison(/Lvl)` に展開。

### 3.7 文字列（`s7_strings.log`）

配備 JSON は 16,131 キー（公式 12,119＋Nez 別名 4,012）。表別の未解決は hireling `Hireling`（105、3.3 純正も同じ表示名列）、objects `Name`（17、純正）、uniqueitems/sets/automagic/gems/runes/itemtypes（純正でも未ローカライズの区分名・原名）のみで、B 担当の表（skills/skilldesc/levels/monstats/superuniques/pettype/charstats/shrines/itemstatcost）は欠落 0。Levels の LevelName/LevelWarp は別名（z3y4〜z3y9、z95m〜z95r、z8zz/z900、z971/z972）経由で「Kagero Level 1〜6」「The Gauntlet」等に解決、LevelEntry A1L41〜46/A2L42/43 は「Entering Kagero Level n」等を合成。検証器 FAIL の 15 キー（z17e/z2ed/z2n9〜z2nj/z8u3/z9d5）は配備 JSON 側が `\xc3\xbfc`（正）で、`tools/mod-strings.json` 側が `\xc3\x83\xc2\xbfc`（二重）に戻っているための不一致。

---

## 4. D2R 側の枠・仕様差で問題になり得る一覧

| # | 事項 | 現状の扱い | 影響 |
|---|---|---|---|
| D1 | **MOD 同梱のレガシー DS1** — D2R が自前で同名を持つ場合は自前を読む（§11.29 で実証）。自前に無いファイル（CaveRoom6、gauntlet*、Harem1）を読むかは未実証 | Pit 2／Gauntlet／Prize Room／Harem が依存 | 読まなければ 4 レベルが生成不能。読んでも monpreset 索引の不整合（B1） |
| D2 | **monpreset は act 内の行順が索引** | ビルダーは公式順序＋末尾追加 | Nez DS1 の索引と不一致（B1） |
| D3 | **skilldesc descline の旧関数番号** — 3.3 純正は未使用、DataGuide 未記載 | Nez 行は旧番号のまま | 実装が残っていなければ Nez スキルの本文行が消える |
| D4 | **monlvl の行数・レベル上限** — 3.3 は 0〜110（110 行目は上限用の特殊値） | Nez 451 行を配備、モンスター Lv 最大 420 | 110 超を読まなければ Hell の Nez 領域が頭打ち／読み越し |
| D5 | **キャラレベル上限** — MaxLvl 750 だがセーブヘッダのレベルは 1 バイト | `check_level_750` は行数のみ検査 | 99 または 255 で停止・破損の可能性 |
| D6 | 関数番号の範囲外値 64948/64952 | 3 ミサイルに残存 | 着弾時の未定義動作（1.10 も同値だった） |
| D7 | 3.3 の列名変更: `delay`→`localdelay`（対応済）、`HireableBossDamagePercent`→`MercenaryDamagePercentVSBoss`（未対応）、hireling `Resist`→4 列（対応済）、levels `EntryFile`→`LevelEntry`（対応済） | — | 傭兵の対ボスダメージが 50/35/25%（Nez は 100%） |
| D8 | 3.3 が捨てた列: skills `checkfunc/nocostinstate/general/passiveevent*/auratgtevent*`、skilldesc `str mana/ListPool`、missiles `LevRange/Qty/SpecialSetup`、states `immed/blue`、monstats2 `Heart/BodyPart`、difficultylevels `UberCodeOdds*/UltraCodeOdds*` | 落としている | Nez 行での使用は general 1・LevRange 8・Qty 16・SpecialSetup 3・str mana 440 のみ。実効影響は小 |
| D9 | 3.3 の追加列が Nez バランスに掛かるもの: `MonsterSkillBonus`（Nez 1/8/15 が Warlock 相手にも）、`PlayerHitReactBuffer*`、`PrimeEvilDamagePercentVSPet 400`、`MercenaryMaxStunLength 13` | 純正値 | Nez 設計外の補正（ペットが Prime Evil から 4 倍被弾等） |
| D10 | 3.3 の追加スキル 72 行（Warlock）と Nez の O スキル付与 | 番号は §11.34 で振り直し済み | Nez の「全スキル可変ポイント・前提無し」設計は Warlock 30 スキルに及ばない |
| D11 | Nez が公式 skilldesc の座標を変えずに Nez スキルを同座標へ置いた（Druid p2/r5/c3） | そのまま | 表示重なり（Nez 原本由来） |
| D12 | animdata／COF 先読み規則（§11.12）・HD 別名（§11.32）は既対処 | — | Nez 700 行の別名は全件あり |

---

## 5. 実機で確認すべき項目（優先順）

1. **Pit Level 2（Lv16）へ入る** — 入れるか（D2R が同梱 CaveRoom6.ds1 を読むか）、モンスターが出るか（プリセット 33 体のうち 27 体は 1.10 同索引で出る想定、Fiona Sureshot／Larry・Curley・Moe は出ない想定）。Halt すれば D1 が否定され Gauntlet も同じ。
2. **Nez スキルのツールチップ本文** — 例: Warlock 以外の Nez クラススキル（各クラスの追加 6 スキル）と O スキル 1 件を開き、本文行（ダメージ／マナ／レベル別行）が表示されるか。空なら descline 旧番号が未実装（D3）。
3. **Nightmare でのモンスター補助能力** — arach／batdemon／corruptrogue 系（monprop の (N) 列が未変換）が Normal と違うオーラ・状態を出していないか。Normal で正常なら B2 の修正後に再確認で足りる。
4. **前提スキル** — 任意のクラスで Zeal／Fury／Whirlwind を前提無しで取れるか（現状は取れない＝1b の喪失を確認する）。
5. **Claw Viper Temple Level 2（Lv61）** — Serpent1 プリセットで Halt しないか（D1／4e）。
6. **Harem Level 1（Lv50）** — 進入できるか（4e、既知 B5）。
7. **Kagero 1〜6 の連結** — Burial Grounds→Kagero 1→…→Kagero 6 の階段と入場文字列、Blow Up Doll の出現（Kagero 4/5/6）、Hell での敵レベル表示（255 超、D4）。
8. **Corpse Mine／Monster Gate** — アイテム取得後に死体設置・爆発（物理＋火）、Gate 使用で周辺モンスターが湧くか。
9. **ボス** — Andariel／Duriel の被ダメージ感（missiles 二重計上 3c）と装備ドロップ（monequip 喪失 3e）、Diablo のライフドレイン（Nez は 0）。
10. **投擲ポーション**（油瓶〜窒息ガス）— ダメージ表示が Nez 設計（スキル側）と 3.3 ミサイル側の合算になっていないか。
11. **Lv100 到達**（D5） — テストキャラで経験値を盛り 99→100 を越えるか、セーブ再読込で保持されるか。
12. **傭兵** — Rogue 傭兵のスキル（nez_skill737＋Fire/Cold Arrow）表示と成長。
13. **Baal 第 5 波 Lilith**（§11.34 の修正の確認、本監査では superuniques 61〜65 が BIN どおりであることをデータで確認済み）。

---

## 付録: 再現手順と成果物（すべて `build/audit2/B/`、`PYTHONIOENCODING=utf-8 python <script>` で再実行可。`common.py` が `tools/build_d2r33.py` を import する）

| スクリプト | 内容 | 出力 |
|---|---|---|
| `s1_funcs.py` | 関数番号列の 1.10↔3.3 対応、Nez 行の使用番号、Nez 変更の保持 | `s1_funcs.log`, `s1_funcs.tsv` |
| `s2_diff.py` | 32 表の復号→ビルド全セル突合（nez-row／off-changed／off-cleared／off-other／off-strip、別名解決付き） | `s2_diff.log`, `s2_diff_summary.tsv`, `s2_diff_cells.tsv` |
| `s2b_raw.py` | 消去セルの BIN 生値確認 | `s2b_raw.log` |
| （インライン） | Nez がダメージを消した公式ミサイル 36 件と使用者 | `s2c_missiles_cleared.log` |
| `s3_skillids.py`, `s3b_params.py` | 数値スキル／モンスター／状態番号の全走査と分類 | `s3_skillids.log`, `s3b_params.log`, `s3_prep_properties_funcs.txt` |
| `s4_skilldesc.py` | アイコンシート実測、到達性、calc 識別子、ツリー衝突、文字列 | `s4_skilldesc.log` |
| `s5_trace.py`, `s5b_funcs.py` | Corpse Mine／Monster Gate／Generator 系の追跡、関数の意味 | `s5_trace.log`, `s5b_funcs.log` |
| `s6_levels.py`, `s6b_monpreset.py` | levels_merged 基準のレベル別差分、Kagero 連結、lvlprest/lvltypes/lvlmaze、DS1 解析と monpreset 索引 | `s6_levels.log`, `s6b_monpreset.log` |
| `s7_strings.py` | 文字列キー解決、検証器 FAIL の原因 | `s7_strings.log` |
| （インライン）, `s8b_misc.py`, `s8c_hire.py` | monequip 集合比較、難易度／charstats／experience／monlvl／AI／傭兵／Zeal・Fury | `s8a_monequip.log`, `s8b_misc.log` |
| `s9_dropped_cols.py` | 3.3 に無い列の Nez 使用状況 | 標準出力 |
| — | 検証器の現状 | `verify_run.log` |
