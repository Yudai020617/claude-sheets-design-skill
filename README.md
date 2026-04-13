# claude-sheets-design-skill

Google Sheetsの**書式装飾を一発適用**できるClaude Codeスキル。
データの読み書き・追記・クリア・シート管理に加えて、背景色・枠線・セル結合・固定行・列幅自動調整・通貨書式までCLI一発で適用できる。

BRANCOの実運用シート（PL/CF・月次サマリ）から抽出したデザインDNAをプリセット化済み。

## できること

- データ操作: read / write / append / clear / batch / safe-update
- 装飾: 12種類のプリセット（`title` / `header-dark` / `currency-jpy` / `row-divider` 等）
- 構造: セル結合・固定行/列・列幅自動調整
- シート管理: 作成・コピー・リネーム・削除

## セットアップ

### 1. Python依存をインストール

```bash
pip install -r requirements.txt
```

### 2. Google Cloud側の設定

> 🔴 **重要**: 認証方法は人によって異なります。下記いずれかを選択してください。
> 共有スプレッドシート（社内のシート）を編集したい場合は **Service Account + Domain-Wide Delegation** が必要です。
> 自分のドライブのシートだけでよければ Service Account のみでOK。

#### A. Service Account のみ（自分専用シートのみ操作）

1. [GCP Console](https://console.cloud.google.com/) でプロジェクト作成（既存でもOK）
2. **APIs & Services > Library** で以下を有効化:
   - Google Sheets API
   - Google Drive API
3. **APIs & Services > Credentials > Create Credentials > Service Account**
4. 作成したSAの **Keys タブ > Add Key > JSON** でキーをダウンロード
5. 操作したいスプレッドシートを SA のメールアドレス（`xxx@yyy.iam.gserviceaccount.com`）に「編集者」で共有

#### B. Service Account + Domain-Wide Delegation（社内ユーザーになりすまして操作）

社内の共有シートを所有者の権限で操作したい場合はこちら。**Google Workspace管理者の操作が必要**。

1. 上記Aの手順を完了
2. **Service Account の Details タブ** で `Unique ID` をコピー
3. Workspace管理コンソール: **Security > API Controls > Domain-wide Delegation**
4. **Add new** で Client ID に Unique ID、OAuth Scopes に下記を貼る:
   ```
   https://www.googleapis.com/auth/spreadsheets,https://www.googleapis.com/auth/drive
   ```

### 3. 環境変数を設定

`.zshrc` や `.bashrc` に追記:

```bash
# Service Account JSONの中身をそのまま設定
export GOOGLE_SA_KEY="$(cat /path/to/your-sa-key.json)"

# DwD使う場合のみ：なりすますユーザーのメールアドレス
export GOOGLE_IMPERSONATE_USER="you@your-company.com"
```

### 4. 動作確認

```bash
python3 scripts/google_auth.py
# → SA: xxx@yyy.iam.gserviceaccount.com  と表示されればOK
```

### 5. Claude Codeスキルとして配置

```bash
# スキルディレクトリにコピー（macOS / Linux）
SKILL_DIR="$HOME/.claude/skills/int-google-sheets-manage"
mkdir -p "$SKILL_DIR"
cp -r scripts SKILL.md "$SKILL_DIR/"
```

Claude Codeを再起動すれば `int-google-sheets-manage` スキルが利用可能になる。

## 使い方（CLI）

```bash
SHEETS="$HOME/.claude/skills/int-google-sheets-manage/scripts/sheets.py"

# 情報取得
python3 $SHEETS info <id_or_url>

# 読み書き
python3 $SHEETS read  <id> -s "シート1" -c "A1:D10"
python3 $SHEETS write <id> -s "シート1" -c "A1" '[["a","b"],["c","d"]]'

# プリセット一覧
python3 $SHEETS list-presets

# 装飾適用（カンマ区切りで複数同時）
python3 $SHEETS format <id> -s "シート1" -c "A1:F1" -p "header-dark"
python3 $SHEETS format <id> -s "シート1" -c "B2:F100" -p "currency-jpy,row-divider"

# 構造操作
python3 $SHEETS merge       <id> -s "シート1" -c "A1:F1"
python3 $SHEETS freeze      <id> -s "シート1" --rows 2 --cols 1
python3 $SHEETS auto-resize <id> -s "シート1" --dimension COLUMNS --start 0 --end 13
```

## プリセット一覧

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

## デザインの定石

- ヘッダー帯 + frozen rows でスクロール時の文脈維持
- ゼブラより `row-divider`（極薄 #eeeeee）で行を区切る方が綺麗
- セクション見出しは `section-band` で明確に切る
- 数値は必ず `currency-jpy` か `negative-red` を当てて右寄せ統一
- タイトル行は `title` + `merge` で1セル化

## ライセンス

MIT
