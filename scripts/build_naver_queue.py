#!/usr/bin/env python3
"""sonar/topics.md의 네이버 미게시 글과 sonar/naver/<slug>.txt 로부터
네이버 발행 큐 페이지(HTML)를 생성한다.

사용: python3 scripts/build_naver_queue.py [--out build/naver_queue.html]
출력 HTML은 Claude Artifact로 공개하기 위한 본문 조각이다(<!doctype>, <html> 없음).
"""
import argparse, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EDITOR = 'https://blog.naver.com/PostWriteForm.naver?blogId=arccurrent'
SITE = 'https://current.arc.ai.kr'

# placeholder 문구("→ 여기에 X 글 네이버 주소")의 X를 slug로 잇는 보조 표. 제목 매칭이 실패할 때만 쓴다.
ALIASES = {
    '재사용전지 안전성검사기관': 'reused-battery-inspection-body-2026-3',
    '구미시 이차전지TF': 'gumi-secondary-battery-taskforce-testbed',
    '사용후배터리법 관계': 'used-battery-act-relation-to-existing-certifications',
    '포항·구미 평가 시설': 'gyeongbuk-battery-assessment-centers-before-rules',
}


def read_ledger():
    t = open(os.path.join(ROOT, 'sonar/topics.md'), encoding='utf-8').read()
    entries = []
    for m in re.finditer(r'^(?P<title>[^\n]+)\n(?:유형: [^\n]*\n(?:메모: [^\n]*\n)?상태: 완료\n)?(?:게시일: (?P<date>\S+)\n)?주소: (?P<url>\S+)\n네이버 주소: (?P<naver>[^\n]+)$', t, re.M):
        slug = m.group('url').rstrip('/').split('/')[-1]
        date = m.group('date')
        if not date:
            fm = os.path.join(ROOT, 'content/ko/posts', slug + '.md')
            if os.path.exists(fm):
                d = re.search(r'^date:\s*(\d{4}-\d{2}-\d{2})', open(fm, encoding='utf-8').read(), re.M)
                date = d.group(1) if d else '0000-00-00'
            else:
                date = '0000-00-00'
        entries.append({'title': m.group('title').strip(), 'date': date, 'slug': slug,
                        'naver': m.group('naver').strip()})
    return entries


def resolve_slug(label, entries):
    for k, v in ALIASES.items():
        if k in label:
            return v
    toks = [x for x in re.split(r'[\s·,:…]+', label.replace('글', '')) if len(x) >= 2]
    best, score = None, 0
    for e in entries:
        s = sum(1 for x in toks if x in e['title'])
        if s > score:
            best, score = e['slug'], s
    return best


def parse_draft(slug, entries):
    path = os.path.join(ROOT, 'sonar/naver', slug + '.txt')
    if not os.path.exists(path):
        return None
    raw = open(path, encoding='utf-8').read().strip()
    tags = ''
    m = re.search(r'\n\[네이버[^\]]*\]\n(.+)$', raw)
    if m:
        tags, raw = m.group(1), raw[:m.start()].rstrip()
    else:
        m = re.search(r'\n태그 후보:\s*(.+)$', raw)
        if m:
            tags, raw = m.group(1), raw[:m.start()].rstrip()
    tags = [x.strip().lstrip('#') for x in re.split(r'[,\s]+', tags) if x.strip()]
    if raw.startswith('[제목]'):
        parts = raw.split('\n')
        title = parts[1].strip()
        rest = re.sub(r'^\[본문\]\s*', '', '\n'.join(parts[2:]).strip()).strip()
    else:
        title, rest = raw.split('\n', 1)
        title, rest = title.strip(), rest.strip()
    blocks = []
    for p in re.split(r'\n\s*\n', rest):
        for line in p.split('\n'):
            line = line.strip()
            if not line:
                continue
            m = re.match(r'^(관련 글: .+?) → 여기에 (.+?) 네이버 주소$', line)
            if m:
                rs = resolve_slug(m.group(2), entries)
                blocks.append({'t': 'ref', 'text': m.group(1), 'slug': rs, 'arc': f'{SITE}/ko/posts/{rs}/' if rs else ''})
                continue
            is_head = line.startswith('■') or (
                len(line) <= 45 and 'http' not in line and not line.endswith(('.', '다', '요'))
                and not re.match(r'^(관련 글|참고|원문|\*|-|\d+\.)', line))
            blocks.append({'t': 'h' if is_head else 'p', 'text': line})
    return {'slug': slug, 'title': title, 'tags': tags, 'blocks': blocks,
            'arc': f'{SITE}/ko/posts/{slug}/', 'cover': f'{SITE}/images/covers/{slug}.png'}


def build(out):
    entries = read_ledger()
    posts, missing = [], []
    for e in sorted(entries, key=lambda x: x['date']):
        if '미게시' not in e['naver']:
            continue
        d = parse_draft(e['slug'], entries)
        if d is None:
            missing.append(e['slug'])
            continue
        d['date'] = e['date']
        posts.append(d)
    tpl = open(os.path.join(ROOT, 'scripts/naver_queue_template.html'), encoding='utf-8').read()
    data = json.dumps(posts, ensure_ascii=False).replace('</', '<\\/')
    html = tpl.replace('__DATA__', data).replace('__EDITOR__', EDITOR)
    os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    open(out, 'w', encoding='utf-8').write(html)
    print(f'[build_naver_queue] {len(posts)} posts -> {out}')
    if missing:
        print('[build_naver_queue] 네이버 본문 없음(큐에서 제외):', ', '.join(missing))
    return posts


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(ROOT, 'build/naver_queue.html'))
    a = ap.parse_args()
    build(a.out)
