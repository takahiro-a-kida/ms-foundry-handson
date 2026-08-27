"""インメモリ チケットストアの初期データ (Contoso 株式会社 情報システム部 ヘルプデスク)。

ハンズオンでは外部のチケット管理システムの代わりに、このテストデータをメモリ上で扱います。
"""

SAMPLE_TICKETS: list[dict] = [
    {
        "id": "TCK-1001",
        "title": "VPN 接続後に社内ポータルが開けない",
        "description": (
            "在宅勤務時に VPN へ接続すると、社内ポータル (portal.contoso.local) がタイムアウトする。"
            "社内 LAN からは問題なく開ける。複数の営業部メンバーから同様の報告あり。"
        ),
        "status": "open",
        "category": "network",
        "complexity": "MEDIUM",
        "time_estimate_hours": 4,
        "reporter": "sato.h",
        "created_at": "2026-08-18T09:12:00+09:00",
    },
    {
        "id": "TCK-1002",
        "title": "Outlook の予定表がスマートフォンと同期されない",
        "description": "PC の Outlook で登録した予定が iPhone の Outlook アプリに反映されない。メールは同期される。",
        "status": "closed",
        "category": "m365",
        "complexity": "LOW",
        "time_estimate_hours": 2,
        "reporter": "tanaka.m",
        "created_at": "2026-08-12T14:30:00+09:00",
    },
    {
        "id": "TCK-1003",
        "title": "経費精算システムで領収書のアップロードに失敗する (413 エラー)",
        "description": (
            "経費精算システムで 5MB 以上の PDF をアップロードすると 413 Request Entity Too Large が返る。"
            "先週のアプリ更新後から発生。App Service の設定変更が疑われる。"
        ),
        "status": "in_progress",
        "category": "app",
        "complexity": "MEDIUM",
        "time_estimate_hours": 6,
        "reporter": "suzuki.k",
        "created_at": "2026-08-20T11:05:00+09:00",
    },
    {
        "id": "TCK-1004",
        "title": "新入社員向け PC キッティング依頼 (10 台)",
        "description": "9 月 1 日入社の新入社員 10 名分のノート PC キッティングを依頼。標準イメージ + 部門用ソフト一式。",
        "status": "open",
        "category": "request",
        "complexity": "NA",
        "time_estimate_hours": 0,
        "reporter": "hr.admin",
        "created_at": "2026-08-21T10:00:00+09:00",
    },
    {
        "id": "TCK-1005",
        "title": "Teams 会議で音声が途切れる",
        "description": "会議室 A の Teams Rooms 端末で、会議中に音声が数秒間途切れる事象が頻発。有線 LAN 接続。",
        "status": "closed",
        "category": "network",
        "complexity": "LOW",
        "time_estimate_hours": 2,
        "reporter": "yamada.r",
        "created_at": "2026-08-14T16:45:00+09:00",
    },
    {
        "id": "TCK-1006",
        "title": "社内 API (Azure Functions) が断続的にタイムアウトする (504)",
        "description": (
            "在庫照会 API (Azure Functions, Python) が 1 日に数回 504 Gateway Timeout を返す。"
            "コールドスタート時に発生している可能性。Application Insights に依存関係の遅延が記録されている。"
        ),
        "status": "open",
        "category": "app",
        "complexity": "HIGH",
        "time_estimate_hours": 16,
        "reporter": "kobayashi.t",
        "created_at": "2026-08-22T08:50:00+09:00",
    },
    {
        "id": "TCK-1007",
        "title": "SharePoint サイトのアクセス権限申請が反映されない",
        "description": "営業企画部の SharePoint サイトへのアクセス権限を申請し承認済みだが、24 時間経っても閲覧できない。",
        "status": "in_progress",
        "category": "m365",
        "complexity": "LOW",
        "time_estimate_hours": 2,
        "reporter": "watanabe.a",
        "created_at": "2026-08-25T13:20:00+09:00",
    },
    {
        "id": "TCK-1008",
        "title": "勤怠システムのログイン時に MFA コードが届かない",
        "description": (
            "勤怠システム (Entra ID 連携) にサインインする際、Authenticator アプリの通知が届かないユーザーが複数いる。"
            "SMS 認証に切り替えると成功する。"
        ),
        "status": "open",
        "category": "identity",
        "complexity": "MEDIUM",
        "time_estimate_hours": 4,
        "reporter": "ito.y",
        "created_at": "2026-08-26T09:30:00+09:00",
    },
]
