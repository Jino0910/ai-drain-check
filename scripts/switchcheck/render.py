"""리포트 HTML. 섹션은 SECTIONS에 등록하고, 관점(focus)별 구성은 PRESETS에서 고른다.

화면 구성은 Claude Code의 /insights 리포트를 따른다: 맨 위 요약 상자, 바로가기, 한 줄 통계, 흰 카드와 얇은 가로 막대, 색 카드.
쓰는 규칙: 수치는 하루 기준, 문장은 사실 하나만 짧게, 변화는 최근 구간과 추이로 보여 준다.
"""
import html

from . import config as C
from . import score
from .projects import HOME_REPO

LEVEL_NAME = {'same_repo': '같은 프로젝트의 다른 작업 폴더', 'cross': '다른 프로젝트', 'same_unit': '같은 작업 폴더의 다른 세션'}
# 색은 종류를 구분하는 데만 쓴다. 색각 이상에서도 구분되는 조합이다.
LEVEL_COLOR = {'same_repo': '#257de0', 'cross': '#f47230', 'same_unit': '#00b894'}
LEVEL_ORDER = ('same_repo', 'cross', 'same_unit')
BLUE, ORANGE, GRAY, GRAY_DARK, GREEN = '#257de0', '#f47230', '#cbd5e1', '#64748b', '#16a34a'
OPEN_RAMP = ('#dbeafe', '#bfdbfe', '#93c5fd', '#3b82f6', '#1d4ed8')   # 한 색의 옅은 것에서 진한 것으로
KIND_NAME = {'short': '짧은 입력 (%d자 이하)' % C.SHORT_LEN, 'medium': '보통 지시', 'long': '긴 지시 (%d자 초과, 붙여넣기)' % C.LONG_LEN, 'slash': '명령 (/로 시작)'}
# 늘어나는 것이 부담인지. None은 좋고 나쁨을 따지지 않는다.
WORSE_UP = {'score': True, 'switches_per_day': True, 'switches_per_hour': True, 'units_per_day': True, 'repos_per_day': True, 'sessions_per_day': True,
            'hours_per_day': None, 'focus_hours_per_day': False, 'night_hours_per_day': True}

CSS = '''
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Pretendard', 'Apple SD Gothic Neo', 'Noto Sans KR', sans-serif; background: #f8fafc; color: #1e293b; font-size: 16px; line-height: 1.65; padding: 48px 24px; word-break: keep-all; }
.container { max-width: 860px; margin: 0 auto; }
h1 { font-size: 34px; font-weight: 800; color: #0f172a; margin-bottom: 8px; letter-spacing: -.02em; }
h2 { font-size: 19px; font-weight: 700; color: #0f172a; margin-top: 40px; margin-bottom: 12px; }
.subtitle { color: #64748b; font-size: 14px; margin-bottom: 28px; }
.nav-toc { display: flex; flex-wrap: wrap; gap: 8px; margin: 20px 0 28px 0; }
.nav-toc a { font-size: 13px; color: #475569; text-decoration: none; padding: 6px 12px; border-radius: 6px; background: #e2e8f0; }
.nav-toc a:hover { background: #cbd5e1; color: #0f172a; }
.stats-row { display: flex; gap: 24px; margin-bottom: 36px; padding: 18px 0; border-top: 1px solid #e2e8f0; border-bottom: 1px solid #e2e8f0; flex-wrap: wrap; justify-content: space-between; }
.stat { text-align: center; }
.stat-value { font-size: 26px; font-weight: 700; color: #0f172a; }
.stat-value small { font-size: 14px; font-weight: 500; color: #64748b; }
.stat-label { font-size: 12px; color: #64748b; }
.hero-card { background: white; border: 1px solid #e2e8f0; border-top: 5px solid #0f172a; border-radius: 12px; padding: 24px 28px; margin-bottom: 20px; }
.hero-title { font-size: 15px; font-weight: 700; color: #475569; margin-bottom: 4px; }
.hero { display: flex; align-items: center; gap: 20px; margin-bottom: 18px; padding-bottom: 18px; border-bottom: 1px solid #e2e8f0; }
.hero-num { font-size: 92px; font-weight: 800; color: #0f172a; line-height: 1; letter-spacing: -.03em; }
.hero-of { font-size: 18px; font-weight: 600; color: #64748b; margin-left: 6px; }
.hero-stage { display: inline; font-size: 28px; font-weight: 800; color: #0f172a; line-height: 1.3; background: linear-gradient(transparent 58%, #fde68a 58%); }
.hero-when { font-size: 14px; color: #64748b; margin-top: 2px; }
.hero-side { margin-left: auto; display: flex; flex-direction: column; gap: 6px; }
.hero-side-item { font-size: 14px; color: #475569; white-space: nowrap; }
.hero-side-item b { display: inline-block; width: 40px; font-size: 22px; font-weight: 700; color: #0f172a; }
.hero-lines { display: grid; grid-template-columns: 170px 1fr; gap: 10px 16px; font-size: 15px; }
.hero-lines dt { font-weight: 700; color: #0f172a; }
.hero-lines dd { color: #334155; }
.hero-lines dd b { color: #0f172a; }
.hero-lines dd b.hl { background: linear-gradient(transparent 58%, #fde68a 58%); }
.facts { margin-top: 4px; }
.fact { display: inline-block; background: #f1f5f9; border-radius: 6px; padding: 2px 10px; margin: 3px 6px 3px 0; font-size: 14px; color: #334155; }
.fact b { font-size: 15px; }
.see-more { color: #2563eb; text-decoration: none; font-size: 14px; white-space: nowrap; }
.part { display: flex; align-items: baseline; gap: 12px; margin: 64px 0 4px; padding-top: 24px; border-top: 3px solid #0f172a; }
.part span { flex: none; width: 34px; height: 34px; border-radius: 17px; background: #0f172a; color: white; font-weight: 800; text-align: center; line-height: 34px; font-size: 17px; }
.part b { font-size: 28px; font-weight: 800; color: #0f172a; letter-spacing: -.02em; }
.part em { font-style: normal; color: #64748b; font-size: 14px; }
.part + h2, .part + .take { margin-top: 20px; }
.project-areas { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-bottom: 12px; }
.project-area { background: white; border: 1px solid #e2e8f0; border-radius: 8px; padding: 16px; }
.area-name { font-weight: 700; font-size: 16px; color: #0f172a; margin-bottom: 6px; line-height: 1.4; }
.area-desc { font-size: 14px; color: #475569; line-height: 1.55; }
.section-intro { font-size: 14px; color: #64748b; margin-bottom: 14px; }
.take { font-size: 19px; font-weight: 700; color: #0f172a; line-height: 1.5; margin-bottom: 14px; }
.take b { background: linear-gradient(transparent 58%, #fde68a 58%); }
.features-section { display: flex; flex-direction: column; gap: 12px; margin: 16px 0; }
.feature-card { background: #f0fdf4; border: 1px solid #86efac; border-radius: 8px; padding: 16px 18px; }
.feature-title { font-weight: 700; font-size: 17px; color: #0f172a; margin-bottom: 4px; }
.feature-oneliner { font-size: 15px; color: #334155; margin-bottom: 6px; }
.feature-why { font-size: 13px; color: #475569; line-height: 1.5; }
.goal { display: inline-block; margin-top: 10px; background: white; border: 1px solid #bbf7d0; border-radius: 6px; padding: 4px 10px; font-size: 14px; color: #166534; font-variant-numeric: tabular-nums; }
.charts-row { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin: 16px 0; }
.chart-card { background: white; border: 1px solid #e2e8f0; border-radius: 8px; padding: 18px; margin-bottom: 16px; }
.charts-row .chart-card { margin-bottom: 0; }
.chart-title { font-size: 13px; font-weight: 700; color: #475569; margin-bottom: 12px; }
.bar-row { display: flex; align-items: center; margin-bottom: 8px; }
.bar-label { width: 110px; font-size: 13px; color: #334155; flex-shrink: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.wide .bar-label { width: 300px; }
.bar-track { flex: 1; height: 8px; background: #f1f5f9; border-radius: 4px; margin: 0 10px; }
.bar-fill { height: 100%; border-radius: 4px; }
.bar-value { width: 56px; font-size: 13px; font-weight: 600; color: #0f172a; text-align: right; white-space: nowrap; }
.legend { font-size: 12px; color: #64748b; margin-top: 10px; }
.legend i { display: inline-block; width: 9px; height: 9px; border-radius: 2px; margin: 0 4px 0 12px; }
.legend i:first-child { margin-left: 0; }
.stack { display: flex; height: 12px; border-radius: 6px; overflow: hidden; gap: 2px; background: white; }
table { border-collapse: collapse; width: 100%; font-size: 14px; }
th, td { border-bottom: 1px solid #f1f5f9; padding: 9px 8px; text-align: left; vertical-align: middle; }
th { font-size: 12px; font-weight: 600; color: #64748b; border-bottom: 1px solid #cbd5e1; }
tr:last-child td { border-bottom: none; }
td.n, th.n { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
td b { color: #0f172a; }
tr.me td { background: #fffbeb; }
tr.me td:first-child { font-weight: 700; color: #0f172a; }
tr.key td { font-size: 16px; font-weight: 700; color: #0f172a; background: #fffbeb; }
tr.key td b { font-size: 19px; }
td small { color: #64748b; font-size: 12px; }
.scale { position: relative; height: 56px; margin: 26px 12px 4px; }
.scale .track { position: absolute; left: 0; right: 0; top: 22px; height: 8px; background: #f1f5f9; border-radius: 4px; }
.scale .range { position: absolute; top: 22px; height: 8px; background: #cbd5e1; border-radius: 4px; }
.scale .mark { position: absolute; top: 17px; width: 18px; height: 18px; margin-left: -9px; border-radius: 9px; border: 2px solid white; }
.scale .mark span { position: absolute; bottom: 19px; left: 50%; transform: translateX(-50%); font-size: 14px; font-weight: 800; color: #0f172a; }
.scale .tick { position: absolute; top: 36px; transform: translateX(-50%); font-size: 12px; color: #94a3b8; }
.stgs { display: flex; margin: 0 12px 4px; }
.stg { padding: 10px 12px; border-left: 1px solid #e2e8f0; }
.stg:first-child { border-left-color: transparent; }
.stg.on { background: #fffbeb; border-radius: 8px; border-left-color: transparent; box-shadow: inset 0 0 0 1px #fcd34d; }
.stg.on + .stg { border-left-color: transparent; }
.stg-range { font-size: 12px; color: #94a3b8; }
.stg-name { font-size: 17px; font-weight: 800; color: #0f172a; }
.stg-mean { font-size: 13px; color: #475569; line-height: 1.45; margin-top: 2px; }
.who { font-size: 13px; color: #334155; margin-top: 8px; }
.who i { display: inline-block; width: 9px; height: 9px; border-radius: 5px; margin-right: 5px; }
table.pts td:first-child b { font-size: 15px; }
td.ptcell { width: 44%; }
.pt { display: flex; align-items: center; gap: 10px; }
.pt b { width: 62px; font-size: 16px; white-space: nowrap; }
.pt .bar-track { margin: 0; height: 10px; border-radius: 5px; }
.pt .bar-fill { border-radius: 5px; }
.pt span { width: 78px; text-align: right; font-size: 13px; font-weight: 700; color: #0f172a; white-space: nowrap; }
.up, .down, .flat { font-weight: 600; font-size: 13px; white-space: nowrap; }
.bad { color: #dc2626; } .good { color: #16a34a; } .flat, .neutral { color: #64748b; }
svg.chart { width: 100%; height: auto; display: block; }
svg .grid { stroke: #e2e8f0; } svg .tick { font-size: 12px; fill: #64748b; } svg .val { font-size: 12px; font-weight: 700; fill: #0f172a; }
.scene td.q { color: #475569; width: 46%; }
.scene td.me b { display: block; font-size: 16px; }
h2.divider { margin-top: 64px; padding-top: 20px; border-top: 1px solid #cbd5e1; font-size: 15px; color: #64748b; font-weight: 700; }
.more h2 { font-size: 16px; margin-top: 28px; margin-bottom: 8px; color: #334155; }
.more .take { font-size: 15px; font-weight: 500; color: #475569; }
.more .take b { background: none; color: #0f172a; }
.footnote { margin-top: 48px; font-size: 13px; color: #64748b; }
.footnote ul { padding-left: 18px; }
.footnote li { margin-bottom: 4px; }
@media (max-width: 640px) { .hero { flex-wrap: wrap; } .hero-side { margin-left: 0; } .hero-lines { grid-template-columns: 1fr; gap: 2px 0; } .hero-lines dd { margin-bottom: 8px; } .chart-card { overflow-x: auto; } .stgs { flex-wrap: wrap; } .stg { width: 50% !important; } td.ptcell { width: auto; } .pt .bar-track { display: none; }
  .project-areas, .charts-row { grid-template-columns: 1fr; } .stats-row { justify-content: center; } .hide-s { display: none; } .wide .bar-label { width: 150px; } }
@media print { body { padding: 0; background: white; font-size: 11pt; } * { -webkit-print-color-adjust: exact; print-color-adjust: exact; } .nav-toc { display: none; }
  .chart-card, .project-area, .feature-card, .hero-card, .take, tr, svg { break-inside: avoid; } h2, .part, .take { break-after: avoid; } .part { margin-top: 36px; } }
@page { size: A4; margin: 15mm 13mm; }
'''


def esc(v):
    return html.escape(str(v))


def num(v):
    if v is None:
        return '-'
    if isinstance(v, float) and v != int(v):
        return '%.1f' % v
    return '{:,}'.format(int(v))


def signed(v):
    """+9.4, -5처럼 부호를 붙인다."""
    return '%+g' % round(v, 1)


def dur(seconds):
    if seconds is None:
        return '-'
    seconds = int(round(seconds))
    if seconds < 60:
        return '%d초' % seconds
    if seconds >= 3600:
        h, rest = divmod(seconds, 3600)
        return '%d시간 %d분' % (h, rest // 60) if rest // 60 else '%d시간' % h
    m, s = divmod(seconds, 60)
    return '%d분 %d초' % (m, s) if s else '%d분' % m


def change(ctx, key):
    """직전 기간 대비 변화 표시. 비교가 없으면 빈 값."""
    d = ctx['deltas'].get(key)
    if not d:
        return ''
    if d['pct'] is None or abs(d['pct']) < 3:
        return '<span class="flat">비슷함</span>'
    worse_up = WORSE_UP.get(key)
    tone = 'neutral' if worse_up is None else ('bad' if (d['diff'] > 0) == worse_up else 'good')
    return '<span class="%s %s">%s %d%%</span>' % ('up' if d['diff'] > 0 else 'down', tone, '▲' if d['diff'] > 0 else '▼', abs(d['pct']))


def moved_by(diff):
    """점수 차이 표시. 점수가 오르면 부담이 늘어난 것이다."""
    if not diff:
        return '<span class="flat">0점</span>'
    return '<span class="%s">%s점</span>' % ('up bad' if diff > 0 else 'down good', signed(diff))


def log_basis(logs):
    """대화 로그로 낸 수치가 어느 범위의 기록인지 한 조각으로."""
    when = '%s의 ' % logs['checked_span'] if logs['checked_span'] else ''
    return '대화 로그가 남은 %sClaude Code 세션 %s개(전체 %s개)' % (when, num(logs['sessions_with_log']), num(logs['sessions_total']))


def spark(values):
    """추이를 보여 주는 작은 막대. 마지막 구간을 진하게 칠한다."""
    if len(values) < 2:
        return ''
    w, h, gap = 120, 22, 2
    bw = (w - gap * (len(values) - 1)) / len(values)
    mx = max(values) or 1
    bars = []
    for i, v in enumerate(values):
        bh = max(2, (h - 2) * v / mx)
        bars.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="1.5" fill="%s"/>'
                    % (i * (bw + gap), h - bh, bw, bh, '#0f172a' if i == len(values) - 1 else GRAY))
    return '<svg width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-label="추이">%s</svg>' % (w, h, w, h, ''.join(bars))


def card(title, body, wide=False):
    return '<div class="chart-card%s"><div class="chart-title">%s</div>%s</div>' % (' wide' if wide else '', esc(title), body)


def bar_rows(rows):
    """rows: [(이름, 표시 값, 막대 길이 0~100, 색)]"""
    return ''.join(
        '<div class="bar-row"><div class="bar-label" title="%s">%s</div><div class="bar-track"><div class="bar-fill" style="width:%g%%;background:%s"></div></div>'
        '<div class="bar-value">%s</div></div>' % (esc(name), esc(name), max(0, min(100, pct)), color, esc(value))
        for name, value, pct, color in rows)


def stack(parts):
    """parts: [(이름, 비중, 색)]. 가로로 쌓은 막대 한 줄."""
    return '<div class="stack">%s</div>' % ''.join(
        '<div style="width:%g%%;background:%s" title="%s %g%%"></div>' % (share, color, esc(name), share) for name, share, color in parts if share > 0)


def legend(items):
    return '<p class="legend">' + ''.join('<i style="background:%s"></i>%s' % (c, esc(n)) for n, c in items) + '</p>'


def svg_bars(rows, label, series, aria, unit='', height=180, shown=None):
    """series: [(값 함수, 색)] 을 아래부터 쌓는다. 막대 위에는 합계를 쓴다. shown을 주면 그 값을 대신 쓴다."""
    w, pad_l, pad_b, pad_t = 760, 8, 26, 18
    totals = [sum(fn(r) for fn, _ in series) for r in rows]
    mx = max(totals + [0.0001])
    step = (w - pad_l) / max(len(rows), 1)
    bw = min(step * 0.6, 36)
    plot = height - pad_t - pad_b
    out = ['<line x1="%d" x2="%d" y1="%d" y2="%d" class="grid"/>' % (pad_l, w, height - pad_b, height - pad_b)]
    every = 1 if len(rows) <= 14 else 2
    for i, r in enumerate(rows):
        x = pad_l + i * step + (step - bw) / 2
        y = height - pad_b
        for fn, color in series:
            h = plot * fn(r) / mx
            y -= h
            if h > 0:   # 조각 사이에 2px 틈을 둔다
                out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="2" fill="%s"><title>%s %s%s</title></rect>'
                           % (x, y + (1 if h > 4 else 0), bw, h - 2 if h > 4 else h, color, esc(label(r)), num(round(fn(r), 1)), unit))
        if totals[i] > 0 and (len(rows) <= 16 or totals[i] == max(totals)):
            out.append('<text x="%.1f" y="%.1f" class="val" text-anchor="middle">%s</text>' % (x + bw / 2, y - 4, num(shown(r) if shown else round(totals[i], 1))))
        if i % every == 0:
            out.append('<text x="%.1f" y="%d" class="tick" text-anchor="middle">%s</text>' % (x + bw / 2, height - pad_b + 16, esc(label(r))))
    return '<svg class="chart" viewBox="0 0 %d %d" role="img" aria-label="%s">%s</svg>' % (w, height, esc(aria), ''.join(out))


def level_series():
    return [(lambda r, lv=lv: r['level_per_day'][lv], LEVEL_COLOR[lv]) for lv in LEVEL_ORDER]


def level_legend():
    return legend([(LEVEL_NAME[lv], LEVEL_COLOR[lv]) for lv in LEVEL_ORDER])


def place_label(ctx, place):
    names = [ctx['namer'].repo(r) for r in place['repos']]
    if place['level'] != 'cross' and place['repos'][0] == HOME_REPO:
        return '%s끼리' % HOME_REPO
    if place['level'] == 'cross':
        return '%s ↔ %s' % (names[0], names[1])
    return '%s 안의 %s' % (names[0], '작업 폴더 사이' if place['level'] == 'same_repo' else '같은 작업 폴더 세션 사이')


def score_buckets(ctx):
    """점수 추이에 쓰는 구간. 하루만 일한 구간은 제외한다."""
    return [w for w in ctx['breakdowns']['weekly'] if w['days'] >= 2]


LOWER_ACTIONS = 4   # 낮추는 방법에 보여 주는 할 일 수


def actions_of(ctx, limit=3):
    """유형마다 첫 액션을 먼저, 남는 자리는 둘째 액션으로 채운다."""
    pats = ctx['patterns']
    firsts = [(p, p['actions'][0]) for p in pats]
    seconds = [(p, a) for p in pats for a in p['actions'][1:]]
    return (firsts + seconds)[:limit]


def periods(ctx):
    """점수와 하루 평균을 나란히 보여 줄 구간. 긴 것부터 놓고 마지막이 가장 최근이다."""
    out = [(ctx['period_name'] or '이번 기간', ctx['core'])]
    for part in (ctx['recent'], ctx['latest']):
        if part:
            out.append((part['name'], part['core']))
    return out


# ---------- 머리말

def versus(base, cur):
    """두 구간을 견준 짧은 조각."""
    parts = []
    for key, label, unit in (('switches_per_day', '하루 전환', '번'), ('units_per_day', '하루 작업 폴더', '개')):
        if base[key]:
            parts.append('%s <b>%.1f배</b> (%s%s → %s%s)' % (label, cur[key] / base[key], num(base[key]), unit, num(cur[key]), unit))
    parts.append('한 작업 폴더에 %d분 이상 머문 시간 <b>%g%% → %g%%</b>' % (C.FOCUS_MIN, base['focus_share'], cur['focus_share']))
    return parts


def rise(base, cur, total=True):
    """점수가 달라진 이유 한 문장: 몇 점 달라졌고 어느 항목에서 달라졌는지. 차이가 작으면 빈 값."""
    diff = cur['score'] - base['score']
    if abs(diff) < C.SCORE_CHANGE_MIN:
        return ''
    rows = score.changes(base, cur)
    top = [r for r in (rows if diff > 0 else rows[::-1]) if r['diff'] * diff > 0][:2]
    head = '<b>%d점</b> %s. ' % (abs(diff), '높다' if diff > 0 else '낮다') if total else ''
    if not top:
        return head
    return '%s점수가 많이 %s 항목은 %s이다.' % (head, '오른' if diff > 0 else '내린',
                                         ', '.join('%s(%s점)' % (esc(r['name']), signed(r['diff'])) for r in top))


def hero(ctx):
    shown = periods(ctx)
    name, cur = shown[-1]
    stage, meaning = score.stage(cur['score'])
    base = ctx['baseline']
    side = ''.join('<div class="hero-side-item"><b>%d</b><span>%s · %s</span></div>' % (core['score'], esc(n), score.stage(core['score'])[0])
                   for n, core in reversed(shown[:-1]))
    lines = [('무슨 뜻인가', '%s.%s' % (meaning, chips(facts(cur))))]
    if base:
        diff = cur['score'] - base['core']['score']
        lines.append(('기준', '%s(%s)는 <b class="hl">%d점</b>이었다. 지금은 그때보다 %d점 %s. 목표는 0점이 아니라 그 점수 근처다.'
                      % (base['name'], esc(base['span']), base['core']['score'], abs(diff), '높다' if diff >= 0 else '낮다')))
        lines.append(('%s와 견주면' % base['name'], rise(base['core'], cur, total=False) + chips(versus(base['core'], cur))))
    else:
        lines.append(('기준', '0점이 목표가 아니고, 몇 점부터 피곤한지 정해진 선도 없다. 괜찮았던 때를 정하면 그때 점수가 기준선이 된다.'))
        if len(shown) > 1:
            lines.append(('%s 평균과 견주면' % esc(shown[0][0]), rise(shown[0][1], cur) + chips(versus(shown[0][1], cur))))
    f = ctx['followup']
    if f:
        lines.append(('지난 점검 뒤', '%s 점검에서 정한 목표 %d개 중 <b>%d개</b>에 닿았다. 점수는 그때 %d점, 그 뒤 일한 날 %d일은 %d점이다. <a class="see-more" href="#section-followup">목표별로 보기 →</a>'
                      % (esc(f['day']), len(f['rows']), sum(r['status'] == 'reached' for r in f['rows']), f['check']['score'], f['core']['active_days'], f['core']['score'])))
    todo = actions_of(ctx, 2)
    if todo:
        lines.append(('피로도를 낮추려면', '%s. <a class="see-more" href="#section-p4">낮추는 방법 →</a>' % ', '.join(esc(a['title']) for _p, a in todo)))
    return '''<div class="hero-card"><div class="hero-title">당신의 피로도 점수는</div>
<div class="hero"><div class="hero-main"><span class="hero-num">%d</span><span class="hero-of">/ 100</span></div>
<div class="hero-what"><div class="hero-stage">%s</div><div class="hero-when">%s</div></div>
<div class="hero-side">%s</div></div>
<dl class="hero-lines">%s</dl></div>''' % (cur['score'], stage, esc(name), side, ''.join('<dt>%s</dt><dd>%s</dd>' % line for line in lines))


STATS = (('switches_per_day', '하루 전환', '번'), ('units_per_day', '하루 작업 폴더', '개'),
         ('sessions_per_day', '하루 세션', '개'), ('hours_per_day', '하루 사용 시간', '시간'), ('night_hours_per_day', '하루 밤 작업', '시간'))


def stats_row(ctx):
    name, core = periods(ctx)[-1]   # 가장 최근 구간을 보여 준다
    return '<div class="stats-row">%s</div>' % ''.join(
        '<div class="stat"><div class="stat-value">%s<small> %s</small></div><div class="stat-label">%s (%s)</div></div>' % (num(core[key]), unit, label, esc(name))
        for key, label, unit in STATS)


# ---------- 점수

def chips(parts):
    return '<div class="facts">%s</div>' % ''.join('<span class="fact">%s</span>' % part for part in parts)


def facts(m):
    """그 점수가 실제로 어떤 하루였는지 짧은 조각으로."""
    first = '<b>%s분</b>에 한 번 세션을 옮김' % num(m['minutes_per_switch']) if m['minutes_per_switch'] else '세션을 옮기지 않음'
    return [first, '하루 전환 <b>%s번</b>' % num(m['switches_per_day']), '하루 작업 폴더 <b>%s개</b>' % num(m['units_per_day']),
            '한 작업 폴더에 %d분 이상 머문 시간 <b>%g%%</b>' % (C.FOCUS_MIN, m['focus_share'])]


def sec_score(ctx):
    shown = periods(ctx)
    colors = [GRAY_DARK, BLUE, ORANGE][-len(shown):]
    marks = [(name, core, colors[i]) for i, (name, core) in enumerate(shown)]
    if ctx['baseline']:
        marks.insert(0, ('%s (%s)' % (ctx['baseline']['name'], ctx['baseline']['span']), ctx['baseline']['core'], GREEN))
    cur_name, cur, cur_color = marks[-1]

    # 눈금과 그 아래 구간 설명. 내 점수가 어느 구간에 있는지 구간 안에 적는다
    series = [w['score'] for w in score_buckets(ctx)]
    band = ''
    if len(series) >= 2:
        band = '<div class="range" style="left:%d%%;width:%d%%" title="%s별 점수 범위"></div>' % (min(series), max(series) - min(series), ctx['bucket'])
    dots = ''.join('<div class="mark" style="left:%d%%;background:%s"><span>%d</span></div>' % (core['score'], color, core['score']) for _n, core, color in marks)
    ticks = ''.join('<div class="tick" style="left:%d%%">%d</div>' % (v, v) for v in C.SCORE_LEVELS)
    edges = [0] + [min(b, 100) for b, _n, _m in C.SCORE_STAGES]
    tiles = []
    for i, (_below, name, meaning) in enumerate(C.SCORE_STAGES):
        lo, hi = edges[i], edges[i + 1]
        inside = [(n, core, color) for n, core, color in marks if score.stage(core['score'])[0] == name]
        who = ''.join('<div class="who"><i style="background:%s"></i>%s <b>%d점</b></div>' % (color, esc(n), core['score']) for n, core, color in inside)
        tiles.append('<div class="stg%s" style="width:%g%%"><div class="stg-range">%d~%d점</div><div class="stg-name">%s</div><div class="stg-mean">%s</div>%s</div>'
                     % (' on' if any(core is cur for _n, core, _c in inside) else '', hi - lo, lo, hi if hi >= 100 else hi - 1, name, meaning, who))
    range_note = '눈금의 회색 띠는 %s별 점수 범위(%d~%d점)다. ' % (ctx['bucket'], min(series), max(series)) if len(series) >= 2 else ''

    # 항목마다 한 줄: 0점과 20점이 되는 하루, 구간별 내 수치, 가장 최근 구간은 막대로
    zero, full = score.reference(C.SCORE_LEVELS[0]), score.reference(C.SCORE_LEVELS[-1])
    per = [{i['id']: i for i in score.items(core)} for _n, core, _c in marks]
    order = sorted(range(len(C.SCORE_ITEMS)), key=lambda k: -per[-1][C.SCORE_ITEMS[k][0]]['points'])
    moved = {r['id']: r['diff'] for r in score.changes(marks[0][1], cur)} if len(marks) > 1 else None   # 가장 앞 구간과 견준 차이
    versus_name = ctx['baseline']['name'] if ctx['baseline'] else marks[0][0]
    head = '<tr><th>항목</th>%s<th>%s</th>%s</tr>' % (''.join('<th class="n hide-s">%s</th>' % esc(n) for n, _c, _col in marks[:-1]), esc(cur_name),
                                                    '<th class="n hide-s">%s 대비</th>' % esc(versus_name) if moved else '')
    rows = []
    for k in order:
        item_id, name = C.SCORE_ITEMS[k][0], C.SCORE_ITEMS[k][1]
        past = ''.join('<td class="n hide-s">%s<br><small>%s점</small></td>' % (esc(p[item_id]['value']), num(p[item_id]['points'])) for p in per[:-1])
        last = per[-1][item_id]
        bar = '<div class="pt"><b>%s</b><div class="bar-track"><div class="bar-fill" style="width:%g%%;background:%s"></div></div><span>%s / %d점</span></div>' % (
            esc(last['value']), 100.0 * last['points'] / last['max'], cur_color, num(last['points']), last['max'])
        over = '<small>기준 %s %s</small>' % (esc(last['full']), '초과' if last['rising'] else '미만') if last['capped'] else ''
        rows.append('<tr><td><b>%s</b><br><small>0점 %s · %d점 %s</small></td>%s<td class="ptcell">%s%s</td>%s</tr>'
                    % (esc(name), esc(zero[k]), C.SCORE_ITEM_MAX, esc(full[k]), past, bar, over,
                       '<td class="n hide-s">%s</td>' % moved_by(moved[item_id]) if moved else ''))
    total = '<tr class="key"><td>합계</td>%s<td><b>%d점</b> · %s</td>%s</tr>' % (
        ''.join('<td class="n hide-s">%d점</td>' % core['score'] for _n, core, _c in marks[:-1]), cur['score'], score.stage(cur['score'])[0],
        '<td class="n hide-s">%s점</td>' % signed(cur['score'] - marks[0][1]['score']) if moved else '')
    reading = ['다섯 항목을 %d점씩 더한다.' % C.SCORE_ITEM_MAX, '점수가 큰 항목부터 놓았다.']
    if any(i['capped'] for i in per[-1].values()):
        reading.append('기준을 넘은 항목은 %d점에서 멈추고, 넘은 만큼은 점수에 들어가지 않는다.' % C.SCORE_ITEM_MAX)
    reading.append('전환 기록으로 계산한 값이고, 느끼는 피로를 잰 값은 아니다.')
    return '''<h2 id="section-score">점수 읽는 법</h2>
<div class="chart-card"><div class="chart-title">점수가 말하는 일하는 방식</div>
<div class="scale"><div class="track"></div>%s%s%s</div>
<div class="stgs">%s</div>
<p class="legend">%s구간 이름은 좋고 나쁨이 아니라 일하는 방식이다. 0점이 목표가 아니다.</p></div>
<div class="chart-card"><div class="chart-title">%s %d점은 이렇게 나왔다</div>
<table class="pts">%s%s%s</table>
<p class="legend">%s</p></div>''' % (
        band, dots, ticks, ''.join(tiles), range_note, esc(cur_name), cur['score'], head, ''.join(rows), total, ' '.join(reading))


# ---------- 문제, 공감

def sec_problem(ctx):
    v = C.VIDEO
    areas = (('끝내지 못한 일이 머리에 남는다', '하던 일을 두고 다른 일로 넘어가면 주의의 일부가 앞의 일에 남는다. 마감이 가까울수록 심하다.'),
             ('맡긴 만큼 판단할 일이 늘어난다', '코드는 AI가 쓰지만 이대로 내보내도 되는지는 내가 정한다. 다섯 개를 돌리면 책임질 일도 다섯 개다.'),
             ('깊이 파는 일이 빨리 오가는 일로 바뀐다', '여러 세션을 돌리면 한 가지를 오래 붙잡는 것보다 맥락을 빨리 넘나드는 것이 일이 된다.'))
    return '''<h2 id="section-problem">AI가 코딩을 해 주는데 왜 더 피곤한가</h2>
<p class="section-intro">출처: %s 「%s」 %s · 2의 장면과 4의 기본 방법도 여기서 가져왔다.</p>
<div class="project-areas">%s</div>''' % (esc(v['channel']), esc(v['title']), esc(v['url']), ''.join(
        '<div class="project-area"><div class="area-name">%s</div><div class="area-desc">%s</div></div>' % a for a in areas))


def sec_empathy(ctx):
    m, logs = ctx['core'], ctx['logs']
    d = ctx['deltas'].get('focus_hours_per_day')
    scenes = [
        ('탭 다섯 개를 띄워 놓고 일한다', '동시에 연 세션 평균 %s개' % num(m['avg_open']), '가장 많을 때 %d개' % m['peak_open']),
        ('세 번째, 네 번째 탭으로 갔다가 알림이 오면 첫 번째로 돌아간다', '하루 %s번 세션을 옮긴다' % num(m['switches_per_day']),
         '그중 %g%%는 %d분 안에 떠났던 세션으로 돌아온다' % (m['switch_back_share'], C.RETURN_MIN) if m['switches'] else ''),
    ]
    if logs and logs['left_run_median_s'] is not None:
        scenes.append(('기다리는 10분이 아까워서 세션을 하나 더 띄운다', '전환의 %g%%가 AI 실행이 끝나기 전' % logs['unfinished_share'],
                       '그중 %g%%는 떠난 뒤 %d분 안에 실행이 끝났다' % (logs['left_soon_share'], C.SOON_MIN)))
        scenes.append(('돌아가면 스크롤을 올려 내가 뭘 시켰는지 다시 읽는다', '응답 뒤 10분 넘게 놓아 둔 경우 %g%%' % logs['wait_over10'],
                       '다시 입력하기까지 중앙값 %s' % dur(logs['wait_median_s'])))
        scenes.append(('결국 내가 판단하고 그 결과까지 책임진다', 'AI가 하루 %s번 파일을 고친다' % num(logs['edits_per_day']), '이 기간 PR %s개' % num(logs['prs'])))
    scenes.append(('결과물은 많은데 모래성을 쌓는 느낌이 든다', '한 작업 폴더에 %d분 이상 머문 시간 하루 %s시간' % (C.FOCUS_MIN, num(m['focus_hours_per_day'])),
                   '직전 기간 %s시간' % num(d['before']) if d else '사용 시간의 %g%%' % m['focus_share']))
    scenes.append(('오후 서너 시간이면 머리가 너무 피곤하다', 'AI 도구 사용 하루 %s시간' % num(m['hours_per_day']),
                   '그중 밤(%d시~%d시) %s시간' % (ctx['night'][0], ctx['night'][1], num(m['night_hours_per_day']))))
    rows = ''.join('<tr><td class="q">“%s”</td><td class="me"><b>%s</b><small>%s</small></td></tr>' % (esc(q), esc(big), esc(sub)) for q, big, sub in scenes)
    partial = ''
    if logs and logs['sessions_with_log'] < logs['sessions_total'] * 0.8:
        partial = '<p class="legend">AI 실행과 파일 수정에 관한 줄은 %s 기준이다.</p>' % log_basis(logs)
    return '''<h2 id="section-empathy">익숙한 장면과 내 기록</h2>
<div class="chart-card"><table class="scene"><tr><th>장면</th><th>내 기록 (%s)</th></tr>%s</table>%s</div>''' % (
        esc(ctx['period_name'] or '이번 기간'), rows, partial)


# ---------- 나의 패턴

OVERVIEW = (
    ('switches_per_day', '세션 전환', '번'),
    ('switches_per_hour', '사용 시간당 전환', '번'),
    ('units_per_day', '다룬 작업 폴더', '개'),
    ('repos_per_day', '다룬 프로젝트', '개'),
    ('sessions_per_day', '연 세션', '개'),
    ('hours_per_day', 'AI 도구 사용 시간', '시간'),
    ('focus_hours_per_day', '한 작업 폴더(워크트리)에 %d분 이상 머문 시간' % C.FOCUS_MIN, '시간'),
    ('night_hours_per_day', '밤 작업', '시간'),
)


def sec_overview(ctx):
    m, has_cmp, shown = ctx['core'], bool(ctx['deltas']), periods(ctx)
    buckets = score_buckets(ctx)
    show_spark = len(buckets) >= 2
    rows = []
    for key, label, unit in OVERVIEW:
        if key == 'night_hours_per_day':
            label = '밤 작업 (%d시~%d시)' % ctx['night']
        cells = '<td>%s</td>' % esc(label) + ''.join('<td class="n"><b>%s</b>%s</td>' % (num(core[key]), unit) for _n, core in shown)
        if has_cmp:
            d = ctx['deltas'].get(key)
            cells += '<td class="n">%s</td><td>%s</td>' % ('%s%s' % (num(d['before']), unit) if d else '-', change(ctx, key))
        if show_spark:
            cells += '<td class="hide-s">%s</td>' % spark([w[key] for w in buckets])
        rows.append('<tr%s>%s</tr>' % (' class="key"' if key == OVERVIEW[0][0] else '', cells))
    head = '<th>하루 평균</th>' + ''.join('<th class="n">%s</th>' % esc(name) for name, _c in shown)
    if has_cmp:
        head += '<th class="n">직전 기간</th><th>변화</th>'
    if show_spark:
        head += '<th class="hide-s">%s별 추이 (%s → %s)</th>' % (ctx['bucket'], esc(buckets[0]['label']), esc(buckets[-1]['label']))
    return '''<h2 id="section-overview">하루 평균</h2>
<div class="chart-card"><table><tr>%s</tr>%s</table>
<p class="legend">일한 날(입력이 있었던 날) %d일 기준이다.</p></div>''' % (head, ''.join(rows), m['active_days'])


def sec_places(ctx):
    m, places = ctx['core'], ctx['breakdowns']['places']
    if not places:
        return ''
    top = places[0]
    mx_level = max(m['level_per_day'].values()) or 1
    levels = bar_rows([(LEVEL_NAME[lv], '%s번' % num(m['level_per_day'][lv]), m['level_per_day'][lv] / mx_level * 100, LEVEL_COLOR[lv]) for lv in LEVEL_ORDER])
    spots = bar_rows([(place_label(ctx, p), '%s번' % num(p['per_day']), p['count'] / places[0]['count'] * 100, LEVEL_COLOR[p['level']]) for p in places])
    return '''<h2 id="section-places">전환이 생기는 곳</h2>
<p class="take">전환은 주로 <b>%s</b>에서 생긴다. 하루 %s번, 전체의 %g%%다.</p>
%s%s
<p class="section-intro">전환의 <b>%g%%</b>는 떠났던 세션으로 %d분 안에 돌아온다. %g%%는 그다음 전환에서 원래 세션으로 돌아갔다.</p>
<p class="section-intro">전환의 %g%%는 앞 세션에 입력하고 1분 안에 일어난다. 전환 간격 중앙값은 %s이다.</p>''' % (
        esc(place_label(ctx, top)), num(top['per_day']), top['share'],
        card('전환 종류 (하루 %s번)' % num(m['switches_per_day']), levels, wide=True),
        card('전환이 많은 곳 (하루)', spots + level_legend(), wide=True),
        m['switch_back_share'], C.RETURN_MIN, m['switch_bounce_share'],
        m['switch_under60'], dur(m['switch_median_s']))


def sec_projects(ctx):
    repos, namer = ctx['breakdowns']['repos'], ctx['namer']
    top, shown = repos[0], repos[:6]
    rows = ''.join('<tr><td>%s</td><td class="n"><b>%g%%</b></td><td class="n">%d개</td><td class="n">%d개</td><td class="n">%d일</td></tr>'
                   % (esc(namer.repo(r['repo'])), r['share'], r['units'], r['sessions'], r['days']) for r in shown)
    rest = '<p class="legend">입력이 적은 프로젝트 %d개는 제외했다.</p>' % (len(repos) - len(shown)) if len(repos) > len(shown) else ''
    return '''<h2 id="section-projects">프로젝트별</h2>
<p class="take">입력의 <b>%g%%</b>가 %s에 있다. 이 프로젝트에서 작업 폴더 %d개를 썼다.</p>
<div class="chart-card"><table><tr><th>프로젝트</th><th class="n">입력 비중</th><th class="n">작업 폴더</th><th class="n">세션</th><th class="n">일한 날</th></tr>%s</table>%s</div>''' % (
        top['share'], esc(namer.repo(top['repo'])), top['units'], rows, rest)


def sec_tools(ctx):
    t = ctx['tools']
    if len(t['rows']) < 2:
        return ''
    name = lambda r: ctx['tool_names'].get(r['tool'], r['tool'])
    rows = ''.join('<tr><td><b>%s</b></td><td class="n">%d달</td><td class="n">%d일</td><td class="n">%s번</td><td class="n">%s개</td><td class="n">%s시간</td><td class="n">%g%%</td></tr>'
                   % (esc(name(r)), r['months'], r['days'], num(r['prompts_per_day']), num(r['sessions_per_day']), num(r['hours_per_day']), r['share']) for r in t['rows'])
    return '''<h2 id="section-tools">도구별 사용</h2>
<p class="take">도구 사이를 오간 전환은 하루 <b>%s번</b>이다.</p>
<div class="chart-card"><table><tr><th>도구</th><th class="n">쓴 달</th><th class="n">쓴 날</th><th class="n">하루 입력</th><th class="n">하루 세션</th><th class="n">하루 사용 시간</th><th class="n">입력 비중</th></tr>%s</table>
<p class="legend">도구마다 그 도구를 쓴 날만 놓고 낸 하루 평균이다. 입력한 날이 %d일 미만인 달은 제외했다.</p></div>''' % (
        num(t['between_per_day']), rows, C.USED_MONTH_MIN_DAYS)


def sec_weekly(ctx):
    weekly = ctx['breakdowns']['weekly']
    if len(weekly) < 2:
        return ''
    full = [w for w in weekly if w['days'] >= 3] or weekly
    top_score = max(w['score'] for w in full)
    hi, lo = max(full, key=lambda w: w['switches_per_day']), min(full, key=lambda w: w['switches_per_day'])
    rows = ''.join(
        '<tr%s><td>%s</td><td class="n">%d일</td><td class="n"><b>%d점</b></td><td class="n">%s번</td><td class="n">%s개</td><td class="n">%s개</td><td class="n">%s시간</td><td class="n">%s시간</td></tr>'
        % (' class="me"' if w['score'] == top_score else '', w['label'], w['days'], w['score'], num(w['switches_per_day']), num(w['units_per_day']), num(w['repos_per_day']), num(w['hours_per_day']), num(w['night_hours_per_day']))
        for w in weekly)
    unit = ctx['bucket']
    chart = svg_bars(score_buckets(ctx) or weekly, lambda r: r['label'], level_series(), '하루 평균 전환 추이', '번', shown=lambda r: r['switches_per_day'])
    return '''<h2 id="section-weekly">%s별 추이</h2>
<p class="take">하루 전환이 가장 많은 %s는 <b>%s</b> (%s번), 가장 적은 %s는 %s (%s번)이다.</p>
%s
<div class="chart-card"><table><tr><th>%s</th><th class="n">일한 날</th><th class="n">점수</th><th class="n">하루 전환</th><th class="n">작업 폴더</th><th class="n">프로젝트</th><th class="n">사용 시간</th><th class="n">밤 작업</th></tr>%s</table>
<p class="legend">일한 날 하루 평균이다. 색칠한 줄은 점수가 가장 높은 구간이다. 하루만 일한 구간은 그래프에서 제외했다.</p></div>''' % (
        unit, unit, hi['label'], num(hi['switches_per_day']), unit, lo['label'], num(lo['switches_per_day']),
        card('하루 평균 전환 (번)', chart + level_legend()), unit, rows)


def sec_trend(ctx):
    trend = ctx['trend']
    if not trend or len(trend) < 3 or ctx['bucket'] == '월':
        return ''
    a, b = trend[0], trend[-1]
    label = lambda r: r['label']
    return '''<h2 id="section-trend">월별 추이</h2>
<p class="take">하루 전환은 %s %s번에서 %s <b>%s번</b>이 됐다. 하루에 다룬 작업 폴더는 %s개에서 <b>%s개</b>가 됐다.</p>
%s<div class="charts-row">%s%s</div>''' % (
        a['label'], num(a['switches_per_day']), b['label'], num(b['switches_per_day']), num(a['units_per_day']), num(b['units_per_day']),
        card('하루 평균 전환 (번)', svg_bars(trend, label, level_series(), '월별 하루 평균 전환', '번', shown=lambda r: r['switches_per_day']) + level_legend()),
        card('하루에 다룬 작업 폴더 (개)', svg_bars(trend, label, [(lambda r: r['units_per_day'], BLUE)], '월별 하루 작업 폴더', '개', height=150)),
        card('한 작업 폴더에 %d분 이상 머문 시간 (하루, 시간)' % C.FOCUS_MIN, svg_bars(trend, label, [(lambda r: r['focus_hours_per_day'], BLUE)], '월별 머문 시간', '시간', height=150)))


# ---------- 해결

def video_remedies(ctx):
    m, logs = ctx['now']['core'], ctx['now']['logs']
    rows = [
        ('세션을 두세 개만 띄운다', '%d개 이상 열어 둔 시간' % C.SESSION_CAP, '%g%%' % m['open_3plus']),
        ('떠나기 전에 돌아와서 볼 것을 한 줄 적는다', '한 번 입력하고 바로 떠난 경우', '%g%%' % m['run1_share']),
    ]
    if logs:
        rows.append(('"잘 되네"에서 멈추지 않고 왜 그렇게 고쳤는지 본다', 'AI의 파일 수정', '하루 %s번' % num(logs['edits_per_day'])))
    body = ''.join('<tr><td><b>%s</b></td><td>%s</td><td class="n"><b>%s</b></td></tr>' % (esc(a), esc(b), esc(c)) for a, b, c in rows)
    return card('기본 방법과 지금 내 숫자', '<table><tr><th>방법</th><th>내 기록에서 볼 숫자</th><th class="n">%s</th></tr>%s</table>' % (esc(ctx['now'].get('name') or '지금'), body))


# 지난 목표와 견준 상태를 보여 주는 색과 말
GOAL_STATUS = {'reached': ('good', '목표 도달'), 'closer': ('good', '가까워짐'), 'farther': ('bad', '멀어짐'),
               'same': ('flat', '비슷함'), 'unknown': ('flat', '확인 못 함')}


def sec_followup(ctx):
    """지난 점검에서 정한 목표와 그 뒤의 수치. 견줄 점검이 없으면 빈 값."""
    f = ctx['followup']
    if not f:
        return ''
    check, after = f['check'], f['core']
    rows = ''.join('<tr><td><b>%s</b><br><small>%s</small></td><td class="n hide-s">%s</td><td class="n">%s</td><td class="n"><b>%s</b><br><span class="%s">%s</span></td></tr>'
                   % ((esc(r['title']), esc(r['watch']), esc(r['label'] % r['then']), esc(r['label'] % r['target']),
                       esc(r['label'] % r['now']) if r['now'] is not None else '') + GOAL_STATUS[r['status']]) for r in f['rows'])
    total = '<tr class="key"><td>피로도 점수</td><td class="n hide-s">%d점</td><td class="n"></td><td class="n"><b>%d점</b><br>%s</td></tr>' % (
        check['score'], after['score'], moved_by(after['score'] - check['score']))
    body = '''<table><tr><th>할 일</th><th class="n hide-s">그때</th><th class="n">목표</th><th class="n">그 뒤</th></tr>%s%s</table>
<p class="legend">그때는 %s 평균이고, 그 뒤는 %s 중 일한 날 %d일의 평균이다.%s</p>''' % (
        rows, total, esc(check['basis']), esc(f['span']), after['active_days'],
        ' 날이 적어 하루 이틀에 따라 크게 움직인다.' if after['active_days'] < C.FOLLOWUP_FEW_DAYS else '')
    return '<div id="section-followup">%s</div>' % card('%s 점검에서 정한 목표와 그 뒤' % f['day'], body, wide=True)


def sec_lower(ctx):
    """피로도를 낮추는 방법: 점수가 큰 항목, 내 기록에서 고른 할 일, 누구나 해 볼 기본 방법."""
    now = ctx['now']['core']
    biggest = sorted(score.items(now), key=lambda i: -i['points'])[:2]
    goal = ''
    if ctx['baseline']:
        goal = ' 목표는 %s의 <b>%d점</b> 근처다.' % (ctx['baseline']['name'], ctx['baseline']['core']['score'])
    take = '%s %d점 중 큰 항목은 %s다. 이것부터 낮춘다.' % (
        esc(ctx['now'].get('name') or '지금'), now['score'],
        ', '.join('<b>%s</b>(%s, %s점)' % (esc(i['name']), esc(i['value']), num(i['points'])) for i in biggest))
    cards = ''.join('''<div class="feature-card"><div class="feature-title">%d. %s</div><div class="feature-oneliner">%s</div>
<div class="feature-why">근거: %s</div><span class="goal">%s <b>%s</b> → <b>%s</b></span></div>'''
                    % (n, esc(a['title']), esc(a['how']), esc(p['evidence']), esc(a['watch']), esc(a['now']), esc(a['target']))
                    for n, (p, a) in enumerate(actions_of(ctx, LOWER_ACTIONS), 1))
    kept = ' 이 목표는 내 컴퓨터(%s)에 적어 두고, 다음 점검에서 그 뒤의 수치와 나란히 보여 준다.' % esc(ctx['goals_path']) if ctx['goals_path'] else ''
    return '''<p class="take" id="section-lower">%s%s</p>
<div class="features-section">%s</div>
<p class="section-intro">두 개만 골라 2~4주 해 보고 다시 점검한다.%s</p>
%s''' % (take, goal, cards, kept, video_remedies(ctx))


# ---------- 더 보기

def sec_leave(ctx):
    m, logs = ctx['core'], ctx['logs']
    kinds = [k for k in ('short', 'medium', 'long', 'slash') if m['by_kind'][k]['n']]
    if not kinds:
        return ''
    most = max(kinds, key=lambda k: m['by_kind'][k]['switch_prob'])
    if logs and logs['left_run_median_s'] is not None:
        take = '전환의 <b>%g%%</b>는 AI 실행이 끝나기 전에 일어난다. 그중 <b>%g%%</b>는 떠난 뒤 %d분 안에 실행이 끝났다. 떠난 뒤 남은 실행 시간은 중앙값 %s다.' % (
            logs['unfinished_share'], logs['left_soon_share'], C.SOON_MIN, dur(logs['left_remain_median_s']))
    else:
        take = '%s 뒤에 다른 세션으로 가는 비율이 <b>%g%%</b>로 가장 높다.' % (KIND_NAME[most].split(' (')[0], m['by_kind'][most]['switch_prob'])
    basis = ' AI 실행에 관한 수치는 %s에서 확인한 전환 %s번으로 냈다. 이 기간 전환의 %g%%다.' % (
        log_basis(logs), num(logs['switches_checked']), logs['checked_share']) if logs else ''
    run = (logs or {}).get('run_by_kind', {})
    rows = ''.join(
        '<tr><td>%s</td><td class="n">%g%%</td><td class="n"><b>%g%%</b></td><td class="n">%s</td></tr>'
        % (KIND_NAME[k], m['by_kind'][k]['share'], m['by_kind'][k]['switch_prob'], dur(run.get(k, {}).get('median_s')))
        for k in kinds)
    return '''<h2 id="section-leave">언제 떠나나</h2>
<p class="take">%s</p>
<div class="chart-card"><table><tr><th>입력 종류</th><th class="n">입력 중 비중</th><th class="n">바로 다른 세션으로 간 비율</th><th class="n">AI 실행 시간</th></tr>%s</table>
<p class="legend">입력 내용은 읽지 않고 길이로만 나눴다. AI 실행 시간은 중앙값이다.%s</p></div>''' % (take, rows, basis)


def sec_focus(ctx):
    m = ctx['core']
    share = m['open_share']
    names = ('1개', '2개', '3개', '4개', '5개 이상')
    parts = [(names[i], share[str(i + 1)], OPEN_RAMP[i]) for i in range(5)]
    return '''<h2 id="section-focus">한 작업 폴더(워크트리)에 머문 시간</h2>
<p class="take">다른 작업 폴더에 입력하지 않고 %d분 이상 머문 시간은 하루 <b>%s시간</b>이다. 사용 시간의 %g%%다.</p>
%s''' % (C.FOCUS_MIN, num(m['focus_hours_per_day']), m['focus_share'],
         card('동시에 열어 둔 세션 수별 시간 비중 (평균 %s개, 최대 %d개)' % (num(m['avg_open']), m['peak_open']),
              stack(parts) + legend([('%s %g%%' % (n, s), c) for n, s, c in parts])))


def sec_hours(ctx):
    m, night = ctx['core'], ctx['night']
    is_night = lambda h: h >= night[0] or h < night[1]
    chart = svg_bars(ctx['breakdowns']['hourly'], lambda r: str(r['hour']),
                     [(lambda r: 0 if is_night(r['hour']) else r['active_hours'], GRAY), (lambda r: r['active_hours'] if is_night(r['hour']) else 0, ORANGE)],
                     '시간대별 사용 시간', '시간')
    return '''<h2 id="section-hours">시간대</h2>
<p class="take">밤(%d시~%d시) 작업은 하루 <b>%s시간</b>이다. 주말에 일한 날은 %d일이다.</p>
%s
<div class="chart-card"><table><tr><th>항목</th><th class="n">값</th></tr>
<tr><td>하루 AI 도구 사용 시간</td><td class="n">%s시간 (첫 입력부터 마지막 입력까지는 %s시간)</td></tr>
<tr><td>%d분 넘게 쉬지 않고 이어진 가장 긴 구간</td><td class="n">%s</td></tr>
<tr><td>가장 길게 연달아 일한 날</td><td class="n">%d일</td></tr></table>
<p class="legend">직접 입력한 시각 기준이다. loop나 예약 실행처럼 AI가 혼자 돈 시간은 들어가지 않는다.</p></div>''' % (
        night[0], night[1], num(m['night_hours_per_day']), m['weekend_days'],
        card('시간대별 AI 도구 사용 시간 (기간 합계, 시간)', chart + legend([('%d시~%d시' % night, ORANGE), ('그 외', GRAY)])),
        num(m['hours_per_day']), num(m['day_span_median_h']), C.BREAK_MIN, dur(m['longest_stretch_min'] * 60), m['longest_streak_days'])


def sec_review(ctx):
    logs = ctx['logs']
    if not logs:
        return ''
    return '''<h2 id="section-review">확인할 양</h2>
<p class="take">AI가 하루 <b>%s번</b> 파일을 고쳤다.</p>
<div class="chart-card"><table><tr><th>기간 합계</th><th class="n">값</th></tr>
<tr><td>AI의 파일 수정</td><td class="n">%s번 (파일 %s개)</td></tr>
<tr><td>연결된 PR</td><td class="n">%s개</td></tr>
<tr><td>서브에이전트 실행</td><td class="n">%s번</td></tr></table>
<p class="legend">%s 기준이다.</p></div>''' % (
        num(logs['edits_per_day']), num(logs['edits']), num(logs['files_edited']), num(logs['prs']), num(logs['agents']), log_basis(logs))


def sec_notes(ctx):
    logs = ctx['logs']
    log_line = '%s로 계산했다.' % log_basis(logs) if logs else '이 기간에는 남은 대화 로그가 없어 계산하지 못했다.'
    return '''<div class="footnote"><ul>
<li><b>기준</b> %s에 직접 입력한 기록만 센다. 입력 내용은 읽지 않고 시각, 세션, 작업 폴더, 글자 수만 썼다. 하루 평균은 일한 날 기준이다.</li>
<li><b>세션 전환</b> %d분 안에 다른 세션에 입력한 경우. <b>작업 폴더</b>는 워크트리 하나를 말하고, 워크트리를 쓰지 않으면 프로젝트 폴더다.</li>
<li><b>AI 도구 사용 시간</b> 직접 입력하며 쓴 시간이다. 입력 간격이 %d분 이하이면 이어서 쓴 것으로 본다. 회의나 다른 도구에서 일한 시간은 들어가지 않아 근무 시간보다 짧다.</li>
<li><b>AI 실행, 확인할 양</b> %s</li>
<li><b>빠진 것</b> 그 밖의 AI 도구, 브라우저, 메신저, 회의로 생긴 전환.</li>
%s<li>이 수치로 주의력 특성(ADHD 등)은 판단할 수 없다.</li></ul></div>''' % (
        ', '.join(ctx['tool_names'].get(r['tool'], r['tool']) for r in ctx['tools']['rows']), C.GAP.seconds // 60, C.GAP.seconds // 60, log_line, ctx['extra_notes'])


def part(no, title, sub):
    return lambda ctx: '<div class="part" id="section-p%d"><span>%d</span><b>%s</b><em>%s</em></div>' % (no, no, title, sub)


# (섹션 함수, 바로가기에 쓰는 이름). 이름이 없으면 바로가기에 넣지 않는다.
SECTIONS = {
    'score': (sec_score, '점수 읽는 법'),
    'p1': (part(1, '문제', '피로가 생기는 세 가지 이유'), '1 문제'), 'p2': (part(2, '공감', '내 기록에서도 같은 장면이 보이는가'), '2 공감'),
    'p3': (part(3, '나의 패턴', '어디서, 얼마나, 언제부터'), '3 나의 패턴'), 'p4': (part(4, '피로도를 낮추려면', '무엇부터 바꿀까'), '4 피로도를 낮추려면'),
    'problem': (sec_problem, None), 'empathy': (sec_empathy, None),
    'overview': (sec_overview, None), 'places': (sec_places, None), 'projects': (sec_projects, None),
    'tools': (sec_tools, None), 'weekly': (sec_weekly, None), 'trend': (sec_trend, None), 'review': (sec_review, None),
    'followup': (sec_followup, None), 'lower': (sec_lower, None),
    'more': (lambda ctx: '<h2 class="divider" id="section-more">자세한 수치</h2>', '자세한 수치'),
    'leave': (sec_leave, None), 'focus': (sec_focus, None), 'hours': (sec_hours, None), 'notes': (sec_notes, None),
}
# 모든 관점이 점수, 문제, 공감, 나의 패턴, 낮추는 방법 순서를 따른다. 관점에 따라 나의 패턴과 뒤쪽 자세한 수치만 달라진다.
_OPEN = ('score', 'p1', 'problem', 'p2', 'empathy', 'p3', 'overview')
_SOLVE = ('p4', 'followup', 'lower')
PRESETS = {
    'all': _OPEN + ('places', 'projects', 'tools', 'weekly', 'trend') + _SOLVE + ('more', 'leave', 'focus', 'hours', 'notes'),
    'switching': _OPEN + ('places', 'weekly', 'trend') + _SOLVE + ('more', 'leave', 'focus', 'notes'),
    'workload': _OPEN + ('projects', 'tools', 'places', 'review', 'weekly', 'trend') + _SOLVE + ('notes',),
    'hours': _OPEN + ('hours', 'weekly', 'trend') + _SOLVE + ('notes',),
}
FOCUS_TITLE = {'all': '전체', 'switching': '전환', 'workload': '업무량', 'hours': '근무 시간'}


def build(ctx):
    m = ctx['core']
    parts = [(name, SECTIONS[name][0](ctx)) for name in PRESETS[ctx['focus']]]
    cut = next((i for i, (name, _b) in enumerate(parts) if name == 'more'), None)
    if cut is not None:   # 구분선 뒤의 섹션은 작게 보이도록 묶는다
        tail = [(n, b) for n, b in parts[cut + 1:] if n != 'notes']
        parts = parts[:cut + 1] + [('tail', '<div class="more">%s</div>' % ''.join(b for _n, b in tail))] + [(n, b) for n, b in parts[cut + 1:] if n == 'notes']
    nav = ''.join('<a href="#section-%s">%s</a>' % (name, SECTIONS[name][1]) for name, body in parts if body and name in SECTIONS and SECTIONS[name][1])
    tools = ', '.join(ctx['tool_names'].get(r['tool'], r['tool']) for r in ctx['tools']['rows'])
    subtitle = ' · '.join(x for x in ('세션 전환 점검 (%s)' % FOCUS_TITLE[ctx['focus']], ctx['period_name'],
                                      '%s ~ %s' % (ctx['start_label'], ctx['end_label']), '일한 날 %d일' % m['active_days'], tools) if x)
    return '''<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>세션 전환 점검 · %s ~ %s</title><style>%s</style></head><body><div class="container">
<h1>AI가 일을 대신하는데 왜 더 피곤할까</h1>
<p class="subtitle">%s</p>
%s<nav class="nav-toc">%s</nav>%s
%s</div></body></html>''' % (ctx['start_label'], ctx['end_label'], CSS, esc(subtitle), hero(ctx), nav, stats_row(ctx),
                              ''.join(body for _name, body in parts))
