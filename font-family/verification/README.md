# 検証記録

## v1.600（2026-12-06）

Windows版PowerPointで標準・P・等幅を選び、日本語の「従来の駆動方式」に太字コマンドを適用・解除しました。出力したPDFの全9ページで、文字の輪郭がそれぞれの源真ゴシックのRegular → Bold → Regularに一致しました。

Windows GDIでも、3ファミリーを日本語名と英語名で選び、DEFAULT・SHIFTJISの各文字セットで通常体 → 太字 → 通常体と切り替えました。計36回の選択で目的の実フォントと一致しました。

配布する6本のTTFは、各元TTFと17テーブルがバイト単位で一致し、OS/2・headも変更対象以外は一致しました。再生成したTTFは6本とも配布ファイルと一致しました。

詳細は `build-report.json` と `windows-gdi-report.json` に収録しています。`specimen.png` は配布TTFを使って描画した見本です。
