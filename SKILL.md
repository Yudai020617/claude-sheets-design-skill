---
name: int-google-sheets-manage
description: |
  Google Sheets API v4でスプレッドシートを操作します。
  データの読み書き・追記・クリア・シート管理、および書式装飾（背景色・枠線・セル結合・固定行・列幅自動調整）に使用してください。
  装飾はBRANCO標準デザイン（PL/CF・月次サマリ準拠）のプリセットで一発適用可能。
---

# Google Sheets

shared-venv（google）+ SA認証で動作。

```bash
SHEETS=/Users/yudaiishida/.claude/skills/int-google-sheets-manage/scripts/sheets.py
```

## 読み取り

```bash
# シート情報（シート名・ID・行列数の一覧）
python3 $SHEETS info <id_or_url>

# 範囲読み取り（TSV）
python3 $SHEETS read <id> --sheet "シート名" --cells "A1:D10"

# JSON形式
python3 $SHEETS read <id> --sheet "シート名" --cells "A1:D10" --format json

# 複数範囲を一括読み取り
python3 $SHEETS batch-read <id> '["Sheet1!A1:B5","Sheet2!A1:C3"]'

# データの最終行を取得（append先・クリア範囲の決定に使う）
python3 $SHEETS find-last-row <id> --sheet "シート名" --cells "A:A"
```

## 書き込み

```bash
# 範囲に書き込み（デフォルト: USER_ENTERED = 数式・改行対応）
python3 $SHEETS write <id> --sheet "シート名" --cells "A1" '[["header1","header2"],["val1","val2"]]'

# RAWモード（数式解析なし・BQ同期等の大量データ向き）
python3 $SHEETS write <id> --sheet "シート名" --cells "A1" '[["100","200"]]' --raw

# 数値文字列を自動型変換（"123"→123。テキスト扱い防止）
python3 $SHEETS write <id> --sheet "シート名" --cells "A1" '[["123","text"]]' --auto-type

# 行を末尾に追加
python3 $SHEETS append <id> --sheet "シート名" --cells "A:D" '[["new1","new2","new3","new4"]]'

# 複数範囲を一括書き込み
python3 $SHEETS batch-write <id> '{"Sheet1!A1": [["a","b"]], "Sheet2!A1": [["c","d"]]}'

# 安全な更新（書き込み→余剰行クリアの順序を強制）
python3 $SHEETS safe-update <id> --sheet "シート名" --cells "A1" '[["data"]]' --clear-after "'シート名'!A50:Z1000"
```

## クリア・シート管理

```bash
# 範囲クリア
python3 $SHEETS clear <id> --sheet "シート名" --cells "A1:D10"

# シート追加 / コピー / リネーム / 削除
python3 $SHEETS add-sheet <id> "新シート名"
python3 $SHEETS copy-sheet <id> <source_sheet_id> --name "コピー先名"
python3 $SHEETS rename-sheet <id> <sheet_id> "新名前"
python3 $SHEETS delete-sheet <id> <sheet_id>
```

## 共通フラグ

| フラグ | 対象 | 説明 |
|--------|------|------|
| `--sheet` `-s` | read/write/append/clear/safe-update/find-last-row | シート名指定（zsh `!` エスケープ回避） |
| `--cells` `-c` | 同上 | セル範囲（`--sheet` と組み合わせ） |
| `--raw` | write/append/batch-write/safe-update | RAWモード（数式解析スキップ・高速） |
| `--auto-type` | write/append/batch-write/safe-update | 数値文字列→int/float自動変換 |
| `--format json` | read | JSON形式で出力 |

## 装飾（プリセット適用）

BRANCO標準デザイン（テキスト#333 / Arial / 通貨[$¥-411]#,##0 / マイナス赤）のプリセットを範囲に一発適用。

```bash
# プリセット一覧
python3 $SHEETS list-presets

# 単一プリセット
python3 $SHEETS format <id> -s "シート名" -c "A1:M2" -p "header-dark"

# 複数プリセットを同時適用（カンマ区切り）
python3 $SHEETS format <id> -s "シート名" -c "B4:F100" -p "currency-jpy,row-divider"
```

### プリセット一覧

| 名前 | 用途 |
|------|------|
| `title` | タイトル行（Arial 18 Bold / 左寄せ） |
| `header-dark` | ヘッダー帯（#434343 + 白文字 + Bold + Center） |
| `header-accent` | 強調ヘッダー（#cc0000 + 白文字。PL風） |
| `section-band` | セクション見出し（#4a4a4a + 白文字 + 上MEDIUM罫線） |
| `subtotal-band` | 小計帯（#d9d9d9 + Bold） |
| `row-divider` | 行区切り罫線（SOLID #eeeeee） |
| `col-separator` | 列セパレート（DOUBLE 右罫線） |
| `currency-jpy` | 円通貨 + 右寄せ + マイナス赤 |
| `negative-red` | 数値マイナス赤 |
| `warn-cell` | 警告セル（#f4cccc） |
| `text-base` | 本文標準（Arial 11 + #333） |
| `clear` | 全書式クリア |

## 構造操作（結合・固定・列幅）

```bash
# セル結合 / 解除
python3 $SHEETS merge   <id> -s "シート名" -c "A1:F1"
python3 $SHEETS unmerge <id> -s "シート名" -c "A1:F1"

# 行・列の固定
python3 $SHEETS freeze <id> -s "シート名" --rows 2 --cols 1

# 列幅自動調整（0-based, end exclusive）
python3 $SHEETS auto-resize <id> -s "シート名" --dimension COLUMNS --start 0 --end 13
python3 $SHEETS auto-resize <id> -s "シート名" --dimension ROWS --start 0 --end 50
```

## デザインの定石（PL/CF・月次サマリから抽出）

- ヘッダー帯 + frozen rows でスクロール時の文脈維持
- ゼブラより `row-divider`（極薄 #eeeeee）で行を区切る方が綺麗
- セクション見出しは `section-band` で明確に切る
- 数値は必ず `currency-jpy` か `negative-red` を当てて右寄せ統一
- タイトル行は `title` + `merge` で1セル化
