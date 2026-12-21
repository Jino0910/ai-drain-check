"""지표 계산. 입력은 이미 읽어 온 프롬프트와 세션 로그이고, 여기서는 파일을 읽지 않는다."""
import bisect
import statistics
from collections import Counter, defaultdict, namedtuple
from datetime import timedelta

from . import config as C
from . import score
from .projects import HOME_REPO

Event = namedtuple('Event', 't session repo unit ticket kind tool')
SWITCH_LEVELS = ('same_unit', 'same_repo', 'cross')   # 같은 작업 안 / 같은 프로젝트의 다른 작업 / 다른 프로젝트
KINDS = ('slash', 'short', 'medium', 'long')
LOG_TOOL = 'claude'   # AI 실행 로그를 읽을 수 있는 도구


def classify(raw):
    if raw.slash:
        return 'slash'
    if raw.pasted or raw.length > C.LONG_LEN:
        return 'long'
    return 'short' if raw.length <= C.SHORT_LEN else 'medium'


def to_events(raw_prompts, resolver):
    out = []
    for r in raw_prompts:
        p = resolver.resolve(r.project)
        out.append(Event(r.t, r.session, p.repo, p.unit, p.ticket, classify(r), r.tool))
    return out


def project_rows(events):
    """프로젝트별로 얼마나 썼는지. 실행 전에 무엇이 집계되는지 보여 줄 때 쓴다."""
    by = {}
    for e in events:
        by.setdefault(e.repo, []).append(e)
    rows = [dict(name=repo, share=_pct(len(v), len(events)), active_days=len({e.t.date() for e in v}),
                 work_folders=len({e.unit for e in v}), last_used=str(max(e.t for e in v).date())) for repo, v in by.items()]
    return sorted(rows, key=lambda r: -r['share'])


def _median(values):
    return statistics.median(values) if values else None


def _pct(part, whole):
    return round(part / whole * 100, 1) if whole else 0.0


def _percentile(values, q):
    if not values:
        return None
    s = sorted(values)
    return s[min(len(s) - 1, int(len(s) * q))]


def open_minutes(events, key):
    """분 단위로, 그 시각에 열어 두고 다루던 대상(key 기준) 수를 센다."""
    times = defaultdict(list)
    for e in events:
        times[key(e)].append(e.t)
    counter = Counter()

    def mark(a, b):
        m = a.replace(second=0, microsecond=0)
        stop = b + C.TAIL
        while m <= stop:
            counter[m] += 1
            m += timedelta(minutes=1)

    for ts in times.values():
        a = b = ts[0]
        for t in ts[1:]:
            if t - b > C.GAP:
                mark(a, b)
                a = t
            b = t
        mark(a, b)
    return counter


def switch_level(prev, cur):
    if prev.repo != cur.repo:
        return 'cross'
    return 'same_repo' if prev.unit != cur.unit else 'same_unit'


def _is_night(t, night):
    start, end = night
    return t.hour >= start or t.hour < end


def _stretches(minutes):
    """쉬는 시간 없이 이어진 구간 길이(분) 목록."""
    out, run_start, prev = [], None, None
    for m in sorted(minutes):
        if prev is None or (m - prev) >= timedelta(minutes=C.BREAK_MIN):
            if prev is not None:
                out.append(int((prev - run_start).total_seconds() // 60) + 1)
            run_start = m
        prev = m
    if prev is not None:
        out.append(int((prev - run_start).total_seconds() // 60) + 1)
    return out


def _focus_blocks(events):
    """한 작업 단위에 머문 연속 구간(분). 다른 작업에 입력하면 끊긴다."""
    blocks, start, prev = [], None, None
    for e in events:
        same = prev is not None and (prev.repo, prev.unit) == (e.repo, e.unit) and e.t - prev.t <= C.GAP
        if not same:
            if prev is not None:
                blocks.append((prev.t - start).total_seconds() / 60)
            start = e.t
        prev = e
    if prev is not None:
        blocks.append((prev.t - start).total_seconds() / 60)
    return blocks


def core(events, night=(C.NIGHT_START, C.NIGHT_END)):
    """입력 기록만으로 나오는 지표. 기간, 직전 기간, 월별 추세에 같은 계산을 쓴다."""
    if not events:
        return None
    sess_min = open_minutes(events, lambda e: e.session)
    unit_min = open_minutes(events, lambda e: (e.repo, e.unit))
    repo_min = open_minutes(events, lambda e: e.repo)
    n_min = len(sess_min)
    hours = n_min / 60
    open_dist = Counter(min(v, 5) for v in sess_min.values())

    switches = {lv: [] for lv in SWITCH_LEVELS}
    runs, run = [], 1
    kind_stats = {k: dict(n=0, switched=0, gaps=[]) for k in KINDS}
    typed = defaultdict(list)   # 세션마다 입력한 시각. 떠난 세션에 언제 다시 입력했는지 찾는 데 쓴다
    for e in events:
        typed[e.session].append(e.t)
    moves, came_back = [], 0
    for prev, cur in zip(events, events[1:]):
        gap = cur.t - prev.t
        within = gap < C.GAP
        if within:
            ks = kind_stats[prev.kind]
            ks['n'] += 1
            if cur.session != prev.session:
                ks['switched'] += 1
                ks['gaps'].append(gap.total_seconds())
        if within and cur.session != prev.session:
            switches[switch_level(prev, cur)].append(gap.total_seconds())
            again = bisect.bisect_right(typed[prev.session], cur.t)
            came_back += again < len(typed[prev.session]) and typed[prev.session][again] - cur.t <= timedelta(minutes=C.RETURN_MIN)
            moves.append((prev.session, cur.session))
        if within and cur.session == prev.session:
            run += 1
        else:
            runs.append(run)
            run = 1
    runs.append(run)
    all_gaps = [g for lv in SWITCH_LEVELS for g in switches[lv]]
    n_sw = len(all_gaps)
    bounced = sum(b == (a[1], a[0]) for a, b in zip(moves, moves[1:]))   # 갔다가 다음 전환에 바로 되돌아온 것

    blocks = _focus_blocks(events)
    focus = [b for b in blocks if b >= C.FOCUS_MIN]

    by_hour_units, by_hour_repos = defaultdict(set), defaultdict(set)
    by_day = defaultdict(list)
    for e in events:
        slot = e.t.replace(minute=0, second=0, microsecond=0)
        by_hour_units[slot].add((e.repo, e.unit))
        if e.repo != HOME_REPO:
            by_hour_repos[slot].add(e.repo)
        by_day[e.t.date()].append(e)
    hourly_units = [len(v) for v in by_hour_units.values()]
    hourly_repos = [len(v) for v in by_hour_repos.values()] or [0]

    days = sorted(by_day)
    streak = best = 1
    for a, b in zip(days, days[1:]):
        streak = streak + 1 if (b - a).days == 1 else 1
        best = max(best, streak)
    stretches = _stretches(sess_min)
    spans = [(v[-1].t - v[0].t).total_seconds() / 3600 for v in by_day.values()]
    weeks = max(1.0, ((days[-1] - days[0]).days + 1) / 7)
    n_days = len(days)
    per_day = lambda values: round(statistics.mean(values), 1)
    night_min = sum(_is_night(m, night) for m in sess_min)
    week_repo_n, week_unit_n = Counter(), Counter()
    for e in events:
        wk = e.t.date() - timedelta(days=e.t.weekday())
        if e.repo != HOME_REPO:
            week_repo_n[(wk, e.repo)] += 1
        week_unit_n[(wk, e.repo, e.unit)] += 1
    week_keys = {k[0] for k in week_unit_n}
    # 한두 번 들른 곳은 맡은 일로 세지 않는다
    repos_by_week = [sum(1 for k, n in week_repo_n.items() if k[0] == wk and n >= C.MIN_WEEK_PROMPTS_REPO) for wk in week_keys]
    units_by_week = [sum(1 for k, n in week_unit_n.items() if k[0] == wk and n >= C.MIN_WEEK_PROMPTS_UNIT) for wk in week_keys]

    m = dict(
        prompts=len(events), sessions=len({e.session for e in events}), active_days=len(days),
        active_hours=round(hours, 1), hours_per_day=round(hours / len(days), 1),
        avg_open=round(sum(sess_min.values()) / n_min, 2), peak_open=max(sess_min.values()),
        avg_open_units=round(sum(unit_min.values()) / len(unit_min), 2),
        avg_open_repos=round(sum(repo_min.values()) / len(repo_min), 2),
        open_share={str(k): _pct(open_dist[k], n_min) for k in range(1, 6)},
        open_3plus=_pct(sum(open_dist[k] for k in (3, 4, 5)), n_min),
        switches=n_sw, switches_per_hour=round(n_sw / hours, 1) if hours else 0,
        minutes_per_switch=round(n_min / n_sw, 1) if n_sw else None,
        switch_median_s=_median(all_gaps), switch_under60=_pct(sum(g < 60 for g in all_gaps), n_sw),
        switch_back_share=_pct(came_back, n_sw), switch_bounce_share=_pct(bounced, n_sw),
        by_level={lv: dict(count=len(g), share=_pct(len(g), n_sw), per_hour=round(len(g) / hours, 1) if hours else 0,
                           median_s=_median(g)) for lv, g in switches.items()},
        cross_per_hour=round(len(switches['cross']) / hours, 1) if hours else 0,
        run1_share=_pct(sum(r == 1 for r in runs), len(runs)), run_mean=round(statistics.mean(runs), 1),
        by_kind={k: dict(n=v['n'], share=_pct(v['n'], sum(x['n'] for x in kind_stats.values())),
                         switch_prob=_pct(v['switched'], v['n']), median_s=_median(v['gaps']))
                 for k, v in kind_stats.items()},
        focus_blocks=len(focus), focus_hours=round(sum(focus) / 60, 1),
        focus_share=_pct(sum(focus), len(unit_min)), focus_longest_min=round(max(blocks)) if blocks else 0,
        focus_per_day=round(len(focus) / len(days), 1),
        hourly_units_median=_median(hourly_units), hourly_units_p90=_percentile(hourly_units, 0.9),
        hourly_repos_median=_median(hourly_repos), hourly_repos_p90=_percentile(hourly_repos, 0.9),
        repos=len({e.repo for e in events} - {HOME_REPO}), units=len({(e.repo, e.unit) for e in events}),
        tickets=len({e.ticket for e in events if e.ticket}),
        repos_per_week=round(statistics.mean(repos_by_week), 1),
        units_per_week=round(statistics.mean(units_by_week), 1),
        switches_per_day=round(n_sw / n_days, 1),
        level_per_day={lv: round(len(g) / n_days, 1) for lv, g in switches.items()},
        sessions_per_day=per_day([len({e.session for e in v}) for v in by_day.values()]),
        units_per_day=per_day([len({(e.repo, e.unit) for e in v}) for v in by_day.values()]),
        repos_per_day=per_day([len({e.repo for e in v} - {HOME_REPO}) for v in by_day.values()]),
        focus_hours_per_day=round(sum(focus) / 60 / n_days, 1),
        night_hours_per_day=round(night_min / 60 / n_days, 1),
        night=list(night),
        night_share=_pct(night_min, n_min),
        night_hours=round(night_min / 60, 1),
        night_prompt_share=_pct(sum(_is_night(e.t, night) for e in events), len(events)),
        weekend_days=sum(d.weekday() >= 5 for d in days), longest_streak_days=best,
        day_span_median_h=round(_median(spans), 1),
        longest_stretch_min=max(stretches) if stretches else 0,
        long_stretches=sum(s >= C.LONG_STRETCH_MIN for s in stretches),
        weeks=round(weeks, 1),
    )
    m['score'] = score.total(m)
    return m


ROW_KEYS = ('prompts', 'active_hours', 'hours_per_day', 'avg_open', 'peak_open', 'switches', 'switches_per_hour',
            'switches_per_day', 'level_per_day', 'repos', 'units', 'sessions', 'sessions_per_day', 'units_per_day',
            'repos_per_day', 'focus_share', 'focus_hours_per_day', 'night_share', 'night_hours_per_day', 'score')


def period_row(key, label, m):
    """주, 일, 월 단위 표와 그래프가 함께 쓰는 한 줄."""
    row = dict(key=key, label=label, days=m['active_days'])
    row.update({k: m[k] for k in ROW_KEYS})
    return row


def switch_places(events, top=6):
    """전환이 어디에서 생기는지: 프로젝트 쌍, 프로젝트 안 작업 폴더 사이, 같은 작업 폴더의 세션 사이."""
    counts = Counter()
    for prev, cur in zip(events, events[1:]):
        if cur.session == prev.session or cur.t - prev.t >= C.GAP:
            continue
        lv = switch_level(prev, cur)
        where = tuple(sorted((prev.repo, cur.repo))) if lv == 'cross' else (cur.repo,)
        counts[(lv, where)] += 1
    total = sum(counts.values())
    days = len({e.t.date() for e in events}) or 1
    return [dict(level=lv, repos=list(where), count=n, share=_pct(n, total), per_day=round(n / days, 1))
            for (lv, where), n in counts.most_common(top)]


def span_label(a, b):
    """두 날짜를 '3/2~3/8'처럼 쓴다. 같은 날이면 하루만 쓴다."""
    if a == b:
        return '%d/%d' % (a.month, a.day)
    return '%d/%d~%d/%d' % (a.month, a.day, b.month, b.day)


def month_label(key, multi_year):
    return "'%s.%d" % (key[2:4], int(key[5:])) if multi_year else '%d월' % int(key[5:])


def breakdowns(events, night, bucket_by='week'):
    """표와 그래프에 쓰는 묶음: 프로젝트별, 주별, 날짜별, 시간대별."""
    total = len(events)
    by_repo = defaultdict(list)
    for e in events:
        by_repo[e.repo].append(e)
    repo_switch = Counter()
    for prev, cur in zip(events, events[1:]):
        if cur.session != prev.session and cur.t - prev.t < C.GAP and cur.repo == prev.repo:
            repo_switch[cur.repo] += 1
    repos = [dict(repo=r, prompts=len(v), share=_pct(len(v), total),
                  units=len({e.unit for e in v}), tickets=len({e.ticket for e in v if e.ticket}),
                  sessions=len({e.session for e in v}), days=len({e.t.date() for e in v}),
                  inner_switches=repo_switch[r])
             for r, v in sorted(by_repo.items(), key=lambda kv: -len(kv[1]))]

    def bucket(key_fn, label_fn):
        groups = defaultdict(list)
        for e in events:
            groups[key_fn(e)].append(e)
        return [period_row(str(key), label_fn(key, groups[key]), core(groups[key], night)) for key in sorted(groups)]

    def week_label(_key, evs):
        return span_label(evs[0].t.date(), evs[-1].t.date())

    if bucket_by == 'month':
        multi_year = len({e.t.year for e in events}) > 1
        weekly = bucket(lambda e: e.t.strftime('%Y-%m'), lambda k, _e: month_label(k, multi_year))
    else:
        weekly = bucket(lambda e: e.t.date() - timedelta(days=e.t.weekday()), week_label)
    daily = bucket(lambda e: e.t.date(), lambda k, _e: '%d/%d' % (k.month, k.day))
    sess_min = open_minutes(events, lambda e: e.session)
    per_hour = Counter(m.hour for m in sess_min)
    hourly = [dict(hour=h, active_hours=round(per_hour[h] / 60, 1)) for h in range(24)]
    return dict(repos=repos, weekly=weekly, daily=daily, hourly=hourly, places=switch_places(events))


def used_months(events, min_days=C.USED_MONTH_MIN_DAYS):
    """꾸준히 쓴 달. 입력한 날이 min_days 이상인 달만 'YYYY-MM'으로 돌려준다."""
    days = defaultdict(set)
    for e in events:
        days[e.t.strftime('%Y-%m')].add(e.t.date())
    return sorted(m for m, d in days.items() if len(d) >= min_days)


def by_tool(events, night):
    """도구별 사용량. 도구마다 그 도구를 꾸준히 쓴 달만 놓고, 쓴 날 기준으로 낸다."""
    rows = []
    for tool in sorted({e.tool for e in events}):
        evs = [e for e in events if e.tool == tool]
        used = set(used_months(evs))
        kept = [e for e in evs if e.t.strftime('%Y-%m') in used] or evs
        m = core(kept, night)
        rows.append(dict(tool=tool, months=len(used), days=m['active_days'], share=_pct(len(evs), len(events)),
                         prompts_per_day=round(len(kept) / m['active_days'], 1), sessions_per_day=m['sessions_per_day'],
                         hours_per_day=m['hours_per_day'], switches_per_day=m['switches_per_day'], score=m['score']))
    rows.sort(key=lambda r: -r['share'])
    n_days = len({e.t.date() for e in events})
    between = sum(1 for p, c in zip(events, events[1:]) if c.session != p.session and c.t - p.t < C.GAP and c.tool != p.tool)
    return dict(rows=rows, between_per_day=round(between / n_days, 1))


def monthly_trend(events, night):
    groups = defaultdict(list)
    for e in events:
        groups[e.t.strftime('%Y-%m')].append(e)
    multi_year = len({m[:4] for m in groups}) > 1
    return [period_row(month, month_label(month, multi_year), core(groups[month], night)) for month in sorted(groups)]


def _busy_at(log, t):
    """t 시각에 AI가 일하던 구간 (시작, 끝). 쉬고 있었으면 None."""
    starts = [b[0] for b in log.busy]
    i = bisect.bisect_right(starts, t) - 1
    return log.busy[i] if i >= 0 and log.busy[i][1] > t else None


def from_logs(events, logs):
    """대화 로그가 남아 있는 세션으로만 낼 수 있는 지표."""
    if not logs:
        return None
    covered, total, left_runs, left_remain, days = 0, 0, [], [], set()
    for prev, cur in zip(events, events[1:]):
        if cur.session == prev.session or cur.t - prev.t >= C.GAP:
            continue
        total += 1
        log = logs.get(prev.session)
        if log:
            covered += 1
            days.add(cur.t.date())
            span = _busy_at(log, cur.t)
            if span:
                left_runs.append((span[1] - span[0]).total_seconds())
                left_remain.append((span[1] - cur.t).total_seconds())
    unfinished = len(left_runs)
    soon = sum(r <= C.SOON_MIN * 60 for r in left_remain)   # 떠난 뒤 곧 끝난 실행
    run_by_kind = {k: [] for k in KINDS}
    for e in events:
        log = logs.get(e.session)
        if not log:
            continue
        starts = [b[0] for b in log.busy]
        i = bisect.bisect_left(starts, e.t - timedelta(seconds=20))
        if i < len(starts) and abs((starts[i] - e.t).total_seconds()) <= 20:
            run_by_kind[e.kind].append((log.busy[i][1] - log.busy[i][0]).total_seconds())
    busy_min = Counter()
    for log in logs.values():
        mins = set()
        for a, b in log.busy:
            m = a.replace(second=0, microsecond=0)
            while m <= b:
                mins.add(m)
                m += timedelta(minutes=1)
        for m in mins:
            busy_min[m] += 1
    waits = [w for log in logs.values() for w in log.waits]
    edits = [e for log in logs.values() for e in log.edits]
    edit_days = len({t.date() for t, _ in edits}) or 1
    sessions = {e.session for e in events if e.tool == LOG_TOOL}
    log_days = {e.t.date() for e in events if e.session in logs}   # 대화 로그가 남은 세션에 입력한 날
    all_runs = [r for v in run_by_kind.values() for r in v]
    return dict(
        sessions_with_log=len(sessions & set(logs)), sessions_total=len(sessions),
        switches_checked=covered, unfinished_share=_pct(unfinished, covered),
        checked_share=_pct(covered, total), log_span=span_label(min(log_days), max(log_days)) if log_days else None,
        left_run_median_s=_median(left_runs), left_run_over5m_share=_pct(sum(r >= 300 for r in left_runs), unfinished),
        left_remain_median_s=_median(left_remain), left_soon_share=_pct(soon, unfinished),
        left_soon_per_day=round(soon / len(days), 1) if days else 0,
        ai_hours=round(len(busy_min) / 60, 1),
        ai_avg=round(sum(busy_min.values()) / len(busy_min), 2) if busy_min else 0,
        ai_2plus=_pct(sum(v >= 2 for v in busy_min.values()), len(busy_min)),
        ai_peak=max(busy_min.values()) if busy_min else 0,
        run_median_s=_median(all_runs), run_over5m_share=_pct(sum(r >= 300 for r in all_runs), len(all_runs)),
        run_by_kind={k: dict(n=len(v), median_s=_median(v)) for k, v in run_by_kind.items()},
        wait_median_s=_median(waits), wait_over10=_pct(sum(w > 600 for w in waits), len(waits)),
        edits=len(edits), edits_per_day=round(len(edits) / edit_days, 1),
        files_edited=len({p for _, p in edits if p}),
        prs=len({u for log in logs.values() for _, u in log.prs if u}),
        agents=sum(len(log.agents) for log in logs.values()),
    )


DELTA_KEYS = ('prompts', 'active_hours', 'hours_per_day', 'avg_open', 'switches_per_hour', 'switches_per_day',
              'units_per_day', 'repos_per_day', 'sessions_per_day', 'focus_hours_per_day', 'night_hours_per_day',
              'focus_share', 'night_share', 'score')


def deltas(now, before):
    """직전 기간이나 지난 점검과의 차이. 비교할 값이 없으면 빈 값."""
    if not now or not before:
        return {}
    out = {}
    for k in DELTA_KEYS:
        a, b = now.get(k), before.get(k)
        if a is None or b is None:
            continue
        out[k] = dict(before=b, diff=round(a - b, 2), pct=round((a - b) / b * 100) if b else None)
    return out
