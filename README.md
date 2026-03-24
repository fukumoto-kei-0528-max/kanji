# Kanji Hacks — SNS Analytics CLI

TikTokとInstagramの投稿パフォーマンスを分析し、次の動画テーマを提案するCLIツール。

## セットアップ

```bash
pip install click pyyaml
```

## 使い方

### データ取得（scrape）

```bash
# TikTok Studio CSVから取得
kanji-analytics scrape path/to/tiktok_export.csv

# JSONファイルから取得（手動データ入力用）
kanji-analytics scrape --json-file data/sample_snapshot.json

# Instagram（対話式入力）
kanji-analytics scrape --platform instagram
```

### 分析（analyze）

```bash
kanji-analytics analyze
kanji-analytics analyze --platform tiktok
```

### テーマ提案（suggest）

```bash
kanji-analytics suggest
kanji-analytics suggest --count 5
kanji-analytics suggest --accept  # 提案を採用して投稿済みリストに追加
```

### 一気通貫（run）

```bash
kanji-analytics run
```

### ステータス確認

```bash
kanji-analytics status
```

## JSONデータ形式

`data/sample_snapshot.json` を参照。TikTok Studioの数値を手動入力する場合のフォーマット：

```json
{
  "period": "7d",
  "overview": {
    "views": 1300,
    "views_change_pct": 2826.7,
    "profile_views": 7,
    "likes": 68,
    "comments": 3,
    "shares": 2
  },
  "traffic_sources": {
    "fyp": 96.1,
    "profile": 2.1,
    "search": 1.7
  },
  "search_queries": [
    {"query": "japanese symbol for beginner", "pct": 26.9}
  ],
  "posts": [
    {
      "posted_at": "2026-03-17",
      "title": "Kanji That Draw Themselves",
      "kanji_theme": ["木", "本"],
      "views": 1300,
      "likes": 68,
      "comments": 3,
      "shares": 2
    }
  ]
}
```

## ディレクトリ構成

```
├── config.yaml              # 設定ファイル
├── data/
│   ├── raw/                 # 取得した生データ（日付別JSON）
│   ├── reports/             # 生成されたレポート
│   ├── posted_kanji.json    # 投稿済み漢字リスト
│   └── sample_snapshot.json # サンプルデータ
└── src/
    ├── cli.py               # CLIエントリーポイント
    ├── scraper/
    │   ├── tiktok.py        # TikTok CSV/JSONパーサー
    │   └── instagram.py     # Instagram手動入力
    ├── analyzer.py           # 分析ロジック
    ├── suggester.py          # テーマ提案ロジック
    └── models.py             # データモデル
```
