#!/usr/bin/env python3
"""세션 전환 점검 실행. 파이썬 표준 라이브러리만 쓴다.

예: python3 run.py --from 2026-11-01 --to 2026-12-20 --focus all --names real --format pdf
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from switchcheck import config as C, goals, metrics, patterns, projects, render, score, settings, sources  # noqa: E402

LONG_PERIOD_DAYS = 112   # 16주
MIN_INPUTS = 20          # 입력이 이보다 적은 구간은 재지 않는다
CHROME_PATHS = ('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
                '/Applications/Chromium.app/Contents/MacOS/Chromium',
                '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge')
SUMMARY_KEYS = ('score', 'active_days', 'prompts', 'sessions', 'switches_per_day', 'minutes_per_switch', 'level_per_day',
                'units_per_day', 'repos_per_day', 'sessions_per_day', 'hours_per_day', 'focus_hours_per_day',
                'night_hours_per_day', 'weekend_days', 'avg_open', 'peak_open', 'switch_under60', 'switch_back_share', 'switch_bounce_share')
LOG_KEYS = ('unfinished_share', 'left_run_median_s', 'left_remain_median_s', 'left_soon_share', 'left_soon_per_day', 'wait_over10',
            'edits_per_day', 'switches_checked', 'checked_share', 'log_span')


def parse_args():
    p = argparse.ArgumentParser(description='AI 코딩 도구 세션 전환 점검')
    p.add_argument('--from', dest='start', help='시작일 YYYY-MM-DD')
    p.add_argument('--to', dest='end', help='종료일 YYYY-MM-DD (그날 포함)')
    p.add_argument('--last', help='최근 기간. auto(기본: 꾸준히 쓴 달 수에 따라 1년, 6개월, 3개월), 4w, 8w, 3m, 6m, 1y. --from/--to가 없을 때만 쓴다')
    p.add_argument('--focus', choices=sorted(render.PRESETS), default='all')
    p.add_argument('--names', choices=('real', 'alias'), default='real', help='alias는 프로젝트 이름을 가린다')
    p.add_argument('--compare', choices=('previous', 'none'), default='none', help='previous는 직전 같은 길이 기간과 비교한다')
    p.add_argument('--trend', type=int, default=0, help='월별 추세를 볼 개월 수. 0이면 제외한다')
    p.add_argument('--night', default='%d-%d' % (C.NIGHT_START, C.NIGHT_END), help='근무 외 시간. 21-6 처럼 쓴다')
    p.add_argument('--format', choices=('html', 'pdf', 'text'), default='html', help='pdf는 HTML과 PDF를 함께 만든다')
    p.add_argument('--out', help='결과 폴더. 기본은 ~/ai-drain-check/<기간>')
    p.add_argument('--baseline', help='피곤하지 않았다고 느낀 기간. 2026-02-01:2026-05-31 처럼 쓴다. 그때 점수를 기준선으로 쓴다')
    p.add_argument('--merge', action='append', default=[], help='다른 프로젝트로 잡힌 워크트리나 클론을 묶는다. 폴더이름=프로젝트이름, 쉼표로 여러 개')
    p.add_argument('--exclude', action='append', default=[], help='제외할 프로젝트 이름. 쉼표로 여러 개, 여러 번 써도 된다')
    p.add_argument('--list', action='store_true', help='리포트를 만들지 않고 기록 범위, 고를 기간, 프로젝트 목록, 저장된 설정만 보여 준다')
    p.add_argument('--remember', action='store_true', help='이번에 쓴 제외할 프로젝트, 묶을 폴더, 기준선을 내 설정 파일에 저장한다. 값이 없으면 지운다')
    p.add_argument('--settings', default=settings.DEFAULT_PATH, help='내 설정 파일 위치')
    p.add_argument('--goals', default=goals.DEFAULT_PATH, help='점검할 때 고른 목표를 적어 두는 파일 위치. 다음 점검에서 그 뒤의 수치와 견준다')
    p.add_argument('--export-summary', action='store_true', help='이름 없이 숫자만 담은 summary.json을 만든다')
    p.add_argument('--tools', choices=('all',) + tuple(src.id for src in sources.SOURCES), default='all', help='집계할 도구. 기본은 기록이 있는 도구 전부')
    p.add_argument('--claude-dir', default=os.path.expanduser('~/.claude'))
    p.add_argument('--codex-dir', default=os.path.expanduser('~/.codex'))
    return p.parse_args()


def resolve_period(args, all_events):
    """(시작, 끝 다음 날, 기간 이름)을 정한다. 기간을 주지 않으면 꾸준히 쓴 달 수를 보고 1년, 6개월, 3개월 순서로 고른다."""
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if args.start:
        start = datetime.strptime(args.start, '%Y-%m-%d')
        end = datetime.strptime(args.end, '%Y-%m-%d') if args.end else today
        if end < start:
            sys.exit('종료일이 시작일보다 빠릅니다.')
        return start, end + timedelta(days=1), ''
    last = args.last or 'auto'
    if last == 'auto':
        used = set(metrics.used_months(all_events))
        for months, need in C.AUTO_WINDOWS:
            if sum(months_back(today, i).strftime('%Y-%m') in used for i in range(months)) >= need:
                return months_back(today, months - 1), today + timedelta(days=1), month_name(months)
        last = '4w'
    m = re.fullmatch(r'(\d+)([wmdy])', last)
    if not m:
        sys.exit('기간 형식이 맞지 않습니다: %s (예: auto, 4w, 8w, 3m, 6m, 1y)' % last)
    n, unit = int(m.group(1)), m.group(2)
    if unit in 'my':   # 달 단위는 달력 기준. 이번 달을 포함해 n달
        months = n * (12 if unit == 'y' else 1)
        return months_back(today, months - 1), today + timedelta(days=1), month_name(months)
    days = n * (7 if unit == 'w' else 1)
    return today - timedelta(days=days - 1), today + timedelta(days=1), '최근 %d%s' % (n, '주' if unit == 'w' else '일')


def month_name(months):
    return '최근 %d년' % (months // 12) if months % 12 == 0 else '최근 %d개월' % months


def month_span(start, last_day):
    if (start.year, start.month) == (last_day.year, last_day.month):
        return '%d월' % start.month
    return '%d~%d월' % (start.month, last_day.month)


def months_back(end, months):
    y, m = end.year, end.month - months
    while m <= 0:
        y, m = y - 1, m + 12
    return datetime(y, m, 1)


def to_pdf(html_path, pdf_path):
    chrome = next((p for p in CHROME_PATHS if os.path.exists(p)), None) or shutil.which('chromium') or shutil.which('google-chrome')
    if not chrome:
        return 'Chrome을 찾지 못해 PDF는 만들지 못했습니다. HTML을 브라우저에서 열어 인쇄하면 됩니다.'
    try:
        subprocess.run([chrome, '--headless=new', '--disable-gpu', '--no-pdf-header-footer',
                        '--print-to-pdf=' + pdf_path, 'file://' + html_path],
                       capture_output=True, timeout=90, check=True)
    except Exception as exc:
        return 'PDF 변환에 실패했습니다: %s' % exc
    return None


def follow_up(checks, setup, all_events, end, gauge):
    """지난 점검에서 정한 목표와 그 뒤의 수치. 견줄 점검이 없으면 None이다. 조건이 달라 견주지 못했으면 skipped에 그 점검 날짜를 담는다."""
    seen = {}

    def since(day):   # 그 점검 다음 날 0시와 그 뒤의 입력
        if day not in seen:
            cut = datetime.strptime(day, '%Y-%m-%d') + timedelta(days=1)
            seen[day] = cut, [e for e in all_events if cut <= e.t < end]
        return seen[day]

    def days_after(day):   # 그 뒤로 일한 날. 입력이 적어 잴 수 없는 구간은 0으로 친다
        evs = since(day)[1]
        return len({e.t.date() for e in evs}) if len(evs) >= MIN_INPUTS else 0

    def label(day):
        d = datetime.strptime(day, '%Y-%m-%d').date()
        return metrics.span_label(d, d)

    found = goals.pick(checks, setup, days_after, C.FOLLOWUP_MIN_DAYS)
    if not found:
        other = goals.pick(checks, None, days_after, C.FOLLOWUP_MIN_DAYS)
        return dict(skipped=label(other['day'])) if other else None
    cut, evs = since(found['day'])
    part = gauge(evs, cut, end)
    logs = part['logs'] if part['logs'] and part['logs']['switches_checked'] else None   # 로그로 확인한 전환이 없으면 로그 지표는 견주지 않는다
    return dict(check=found, day=label(found['day']), core=part['core'], rows=goals.compare(found, dict(core=part['core'], logs=logs)),
                span=metrics.span_label(cut.date(), all_events[-1].t.date()))


def preview(args, events, all_events, resolver, start, last_day, period_name, used):
    """실행 전에 보여 줄 것: 기록 범위, 고른 기간, 프로젝트 목록, 저장된 설정."""
    months = sorted({e.t.strftime('%Y-%m') for e in events})
    how = {}
    for _path, (label, repo) in resolver.how.items():
        how.setdefault(repo, set()).add(label)
    rows = metrics.project_rows(events)
    for r in rows:
        r['recognized_by'] = sorted(how.get(r['name'], ()))
    return dict(history_range=[str(all_events[0].t.date()), str(all_events[-1].t.date())],
                period=dict(start=str(start.date()), end=str(last_day.date()), name=period_name,
                            used_months=[m for m in months if m in used], skipped_months=[m for m in months if m not in used]),
                tools={t: len({e.t.date() for e in events if e.tool == t}) for t in sorted({e.tool for e in events})},
                active_days=len({e.t.date() for e in events}), projects=rows,
                by_name_only=[r['name'] for r in rows if r['recognized_by'] == ['폴더 이름으로만 구분']],
                saved=settings.load(args.settings))


def main():
    args = parse_args()
    night = tuple(int(x) for x in args.night.split('-'))
    dirs = dict(claude=args.claude_dir, codex=args.codex_dir)
    # macOS 폴더 이름은 한글 자모가 풀려 있어서, 견주기 전에 같은 꼴로 맞춘다
    norm = lambda s: unicodedata.normalize('NFC', s).strip().lower()
    excluded = {norm(n) for item in args.exclude for n in item.split(',') if n.strip()}
    merge = dict(pair.split('=', 1) for item in args.merge for pair in item.split(',') if '=' in pair)
    resolver = projects.Resolver(merge={a.strip(): b.strip() for a, b in merge.items()})
    raw = sources.read_all(dirs, only=None if args.tools == 'all' else {args.tools})
    all_events = [e for e in metrics.to_events(raw, resolver) if norm(e.repo) not in excluded]
    if not all_events:
        sys.exit('입력 기록을 찾지 못했습니다. (%s)' % ', '.join(dirs.values()))
    first, last = all_events[0].t, all_events[-1].t
    start, end, period_name = resolve_period(args, all_events)
    last_day = end - timedelta(days=1)
    period_label = period_name or metrics.span_label(start.date(), last_day.date())   # 날짜로 준 기간은 그 날짜로 부른다
    if args.remember:
        settings.save(dict(exclude=sorted({n.strip() for item in args.exclude for n in item.split(',') if n.strip()}),
                           merge={a.strip(): b.strip() for a, b in merge.items()}, baseline=args.baseline), args.settings)
    if args.list:
        in_period = [e for e in all_events if start <= e.t < end]
        print(json.dumps(preview(args, in_period, all_events, resolver, start, last_day, period_name,
                                 set(metrics.used_months(all_events))), ensure_ascii=False, indent=2))
        return

    # 기간이 길면 월 단위로 묶고, 꾸준히 쓴 달만 집계한다
    by_month = (end - start).days > LONG_PERIOD_DAYS
    used = set(metrics.used_months(all_events))

    def window(a, b):
        evs = [e for e in all_events if a <= e.t < b]
        return [e for e in evs if e.t.strftime('%Y-%m') in used] if by_month else evs

    def gauge(evs, a, b):
        if len(evs) < MIN_INPUTS:
            return None
        kept = {e.session for e in evs}
        logs = sources.read_session_logs(os.path.join(args.claude_dir, 'projects'), a, b, C.MAX_SILENT)
        return dict(events=evs, core=metrics.core(evs, night), logs=metrics.from_logs(evs, {k: v for k, v in logs.items() if k in kept}))

    def measure(a, b):
        return gauge(window(a, b), a, b)

    main_part = measure(start, end)
    if not main_part:
        sys.exit('이 기간에는 입력 기록이 부족해 점검할 수 없습니다. 기록은 %s부터 %s까지 있습니다.' % (first.date(), last.date()))
    events, core, logs = main_part['events'], main_part['core'], main_part['logs']
    skipped = sorted({e.t.strftime('%Y-%m') for e in all_events if start <= e.t < end} - used) if by_month else []

    # 긴 기간은 최근 구간을 따로 본다. 할 일은 최근 구간 기준으로 고른다
    recent = None
    recent_start = months_back(last_day, C.RECENT_MONTHS - 1)
    if by_month and start < recent_start:
        recent = measure(recent_start, end)
        if recent:
            recent.update(name=month_name(C.RECENT_MONTHS), span=month_span(recent_start, last_day))
    latest = None
    if (end - start).days > C.LATEST_DAYS * 2:
        latest = measure(end - timedelta(days=C.LATEST_DAYS), end)
        if latest:
            latest.update(name='최근 %d주' % (C.LATEST_DAYS // 7))
    now = latest or recent or main_part
    baseline = None
    if args.baseline:
        try:
            b_start, b_last = (datetime.strptime(x.strip(), '%Y-%m-%d') for x in args.baseline.split(':'))
        except ValueError:
            sys.exit('기준 기간 형식이 맞지 않습니다: %s (예: 2026-02-01:2026-05-31)' % args.baseline)
        b_events = [e for e in all_events if b_start <= e.t < b_last + timedelta(days=1)]
        if len(b_events) < MIN_INPUTS:
            sys.exit('기준 기간에 입력 기록이 부족합니다. 기록은 %s부터 %s까지 있습니다.' % (first.date(), last.date()))
        baseline = dict(core=metrics.core(b_events, night), name='괜찮았던 때', span=month_span(b_start, b_last))

    deltas, compare_period = {}, ''
    if args.compare == 'previous':
        prev_start = start - (end - start)
        if prev_start >= first.replace(hour=0, minute=0, second=0, microsecond=0):
            prev_events = window(prev_start, start)
            if len(prev_events) >= MIN_INPUTS:
                deltas = metrics.deltas(core, metrics.core(prev_events, night))
                compare_period = '%s ~ %s' % (prev_start.strftime('%Y.%m.%d'), (start - timedelta(days=1)).strftime('%m.%d'))
    trend = []
    if args.trend and not by_month:
        t_start = max(months_back(last_day, args.trend - 1), first.replace(day=1, hour=0, minute=0, second=0, microsecond=0))
        trend = metrics.monthly_trend([e for e in all_events if t_start <= e.t < end], night)

    pats = patterns.detect(now['core'], now['logs'])
    # 기간이 기록의 끝까지 닿는 점검에서만 지난 목표와 견주고 이번 목표를 적어 둔다. 지난 기간을 다시 보는 리포트는 건드리지 않는다
    current = end > last
    checks = goals.load(args.goals) if current else []
    setup = goals.setup_id(dict(exclude=sorted(excluded), merge=sorted((norm(a), b.strip()) for a, b in merge.items()), tools=args.tools, night=night))
    followup = follow_up(checks, setup, all_events, end, gauge) if checks else None
    keep = current and args.format != 'text' and bool(pats)   # 리포트를 만들고 고른 할 일이 있을 때만 적어 둔다
    breakdowns = metrics.breakdowns(events, night, 'month' if by_month else 'week')
    notes = []
    how = {}
    for _path, (label, repo) in resolver.how.items():
        if norm(repo) not in excluded:
            how.setdefault(label, set()).add(repo if label == '폴더 이름으로만 구분' else _path)
    if how:
        notes.append('<b>작업 폴더 구분</b> 입력이 있었던 폴더 %d곳을 이렇게 알아봤다: %s. 워크트리가 다른 프로젝트로 잡혔으면 묶어서 다시 실행한다.'
                     % (sum(len(v) for v in how.values()), ', '.join('%s %d곳' % (k, len(v)) for k, v in sorted(how.items(), key=lambda kv: -len(kv[1])))))
    if excluded:
        notes.append('<b>제외한 프로젝트</b> %s' % (', '.join(sorted(excluded)) if args.names == 'real' else '%d개' % len(excluded)))
    if skipped:
        notes.append('<b>제외한 달</b> %s. 입력한 날이 %d일 미만이라 집계에 넣지 않았다.'
                     % (', '.join('%d월' % int(m[5:]) for m in skipped), C.USED_MONTH_MIN_DAYS))
    if followup and 'skipped' in followup:
        notes.append('<b>지난 점검</b> %s 점검과 집계 조건(제외한 프로젝트, 묶은 폴더, 도구, 밤 시간대)이 달라 그때 목표와 견주지 않았다.' % followup['skipped'])
        followup = None
    ctx = dict(core=core, logs=logs, breakdowns=breakdowns, trend=trend, deltas=deltas, compare_period=compare_period,
               patterns=pats, focus=args.focus, night=night, bucket='월' if by_month else '주',
               period_name=period_name, period_label=period_label, recent=recent, latest=latest, now=now, baseline=baseline, tools=metrics.by_tool(events, night), tool_names=sources.TOOL_NAMES,
               followup=followup, goals_path=args.goals if keep else None,
               extra_notes=''.join('<li>%s</li>' % n for n in notes),
               namer=projects.Namer(args.names, [r['repo'] for r in breakdowns['repos']]),
               start_label=start.strftime('%Y.%m.%d'), end_label=last_day.strftime('%Y.%m.%d'))

    def numbers(part):
        items = score.items(part['core'])
        return dict({k: part['core'][k] for k in SUMMARY_KEYS}, score_items={i['id']: i['points'] for i in items},
                    score_capped=[i['id'] for i in items if i['capped']],
                    score_stage=score.stage(part['core']['score'])[0], score_meaning=score.stage(part['core']['score'])[1])

    # 점수가 달라진 이유: 괜찮았던 때가 있으면 그때와, 없으면 고른 기간 평균과 가장 최근 구간을 견준다
    base = baseline or (main_part if now is not main_part else None)
    score_change = dict(base=base.get('name') or period_label, diff=now['core']['score'] - base['core']['score'],
                        items=score.changes(base['core'], now['core'])) if base else None

    summary = dict(period=dict(start=start.strftime('%Y-%m-%d'), end=last_day.strftime('%Y-%m-%d'), name=period_name or None,
                               skipped_months=skipped),
                   per_day=numbers(main_part),
                   recent=dict(numbers(recent), name=recent['name']) if recent else None,
                   latest=dict(numbers(latest), name=latest['name']) if latest else None,
                   baseline=dict(numbers(baseline), name=baseline['name'], span=baseline['span']) if baseline else None,
                   previous={k: v['before'] for k, v in deltas.items()} or None,
                   score_change=score_change,
                   tools=ctx['tools'],
                   logs={k: logs[k] for k in LOG_KEYS} if logs else None,
                   patterns=[p['id'] for p in pats])
    # 이름이 들어가는 항목은 summary.json에 넣지 않고 화면 출력에만 둔다
    result = dict(summary=summary, compare_period=compare_period or None,
                  score_trend=dict(unit='month' if by_month else 'week', rows=[dict(label=w['label'], score=w['score']) for w in render.score_buckets(ctx)]),
                  top_places=[dict(where=render.place_label(ctx, p), per_day=p['per_day'], share=p['share']) for p in breakdowns['places'][:3]],
                  actions=[dict(title=a['title'], watch=a['watch'], now=a['now'], target=a['target'], evidence=p['evidence'])
                           for p, a in render.actions_of(ctx, 3)],
                  actions_basis=now.get('name') or period_label,
                  followup=dict(checked=followup['check']['day'], span=followup['span'], days=followup['core']['active_days'],
                                score_then=followup['check']['score'], score_now=followup['core']['score'],
                                targets=[dict(title=r['title'], watch=r['watch'], then=r['label'] % r['then'], target=r['label'] % r['target'],
                                              now=r['label'] % r['now'] if r['now'] is not None else None, status=r['status'])
                                         for r in followup['rows']]) if followup else None,
                  folders=dict(counts={k: len(v) for k, v in how.items()}, by_name_only=sorted(how.get('폴더 이름으로만 구분', ()))),
                  night_hours='%d-%d' % night, history_range=[str(first.date()), str(last.date())], files={}, warnings=[])

    if args.format != 'text':
        out = args.out or os.path.expanduser('~/ai-drain-check/%s_%s' % (summary['period']['start'], summary['period']['end']))
        os.makedirs(out, exist_ok=True)
        html_path = os.path.join(out, 'report.html')
        with open(html_path, 'w', encoding='utf-8') as fh:
            fh.write(render.build(ctx))
        result['files']['html'] = html_path
        if keep:   # 리포트가 만들어진 뒤에 적는다
            goals.save(goals.record(checks, goals.check(str(last.date()), now.get('name') or period_label, now['core']['score'], setup,
                                                        [a for _p, a in render.actions_of(ctx, render.LOWER_ACTIONS)])), args.goals)
        if args.format == 'pdf':
            pdf_path = os.path.join(out, 'report.pdf')
            err = to_pdf(html_path, pdf_path)
            if err:
                result['warnings'].append(err)
            else:
                result['files']['pdf'] = pdf_path
        if args.export_summary:
            path = os.path.join(out, 'summary.json')
            with open(path, 'w', encoding='utf-8') as fh:
                json.dump(summary, fh, ensure_ascii=False, indent=1)
            result['files']['summary'] = path
    print(json.dumps(result, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
