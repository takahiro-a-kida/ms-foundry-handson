# Dev UI / Playground に貼り付けるサンプル問い合わせ

グループ チャット (モジュール 3 以降) では、オーケストレーターが内容に応じて経路を振り分けます。
各サンプルがどの経路になるかを併記しています。

- **起票経路**: IssueAnalyzerAgent が分析 → TicketAgent が起票 / 既存チケット案内
- **回答経路**: ResponderAgent がチケットを作らず直接回答
- **参照経路**: TicketAgent が既存チケットを参照して回答 (分析はしない)

## サンプル 1: 障害報告 (スタックトレース付き) — 起票経路 / 新規起票されるケース

```
Azure App Service で動かしている社内の売上集計 Web アプリ (Python / Flask) で、
月次レポート画面を開くと断続的に 500 エラーになります。毎回ではなく、データが少ない部署を選んだときに起きるようです。
App Service のログには次のスタックトレースが出ていました。

Traceback (most recent call last):
  File "/home/site/wwwroot/app.py", line 88, in monthly_report
    result = main_application(department)
  File "/home/site/wwwroot/app.py", line 61, in main_application
    return process_data_batch(records)
  File "/home/site/wwwroot/app.py", line 47, in process_data_batch
    return calculate_average(batch)
  File "/home/site/wwwroot/app.py", line 31, in calculate_average
    return total / count
ZeroDivisionError: division by zero

対応をお願いします。報告者: 経理部 中村
```

## サンプル 2: 機能要望 — 起票経路 / complexity が NA になるケース

```
勤怠システムの月次集計画面に、部署ごとの残業時間を CSV でエクスポートする機能を追加してほしいです。
現在は画面のコピー&ペーストで Excel に貼り付けており、毎月 2 時間ほどかかっています。報告者: 人事部 高橋
```

## サンプル 3: 既存チケットと重複するケース — 起票経路 / 既存 ID (TCK-1006) が案内される

```
在庫照会 API (Azure Functions) を呼ぶと、たまに 504 Gateway Timeout が返ってきます。
朝一番のアクセスで起きることが多いです。報告者: 物流部 岡田
```

## サンプル 4: 使い方の質問 — 回答経路 / ResponderAgent が直接回答 (チケットは作らない)

```
Teams の会議で、自分の背景をぼかす方法を教えてください。会議中に途中から変更することはできますか？
```

```
社給のノート PC で Windows Update を手動で確認して適用する手順を教えてください。
```

## サンプル 5: チケットの参照 — 参照経路 / TicketAgent が既存チケットを案内 (モジュール 2 では TicketAgent 単体の確認にも使う)

```
TCK-1003 の状況を教えてください。
```

```
未対応 (open) のチケットを一覧にして、複雑度が高い順に教えてください。
```
