# 検証記録

## v1.500（2026-12-05）

- 標準・P・等幅の各Regular版とMedium版を同時にインストールし、Windows版PowerPoint 16.0のリボンのフォント一覧で6ファミリーの日本語名を確認しました。v1.400もインストールした状態です。
- PowerPointで「従来の駆動方式」を選択し、太字コマンドの適用前・適用後・解除後をPDFに出力しました。全18ページで埋め込まれた文字の輪郭を元TTFと照合し、Regular版ではRegular → Bold → Regular、Medium版ではMedium → Bold → Mediumの順に一致しました。
- Windows GDIでは、日本語名・英語名のそれぞれでDEFAULT・SHIFTJIS文字セットを指定し、通常体 → 太字 → 通常体の計72回の選択で目的の実フォントと一致しました。
- 生成した12本は各元TTFと17テーブルがバイト単位で一致し、OS/2・headも意図したフィールド以外は一致しました。再生成した12本のTTFもバイト単位で一致しました。

詳細は `build-report.json` と `windows-gdi-report.json` に収録しています。`specimen.png` は配布TTFを使って描画した見本です。
