"""점검할 때 고른 할 일과 목표를 적어 두고, 다음 점검에서 그 뒤의 수치와 견준다.

설정처럼 스킬 폴더 밖에 둔다. 날짜, 점수, 지표 이름과 숫자만 적고 프로젝트 이름과 입력 내용은 적지 않는다.
"""
import hashlib
import json
import math
import os
from datetime import datetime

DEFAULT_PATH = '~/ai-drain-check/goals.json'
KEEP = 12        # 남겨 두는 점검 수
LOGS = 'logs.'   # 대화 로그 지표를 가리키는 이름의 머리
SAME_PCT = 3     # 그때와 이만큼(%)도 차이 나지 않으면 비슷하다고 본다
NUMBER = (int, float)
TEXT_KEYS = ('title', 'watch', 'key', 'label')   # 목표마다 글자로 적는 항목. then과 target은 숫자다


def _day(check):
    return datetime.strptime(check['day'], '%Y-%m-%d')


def _number(value):
    return isinstance(value, NUMBER) and not isinstance(value, bool) and math.isfinite(value)


def _valid(check):
    """읽은 점검이 쓸 수 있는 모양인가. 손으로 고쳤거나 다른 버전이 쓴 파일 때문에 리포트가 멈추지 않게 한다."""
    try:
        return (_day(check) and all(isinstance(check[k], str) for k in ('basis', 'setup')) and _number(check['score'])
                and len(check['targets']) > 0
                and all(_number(t['then']) and _number(t['target']) and all(isinstance(t[k], str) for k in TEXT_KEYS)
                        and isinstance(t['label'] % 1.5, str) for t in check['targets']))   # label은 숫자 하나를 넣는 표시 형식이다
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def load(path=DEFAULT_PATH):
    """적어 둔 점검 목록. 쓸 수 없는 것은 버리고 오래된 것부터 놓는다."""
    try:
        with open(os.path.expanduser(path), encoding='utf-8') as f:
            checks = json.load(f)['checks']
    except (OSError, ValueError, KeyError, TypeError):
        return []
    return sorted((c for c in checks if _valid(c)), key=_day) if isinstance(checks, list) else []


def save(checks, path=DEFAULT_PATH):
    path = os.path.expanduser(path)
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(dict(checks=checks[-KEEP:]), f, ensure_ascii=False, indent=2)
    os.replace(path + '.tmp', path)   # 쓰다가 멈춰도 앞서 적어 둔 점검은 남는다
    return path


def setup_id(values):
    """집계 조건(제외한 프로젝트, 묶은 폴더, 도구, 밤 시간대)을 짧은 값으로. 조건이 같아야 두 점검을 견줄 수 있다."""
    return hashlib.sha1(json.dumps(values, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()[:12]


def check(day, basis, score, setup, actions):
    """이번 점검에서 적어 둘 것. actions는 patterns가 고른 할 일이다."""
    return dict(day=day, basis=basis, score=score, setup=setup,
                targets=[dict(title=a['title'], watch=a['watch'], key=a['key'], label=a['label'], then=a['now_value'], target=a['target_value'])
                         for a in actions])


def record(checks, new):
    """새 점검을 더한 목록. 같은 날 같은 조건으로 다시 만들면 앞의 것을 바꾼다."""
    return sorted([c for c in checks if (c['day'], c['setup']) != (new['day'], new['setup'])] + [new], key=_day)[-KEEP:]


def pick(checks, setup, days_after, need):
    """견줄 지난 점검: 조건이 같고 그 뒤로 일한 날이 need일 이상인 것 중 가장 최근. setup이 None이면 조건을 가리지 않는다."""
    for c in reversed(checks):
        if setup in (None, c['setup']) and days_after(c['day']) >= need:
            return c
    return None


def read(part, key):
    """구간 수치(part)에서 key가 가리키는 값. 대화 로그가 없거나 그런 이름이 없으면 None."""
    value, names = (part['logs'], key[len(LOGS):]) if key.startswith(LOGS) else (part['core'], key)
    for name in names.split('.'):
        value = value.get(name) if isinstance(value, dict) else None
    return value if isinstance(value, NUMBER) else None


def status(then, target, now):
    """목표와 견준 지금: reached(닿음), closer(가까워짐), farther(멀어짐), same(비슷함), unknown(값 없음).

    낮추는 목표는 그때 값보다 크지 않고 올리는 목표는 그때 값보다 크다. patterns가 목표를 그렇게 잡는다.
    """
    if now is None:
        return 'unknown'
    down = target <= then   # 낮추는 목표인가
    if now <= target if down else now >= target:
        return 'reached'
    if abs(now - then) * 100 <= SAME_PCT * abs(then):
        return 'same'
    return 'closer' if (now < then) == down else 'farther'


def compare(check, part):
    """지난 점검의 목표마다 그 뒤의 값(now)과 상태(status)를 붙인다."""
    rows = []
    for t in check['targets']:
        now = read(part, t['key'])
        rows.append(dict(t, now=now, status=status(t['then'], t['target'], now)))
    return rows
