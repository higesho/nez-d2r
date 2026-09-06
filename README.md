日本語 | [English](README.en.md)

# Nezeramontias → Diablo II: Resurrected 移植

Diablo II 1.10 用の日本語 MOD **Nezeramontias (Nez) 1.09** を、
Diablo II: Resurrected 3.3.93787 へ移植するプロジェクトです。

D2R は公式に MOD 機構（`mods/` フォルダと `-mod` 起動オプション）を備えており、
本リポジトリはその仕組みに沿ったビルドを生成します。

## 現状

主要なゲームプレイは実機で動作します。移植の過程で判明した D2R 側の挙動と
その対処は `docs/` に記録してあります。

**オリジナルの Nez から何が変わっているか、D2R の制限で何ができないかは
[docs/PORTING_NOTES.md](docs/PORTING_NOTES.md) にまとめてあります。**
オリジナルと挙動が違うと感じたら、まずそちらを確認してください。

実機で検証中・未対応の項目:

- Elixir / Book of Learning / Bag of Experience（`pSpell 3` の stat 制限）
- Nez 追加スキルのツールチップ本文（descline 番号の付け替え）
- Pit Level 2 への進入（同梱 DS1 を D2R が読むか）
- Horadric Cube が 3×4 固定のため、Nez の 48 レシピが不能
- `Harem1.ds1` 欠落

## 導入

[Releases](../../releases) から zip を取得してください。

1. zip を展開する
2. 出てきた `nez` フォルダごと、D2R インストール先の `mods` フォルダへコピーする
   （`mods` が無ければ作る）

   ```
   ...\Diablo II Resurrected\mods\nez\nez.mpq\data\...
   ```

   この階層になっていれば正しい配置です。

3. Steam ライブラリで D2R を右クリック → プロパティ → 起動オプションに
   `-mod nez -txt` を設定して起動

   ショートカットから直接叩く場合:

   ```
   steam.exe -applaunch 2536520 -mod nez -txt
   ```

セーブは MOD 専用領域（`savepath: nez/`）を使うため、通常のキャラとは分離されます。
元に戻したいときは `mods\nez` を削除してください。

## 自分でビルドする

原本の `nez109.mpq` と D2R 3.3.93787 のインストールが手元に必要です。
どちらも本リポジトリには含まれません。

### リポジトリの構成

| パス | 内容 |
|---|---|
| `extracted/redecoded/` | **移植の一次データ。** Nez のコンパイル済み BIN から再復号した 86 表・37,335 レコード（`<table>.txt` と列定義 `<table>.layout.json`） |
| `tools/` | 復号器・ビルダー・静的検証器・クラッシュ解析 |
| `hd_overrides/` | D2R 側の定義を上書きするための自作データ |
| `dist_docs/` | 配布 zip に同梱する説明書き（日本語・英語） |
| `docs/` | 移植の技術記録と監査 |

`extracted/redecoded/` があるので、`nez109.mpq` を持っていなくても移植内容の
確認と差分の追跡ができます。ただし**ビルドには絵素材が要る**ため、
`nez109.mpq`（`extracted/data/global/` へ展開）は別途必要です。

### D2R から回収するデータ

Blizzard の著作物は本リポジトリに含めていません。**自分の D2R インストールから
自分で取り出してください。** 取り出し先は以下の 2 箇所です。

| 置き場所 | CASC 内の取得元 | 概算 | 用途 |
|---|---|---|---|
| `vanilla/D2R-3.3.93787/data/data/` | `data/data/global/excel/` 一式 | 43MB | 三方向マージの土台になる公式 txt |
| `d2r_data/data/data/hd/` | `data/hd/items/`, `data/hd/global/ui/Items/` | 4.8GB（`hd/character/` 込み） | HD アイテム定義・モデル名の照合 |

#### 回収方法

1. [CascView](http://www.zezula.net/en/casc/main.html) を入手する（再配布不可のため
   各自でダウンロードしてください）
2. CascView で D2R のインストールフォルダを開く
3. 上表の CASC 内パスを選択し、`Extract` で上表の置き場所へ展開する
4. `data/data/...` の階層がそのまま再現されていることを確認する

原本 MOD 側は同梱のツールで展開できます。

```bash
python tools/extract.py    # "Nez mod 1.10/nez109.mpq" → extracted/data/
```

#### 検証方法

公開しているデータが本当に原本 BIN 由来かどうかは、手元で再現して確認できます。
すべて引数なしで動きます。

```bash
# 1. 原本 BIN から一次データを再生成する（extracted/redecoded/ を上書き）
python tools/authoritative_bindec.py

# 2. 復号の健全性を検査する
#    「全レコードが原本と同じ固定長で出力されたか」「未解決の参照や
#    計算プレースホルダが残っていないか」を BIN と突き合わせて検査する
python tools/verify_authoritative_redecode.py

# 3. git diff が空なら、公開データは再現可能＝原本どおり
git diff --stat extracted/redecoded/
```

`3.` に差分が出た場合は、こちらの公開データか復号器のどちらかが誤っています。
Issue で知らせてください。

### ビルドと検証

```bash
python tools/build_d2r33.py        # build/d2r33/nez/nez.mpq を生成
python tools/verify_d2r33_build.py # 静的検証（アイテムコード長・アイコン枚数・
                                   # スキル参照・宝箱クラス名など）
python tools/package_mod.py        # dist/nez-mod-<日時>.zip を作る
```

`verify_d2r33_build.py` が PASS しないビルドは配布していません。逆に PASS しても
実機で落ちることはあり得ます（D2R 固有の Halt 条件は
[docs/PORTING_NOTES.md](docs/PORTING_NOTES.md) を参照）。

なお `tools/` には移植中に使った使い捨ての解析スクリプトも含まれます。
上記の手順に出てくるもの以外は、パスが直書きのまま整理していません。

参考にした外部プロジェクト:

- [D2MOO](https://github.com/ThePhrozenKeep/D2MOO) — 1.10 ランタイム挙動の参照（MIT）

## 不具合を報告する

Issue にお願いします。以下があると原因の切り分けが大幅に早くなります。

1. **`blz-log.txt`** — D2R インストール先の直下にあります。**実行ごとに上書き
   される**ので、症状が出た直後のものを退避してください。アセットの解決失敗は
   ここに `File not found "..."` として出ます
2. 症状の種類 — 起動しない / キャラ選択で落ちる / 特定の場所で落ちる /
   固まる / 絵が出ない・透明 / 数値がおかしい
3. 落ちた場所、使っていたクラスとスキル、対象のアイテム名
4. zip のビルド日時（同梱の `README_JA.txt` の先頭にあります）

報告の前に [docs/PORTING_NOTES.md](docs/PORTING_NOTES.md) の
「未対応・既知の問題」と「オリジナル Nez からの変更点」を確認してください。
オリジナルとの差異は、D2R の制限による意図的な変更であることがあります。

## 技術的な内容

移植の要点は `docs/` と `CURRENT_STATUS.md` にあります。D2R の MOD を作る人には
以下が参考になるはずです。

| 文書 | 内容 |
|---|---|
| `docs/PORTING_NOTES.md` | **変更点・D2R の制限・対応方法**（利用者向け、[English](docs/PORTING_NOTES.en.md)） |
| `docs/NEZ_BIN_AUTHORITATIVE_REDECODE.md` | コンパイル済み BIN からの再復号（配布 TXT は囮） |
| `docs/D2R33_BUILD_IMPLEMENTATION.md` | 三方向マージによるビルド方式 |
| `docs/D2R33_MOD_STRUCTURE_AUDIT.md` | D2R MOD のファイル構造 |
| `docs/NEZ_MONSTER_3D_PIPELINE.md` | 未実装モンスターの見た目の扱い |
| `docs/AUDIT_*.md` | 移植内容の監査記録 |

移植中に確定した D2R 固有の挙動（他の MOD 作者向け）:

- D2R は MOD 同梱のレガシー DS1 を無視し、自前のレベル定義を読む。
  サイズが食い違うと部屋構築の幅検査で Halt する
- ゲーム作成時に、配置モンスターの**全モード**の COF を開く。
  1.10 と違い、欠けていると Halt する
- HD アニメの同期には「別名先トークン＋モード＋個体の BaseW」の
  animdata レコードが必要。無いと死体まで凍る
- MOD 側の `data/global` 同梱資産は、1.10 と同一バイトであっても
  D2R 版を上書きして 3.x の追加分を消す

## 権利について

- Nezeramontias の原作者による著作物を含みます。本 MOD は公開停止から 10 年以上が
  経過し、連絡手段が確認できないため、この形で公開しています。
  原作者の方から連絡をいただければ対応します。
- Diablo II / Diablo II: Resurrected は Blizzard Entertainment の著作物です。
  同社から連絡をいただければ対応します。
- 本リポジトリの `tools/` `docs/` および `extracted/redecoded/` の復号結果は
  このプロジェクトの成果物で、**MIT License** で公開します（[LICENSE](LICENSE)）。
  ただし復号の対象となった元データの著作権は原作者に帰属します。

連絡先: Issues へお願いします。
