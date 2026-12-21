"""테스트에 쓰는 가짜 기록. 실제 기록과 같은 모양의 파일을 임시 폴더에 만든다.

난수는 파이썬 버전에 따라 달라지지 않도록 직접 만든 수열을 쓴다. 폴더 경로는 어느 컴퓨터에도 없는 곳이다.
시각은 한국 시간 기준이라, 쓰는 쪽에서 use_kst()를 먼저 부른다.
"""
import json
import os
import time
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
ROOT = '/work'   # 흔한 상위 폴더 이름이라 프로젝트 이름에서 빠진다
FOLDERS = (ROOT + '/fx-alpha', ROOT + '/fx-alpha/.claude/worktrees/w1', ROOT + '/fx-alpha/.claude/worktrees/w2',
           ROOT + '/fx-beta', ROOT + '/fx-gamma', ROOT + '/fx-gamma-ABC-12')
FIRST_DAY = datetime(2026, 3, 2, tzinfo=KST)   # 월요일
DAYS = 40
LOG_DAYS = 14   # 마지막 이만큼만 대화 로그를 남긴다. 실제로도 오래된 로그는 지워진다
START, END = datetime(2026, 3, 2), datetime(2026, 4, 11)   # 기록이 있는 범위 (끝은 다음 날)


def use_kst():
    os.environ['TZ'] = 'Asia/Seoul'
    time.tzset()


class Rng:
    def __init__(self, seed):
        self.s = seed

    def next(self):
        self.s = (self.s * 1103515245 + 12345) % 2 ** 31
        return self.s / 2 ** 31

    def below(self, n):
        return int(self.next() * n)


def _sid(n):
    return '%08d-0000-4000-8000-%012d' % (n, n)


def _day(rng, index, start):
    """하루치 입력: (시각, (세션 번호, 폴더, 도구), 글자 수, 붙여넣기, 명령)."""
    sessions = [(index * 10 + k, FOLDERS[rng.below(len(FOLDERS))], 'codex' if rng.next() < 0.2 else 'claude')
                for k in range(3 + rng.below(5))]
    t = start + timedelta(hours=9, minutes=30 + rng.below(30))
    end = start + timedelta(hours=18 + (4 if rng.next() < 0.4 else 0), minutes=30)
    cur, out = 0, []
    while t < end:
        if rng.next() < 0.6:
            cur = rng.below(len(sessions))
        out.append((t, sessions[cur], 5 + rng.below(150), rng.next() < 0.05, rng.next() < 0.1))
        r = rng.next()
        gap = 15 + rng.below(150) if r < 0.75 else 200 + rng.below(900) if r < 0.95 else 2400 + rng.below(3000)
        t += timedelta(seconds=gap)
    return out


def prompts(seed=7, days=DAYS):
    rng, out = Rng(seed), []
    for i in range(days):
        day = FIRST_DAY + timedelta(days=i)
        if day.weekday() == 6 or (day.weekday() == 5 and (i // 7) % 2):
            continue
        out.extend(_day(rng, i, day))
    return out


def _line(d):
    return json.dumps(d, separators=(',', ':')) + '\n'   # 실제 로그처럼 붙여 쓴다


def _iso(t):
    return t.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')


def _transcript(rng, rows):
    """한 세션의 대화 로그 줄. 입력마다 AI 실행이 이어지고, 다음 입력 전에 끝난다."""
    lines = []
    for i, (t, _s, _n, _p, _c) in enumerate(rows):
        lines.append(dict(type='user', timestamp=_iso(t), message=dict(content='fixture prompt')))
        limit = (rows[i + 1][0] - t).total_seconds() - 5 if i + 1 < len(rows) else 600
        length = min(20 + rng.below(400), max(limit, 0))
        step = 10
        while step <= length:
            block = (dict(type='tool_use', name='Edit', input=dict(file_path=ROOT + '/file%d.py' % rng.below(9)))
                     if rng.next() < 0.3 else dict(type='text', text='ok'))
            lines.append(dict(type='assistant', timestamp=_iso(t + timedelta(seconds=step)), message=dict(content=[block])))
            step += 15 + rng.below(30)
    return lines


def build(root, seed=7, days=DAYS):
    """root 아래에 claude, codex 폴더를 만들고 (claude 폴더, codex 폴더)를 돌려준다. days를 줄이면 그날까지만 기록이 있는 것처럼 만든다."""
    claude, codex = os.path.join(root, 'claude'), os.path.join(root, 'codex')
    os.makedirs(os.path.join(claude, 'projects', 'fixture'))
    os.makedirs(os.path.join(codex, 'sessions', '2026', '03', '02'))
    rows = prompts(seed, days)
    by_session = {}
    with open(os.path.join(claude, 'history.jsonl'), 'w', encoding='utf-8') as ch, \
            open(os.path.join(codex, 'history.jsonl'), 'w', encoding='utf-8') as xh:
        for row in rows:
            t, (num, folder, tool), length, pasted, slash = row
            text = ('/' if slash else 'x') * length
            if tool == 'claude':
                d = dict(display=text, timestamp=int(t.timestamp() * 1000), project=folder, sessionId=_sid(num))
                if pasted:
                    d['pastedContents'] = {'1': {}}
                ch.write(_line(d))
            else:
                xh.write(_line(dict(ts=int(t.timestamp()), session_id=_sid(num), text=text)))
            by_session.setdefault((num, folder, tool), []).append(row)
    rng = Rng(seed + 1)
    log_from = FIRST_DAY + timedelta(days=days - LOG_DAYS)
    for (num, folder, tool), srows in sorted(by_session.items()):
        if tool == 'codex':
            path = os.path.join(codex, 'sessions', '2026', '03', '02', 'rollout-2026-03-02T09-30-00-%s.jsonl' % _sid(num))
            with open(path, 'w', encoding='utf-8') as fh:
                fh.write(_line(dict(type='session_meta', payload=dict(cwd=folder))))
        elif srows[0][0] >= log_from:
            with open(os.path.join(claude, 'projects', 'fixture', _sid(num) + '.jsonl'), 'w', encoding='utf-8') as fh:
                for line in _transcript(rng, srows):
                    fh.write(_line(line))
    return claude, codex
