# 導入・技術情報

## インストールと更新

使いたい種類のRegular/Boldを両方インストールし、Officeを再起動してください。
標準・P・等幅は独立したファミリー名とPostScript名を持ち、互いに共存できます。
元の源真ゴシックとも共存できます。

英語のファミリー名は Genritsu Gothic、Genritsu Gothic P、Genritsu Gothic Mono の末尾に (Regular) または (Medium) が付きます。たとえば Genritsu Gothic P (Medium) は、GenritsuGothicPMedium-Regular.ttf と GenritsuGothicPMedium-Bold.ttf の組です。

付属スクリプトは全6ファミリー・12ファイルを現在のユーザーにインストールします。v1.400のファミリー名には末尾のウェイト名がありません。旧版をインストールしたまま併用でき、既存の資料は引き続き旧名を参照します。

~~~powershell
.\font-family\install_fonts.ps1
~~~

## 実装

源真ゴシック1.002.20150607の標準・P・Monospaceから、Regular・Medium・Boldを使用します。各ファミリーの通常体はRegularスタイルとして登録し、同じ文字幅の2ファミリーには同じ元のBoldから太字を生成します。
name ID 1/16を各種類の共通ファミリー名、2/17をRegular/Boldに揃えています。
3/4/6も新しい識別子・フルネーム・PostScript名に変更します。
OS/2.usWeightClassは400/700、OS/2.fsSelectionとhead.macStyleは通常体/太字に対応させます。

各TTFのglyph/advance/layout/hintingを含む17テーブルは、対応する元TTFとバイト単位で一致します。
OS/2とheadも、スタイル・版番号・チェックサムに必要なフィールド以外は保持します。
OS/2のバージョン、PANOSE、USE_TYPO_METRICS、埋め込み属性、post.isFixedPitchも元の値を保ちます。
アプリケーション側の段落・文字間隔設定は変更しません。

等幅版は半角512・全角1024単位を基本とする和文等幅フォントです。
P版はかな・一部記号が可変幅、漢字は全角幅です。OpenTypeの文字詰め機能を強制しているわけではありません。

## 再生成と検証

既定では全6ファミリーを生成します。P版のRegular由来のファミリーだけを生成する例です。

```powershell
python font-family/build_fonts.py --variant proportional --normal Regular
```

`--variant` は `all` / `standard` / `proportional` / `monospace` から選びます。
入力フォルダーは `--source-dir`、一種類の入力TTFは `--regular` / `--bold` で指定できます。
`--family` / `--family-ja` / `--ps-prefix` による独自名の指定も、一種類ずつ行えます。
検証対象は最後に生成した `verification/build-report.json` の内容です。

```powershell
python font-family/verify_windows.py
python font-family/verify_windows.py --installed
```

前者はプロセス内だけに一時ロードし、後者はインストール済みの実フォントを検証します。
PowerPoint・Word・ExcelのUIを操作するテストではありません。

```powershell
python -m pip install Pillow
python font-family/render_specimen.py
```

見本の描画には全3種類の生成済みTTFとPillowが必要です。

[OpenType name仕様](https://learn.microsoft.com/en-us/typography/opentype/spec/name) /
[OS/2仕様](https://learn.microsoft.com/en-us/typography/opentype/spec/os2)
