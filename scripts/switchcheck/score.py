"""피로도 점수. 하루 기준 수치를 고정된 식으로 0~100점으로 바꾼다.

누가 돌려도 같은 식이라 서로 견줄 수 있다. 느끼는 피로를 잰 값이 아니라 전환 기록으로 계산한 지수다.
항목과 기준값은 config.SCORE_ITEMS에 있고, 항목을 더하려면 거기에 한 줄을 넣는다.
"""
from . import config as C


def _points(value, zero, full):
    ratio = (value - zero) / (full - zero)
    return round(max(0.0, min(1.0, ratio)) * C.SCORE_ITEM_MAX, 1)


def _capped(value, zero, full):
    """만점 기준을 넘었는가. 넘은 만큼은 점수에 들어가지 않는다."""
    return value > full if full > zero else value < full


def items(m):
    """항목별 점수. m은 metrics.core()가 낸 수치. capped는 만점 기준(full)을 넘었다는 뜻이고, rising은 값이 클수록 점수가 오르는 항목이다."""
    return [dict(id=item_id, name=name, points=_points(m[key], zero, full), max=C.SCORE_ITEM_MAX, value=label % m[key],
                 capped=_capped(m[key], zero, full), full=label % full, rising=full > zero)
            for item_id, name, key, zero, full, label in C.SCORE_ITEMS]


def changes(before, after):
    """두 구간의 항목별 점수 차이. 총점이 움직인 쪽으로 많이 달라진 항목부터 놓는다."""
    was = {i['id']: i for i in items(before)}
    rows = [dict(id=i['id'], name=i['name'], before=was[i['id']]['value'], after=i['value'],
                 diff=round(i['points'] - was[i['id']]['points'], 1)) for i in items(after)]
    way = -1 if total(after) < total(before) else 1
    return sorted(rows, key=lambda r: -r['diff'] * way)


def total(m):
    return round(sum(i['points'] for i in items(m)))


def reference(level):
    """모든 항목이 같은 비율일 때 그 점수가 되는 하루. 점수가 어느 정도인지 읽는 기준으로 쓴다."""
    out = []
    for _id, _name, _key, zero, full, label in C.SCORE_ITEMS:
        text = label % round(zero + (full - zero) * level / 100.0, 1)
        if level >= 100:
            text += ' 이상' if full > zero else ' 이하'
        elif level <= 0 and full < zero:
            text += ' 이상'
        out.append(text)
    return out


def stage(points):
    """점수가 속한 구간의 (이름, 뜻)."""
    for below, name, meaning in C.SCORE_STAGES:
        if points < below:
            return name, meaning
    return C.SCORE_STAGES[-1][1:]
