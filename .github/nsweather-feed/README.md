# nsWeatherPanel 代替配信

[方針 #2](https://github.com/rieep3030/nsWeatherPanel/issues/2) に沿った独立リポジトリ用の生成プログラム。現行 gist が停止するまでは切り替え不要です。パネル v0.4.2 向けに、全22地点を UTF-8 の単一ファイル `public/weather` にまとめます。

## ローカルで確認する

Python 3.12 の標準ライブラリだけで動作します。

```sh
python -m unittest -v
python feed.py
```

テストは通信不要です。生成時には気象庁から21件の JSON を取得します。取得失敗、区域欠落、未登録の天気コード、配列長の不一致などでは異常終了し、前回のファイルを維持します。発表時刻の古さは判定しません。生成時刻と予報発表時刻の両方を確認してください。

## 切り替えるとき

1. このディレクトリの中身を隠しファイルごと新規 GitHub リポジトリのルートに置きます。Pages を一般公開できるリポジトリを使います。
2. Settings → Pages → Source で GitHub Actions を選択します。Actions の Weather feed を既定ブランチで手動実行し、github-pages 成果物の weather を確認します。初期状態ではデプロイしません。
3. Settings → Secrets and variables → Actions → Variables にリポジトリ変数 `WEATHER_ENABLED` を値 `true` で追加し、既定ブランチで再度手動実行します。以降は毎時17分に実行を予約します。GitHub 側の遅延や公開リポジトリの長期無操作による定期実行の停止に注意してください。
4. デプロイ結果の Pages URL 末尾に `/weather` を付け、GET でファイルを確認します。例は `https://<owner>.github.io/<repository>/weather` です。Unity のテスト用コピーで Runtime/weatherPanel.prefab の url だけを変更し、VRChat でのロード、更新時刻、全地点のボタン、降水確率と週間表示を確認してから本番に反映してください。Parser.cs と weatherPanel.cs は変更不要です。
5. 停止時は変数を削除します。既存の Pages 配信は残ります。元の配信が復旧している場合は prefab の url を元の gist に戻せます。

## 変換と検証

- locations.csv の行順がボタン番号に対応します。奄美は鹿児島の 460100.json から区域 460040、気温は名瀬 88837 を選びます。配列の順序には依存しません。
- meta.contact は空欄です。必要なら運用者の公開連絡先を設定してください。version は 0.4.2 固定です。
- 現行データと同じくヘッダーと各行を RS で終え、最後は FS と NUL で閉じます。日時は UTC、降水確率の行数は発表に合わせます。
- 2026年12月16日取得分で現行 gist と比較し、週間22地点すべてが一致しました。金沢は発表時刻が異なり短期予報と降水確率に差がありました。高知は同じ発表時刻で当日最高が gist 16℃、気象庁 17℃でした。原因は未確認で、気象庁の値を採用しています。朝夕の発表切り替え時は追加の実機確認が必要です。

## 出典

[気象庁の天気予報](https://www.jma.go.jp/bosai/forecast/) の府県・週間予報 JSON、区域・観測所コード、天気コード表（TELOPS）を加工して作成しました。labels.json は同ページの短い日本語表記を抽出したものです。[気象庁ホームページの利用について](https://www.jma.go.jp/jma/kishou/info/coment.html) を参照してください。
