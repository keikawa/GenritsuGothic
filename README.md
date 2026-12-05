# 源律ゴシック / Genritsu Gothic

源律ゴシック（げんりつゴシック）は、源真ゴシックの字形や行間をそのままに、Microsoft Officeで通常体と太字を切り替えやすくした派生フォントです。

## フォントの概要

本フォントのベースとなる「[源真ゴシック](http://jikasei.me/font/genshin/)」（自家製フォント工房）は、「[源ノ角ゴシック](https://github.com/adobe-fonts/source-han-sans)」（Adobe・Googleによる共同開発）をTrueType形式に変換し、普段使いのしやすさを重視して調整されたフォントです。Microsoft Officeで扱いやすいよう行間が調整されており、かなを可変幅にしたP版や等幅版も用意されています。

一方で、源真ゴシックではウェイトごとにフォントファミリーが分かれているため、OfficeでRegularの文字に太字ボタンやCtrl+Bを適用しても、本来のBoldではなく、通常の字形を機械的に太らせた疑似ボールドが表示されます。そのため、源真ゴシック本来のBoldを使うには、フォント一覧からBoldを直接指定する必要があります。

源律ゴシックでは、本文の太さをRegularとMediumから選べます。どちらもOfficeで太字を適用すると源真ゴシックのBoldに切り替わり、解除すると選んだ本文の太さに戻ります。変更はフォント内部の名前やスタイル情報（name・OS/2・head）に限り、字形・文字幅・行間の値は元の源真ゴシックから引き継いでいます。

## 種類と見本

フォント一覧で、文字幅と本文の太さを選んでください。

| 通常体がRegular | 通常体がMedium | 文字幅 |
| --- | --- | --- |
| 源律ゴシック（Regular） | 源律ゴシック（Medium） | かな・漢字は全角幅、欧文はプロポーショナル幅 |
| 源律ゴシックP（Regular） | 源律ゴシックP（Medium） | 欧文に加え、かなや一部記号もプロポーショナル幅 |
| 源律ゴシック等幅（Regular） | 源律ゴシック等幅（Medium） | 半角・全角それぞれで幅を統一（半角2文字＝全角1文字） |

![源律ゴシックのRegular・Medium・共通のBold](font-family/verification/specimen.png)

## インストール

[最新リリース](https://github.com/keikawa/GenritsuGothic/releases/latest)から、使いたい種類のRegularとBoldのTTFを両方インストールしてください。6ファミリーは同時に使用でき、元の源真ゴシックとも共存できます。

## 再生成

Python 3.10以上で実行できます。元TTFも同梱しています。

```powershell
python -m pip install -r font-family/requirements.txt
python font-family/build_fonts.py
```

## ライセンス

フォントとスクリプトは[SIL Open Font License 1.1](LICENSE)で配布しています。[源真ゴシック](http://jikasei.me/font/genshin/)の派生版で、原著作権・ライセンス表示は[licenses](font-family/licenses)に保持しています。
