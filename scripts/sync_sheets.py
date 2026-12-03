#!/usr/bin/env python3
"""
Google Sheets to Jekyll Sync Script

이 스크립트는 Google Sheets의 데이터를 사이트가 읽는 데이터 파일에 반영합니다.
페이지 파일(_pages/*.md)은 수정하지 않습니다. 페이지 레이아웃은 저장소에서 관리합니다.

- Members 시트      → _data/admin_data.json 의 "members"
- Industry 시트     → _data/admin_data.json 의 "industry"
- Gallery 시트      → _data/admin_data.json 의 "gallery"
- Publications 시트 → _bibliography/papers.bib

동작 방식
- 시트의 행 순서와 목록이 그대로 반영됩니다 (시트에 없는 항목은 삭제).
- 같은 항목(Members: name_en, Industry: name, Gallery: image)의 기존 필드 중
  시트에 컬럼이 없는 것(예: office, education, career)은 그대로 유지됩니다.
- 시트에 컬럼이 있는데 셀이 비어 있으면 해당 필드는 삭제됩니다.
- 시트가 비어 있거나 없으면 해당 데이터는 건드리지 않습니다.
- Publications: 시트에 없는 BibTeX 필드(예: doi, arxiv, code)는 같은 bibtex_key의
  기존 항목에서 유지됩니다.
- Teaching 시트는 동기화하지 않습니다 (_data/admin_data.json에서 직접 관리).
"""

import json
import os
import re

ADMIN_DATA_PATH = '_data/admin_data.json'
PAPERS_BIB_PATH = '_bibliography/papers.bib'

# 시트 이름 → (admin_data.json 키, 항목을 식별하는 컬럼)
DATA_SHEETS = [
    ('Members', 'members', 'name_en'),
    ('Industry', 'industry', 'name'),
    ('Gallery', 'gallery', 'image'),
]

# 목록으로 저장하는 필드 (셀 안에서 "|" 또는 줄바꿈으로 구분)
LIST_FIELDS = {'secondary_positions'}
# 숫자로 저장하는 필드
INT_FIELDS = {'start_year'}


# ============================================
# Google Sheets
# ============================================
def get_sheet_client():
    import gspread
    from google.oauth2.service_account import Credentials

    creds_json = os.environ.get('GOOGLE_CREDENTIALS')
    if not creds_json:
        raise ValueError("GOOGLE_CREDENTIALS environment variable not set")

    creds_dict = json.loads(creds_json)
    creds = Credentials.from_service_account_info(
        creds_dict,
        scopes=[
            'https://www.googleapis.com/auth/spreadsheets.readonly',
            'https://www.googleapis.com/auth/drive.readonly'
        ]
    )
    return gspread.authorize(creds)


def get_sheet_data(client, sheet_id, sheet_name):
    """시트에서 데이터 가져오기 (헤더 공백 제거)"""
    spreadsheet = client.open_by_key(sheet_id)
    worksheet = spreadsheet.worksheet(sheet_name)
    rows = worksheet.get_all_records()
    return [{str(k).strip(): v for k, v in row.items() if str(k).strip()} for row in rows]


# ============================================
# 시트 행 → admin_data.json 항목
# ============================================
def normalize_value(col, value):
    if isinstance(value, str):
        value = value.strip()
    if col in LIST_FIELDS:
        if isinstance(value, str):
            value = [v.strip() for v in re.split(r'\||\n', value) if v.strip()]
        return value
    if col in INT_FIELDS and isinstance(value, str) and value.isdigit():
        return int(value)
    return value


def merge_items(existing, rows, key):
    """시트 행으로 목록을 만들고, 시트에 없는 컬럼은 기존 항목에서 유지"""
    by_key = {item.get(key): item for item in existing if item.get(key)}
    merged = []
    for row in rows:
        item_key = normalize_value(key, row.get(key, ''))
        if not item_key:
            continue  # 빈 행
        item = dict(by_key.get(item_key, {}))
        for col, value in row.items():
            value = normalize_value(col, value)
            if value in ('', None, []):
                if item.get(col) not in ('', []):  # 이미 빈 값이면 그대로 둠
                    item.pop(col, None)
            else:
                item[col] = value
        merged.append(item)
    return merged


# ============================================
# Publications 시트 → papers.bib
# ============================================
BIB_TYPES = {'journal': ('article', 'journal'), 'conference': ('inproceedings', 'booktitle')}
# 시트 컬럼 중 BibTeX 필드로 쓰지 않는 것
BIB_META_COLUMNS = {'type', 'bibtex_key', 'authors', 'venue', 'selected'}


def parse_bib_fields(path):
    """기존 papers.bib에서 {bibtex_key: [(field, value), ...]} 읽기"""
    if not os.path.exists(path):
        return {}
    text = open(path, encoding='utf-8').read()
    entries = {}
    for m in re.finditer(r'@\w+\s*\{\s*([^,\s]+)\s*,', text):
        key, pos, fields = m.group(1), m.end(), []
        while True:
            fm = re.compile(r'\s*(\w+)\s*=\s*\{').match(text, pos)
            if not fm:
                break
            depth, i = 1, fm.end()
            while i < len(text) and depth:
                depth += {'{': 1, '}': -1}.get(text[i], 0)
                i += 1
            fields.append((fm.group(1).lower(), text[fm.end():i - 1]))
            pos = re.compile(r'\s*,?').match(text, i).end()
        entries[key] = fields
    return entries


def bib_entry(p, kind, existing_fields):
    entry_type, venue_field = BIB_TYPES[kind]
    fields = [
        ('title', p.get('title')),
        ('author', p.get('authors')),
        (venue_field, p.get('venue')),
    ]
    # volume, number, pages, year, award, abbr 및 시트에 추가한 컬럼(doi, arxiv 등)
    for col, value in p.items():
        if col not in BIB_META_COLUMNS and col not in ('title',):
            fields.append((col.lower(), value))
    if str(p.get('selected', '')).upper() == 'TRUE':
        fields.append(('selected', 'true'))

    sheet_columns = {c.lower() for c in p} | {'author', 'journal', 'booktitle', 'selected'}
    for name, value in existing_fields:
        if name not in sheet_columns:
            fields.append((name, value))

    lines = [f"  {name}={{{str(value).strip()}}}" for name, value in fields
             if str(value if value is not None else '').strip()]
    return f"@{entry_type}{{{p['bibtex_key']},\n" + ",\n".join(lines) + "\n}\n\n"


def generate_papers_bib(publications, existing):
    content = "---\n---\n\n"
    for kind, heading in (('journal', 'Journal Papers'), ('conference', 'Conference Papers')):
        papers = [p for p in publications
                  if str(p.get('type', '')).strip() == kind and str(p.get('bibtex_key', '')).strip()]
        if papers:
            content += f"% {heading}\n\n"
            for p in papers:
                key = str(p['bibtex_key']).strip()
                content += bib_entry(dict(p, bibtex_key=key), kind, existing.get(key, []))
    return content


# ============================================
# 메인 실행
# ============================================
def main():
    sheet_id = os.environ.get('SHEET_ID')
    if not sheet_id:
        raise ValueError("SHEET_ID environment variable not set")

    print("🔐 Authenticating with Google Sheets...")
    client = get_sheet_client()

    print("📊 Fetching data from Google Sheets...")

    with open(ADMIN_DATA_PATH, encoding='utf-8') as f:
        admin_data = json.load(f)

    changed = False
    for sheet_name, data_key, id_column in DATA_SHEETS:
        try:
            rows = get_sheet_data(client, sheet_id, sheet_name)
            if not rows:
                print(f"⏭️ {sheet_name} sheet is empty, skipped")
                continue
            admin_data[data_key] = merge_items(admin_data.get(data_key, []), rows, id_column)
            changed = True
            print(f"✅ Updated {data_key} ({len(admin_data[data_key])} items)")
        except Exception as e:
            print(f"⚠️ {sheet_name} sheet error: {e}")

    if changed:
        with open(ADMIN_DATA_PATH, 'w', encoding='utf-8') as f:
            f.write(json.dumps(admin_data, indent=2, ensure_ascii=False))
        print(f"✅ Wrote {ADMIN_DATA_PATH}")

    # Publications
    try:
        publications = get_sheet_data(client, sheet_id, 'Publications')
        if publications:
            papers_bib = generate_papers_bib(publications, parse_bib_fields(PAPERS_BIB_PATH))
            with open(PAPERS_BIB_PATH, 'w', encoding='utf-8') as f:
                f.write(papers_bib)
            print(f"✅ Generated {PAPERS_BIB_PATH}")
        else:
            print("⏭️ Publications sheet is empty, skipped")
    except Exception as e:
        print(f"⚠️ Publications sheet error: {e}")

    print("🎉 Sync complete!")


if __name__ == '__main__':
    main()
