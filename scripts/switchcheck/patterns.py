"""유형 판별과 유형별 액션. 유형을 더하려면 PATTERNS에 항목을 하나 추가한다.

severity는 1이면 config의 높음 기준에 닿았다는 뜻이고, 유형끼리 순서를 정하는 데만 쓴다.
문장은 사실 하나만 짧게 쓴다. 수치는 하루 기준으로 쓴다.
"""
from . import config as C


def _dur(seconds):
    if seconds is None:
        return '-'
    seconds = int(round(seconds))
    if seconds < 60:
        return '%d초' % seconds
    m, s = divmod(seconds, 60)
    return '%d분 %d초' % (m, s) if s else '%d분' % m


def _action(title, how, watch, key, label, now, target):
    """key는 지켜볼 지표의 이름이고(대화 로그 지표는 logs.으로 시작), label은 표시 형식, now와 target은 숫자다."""
    return dict(title=title, how=how, watch=watch, now=label % now, target=label % target,
                key=key, label=label, now_value=now, target_value=target)


def _down(value, ratio):
    return round(value * ratio, 1)


def _lower(value, by, floor):
    """value에서 by만큼 낮춘 목표. floor 아래로는 내리지 않고, 이미 그 아래면 지금 값을 지킨다."""
    return min(value, max(floor, round(value - by)))


def _parallel_tickets(m, logs):
    lv = m['by_level']['same_repo']
    per_day = m['level_per_day']['same_repo']
    if lv['share'] < 35 or m['units_per_week'] < C.THRESHOLDS['units_per_week'][0]:
        return None
    return dict(
        severity=max(lv['share'] / 50, m['units_per_week'] / C.THRESHOLDS['units_per_week'][1]),
        evidence='하루 전환 %g번 중 %g번이 같은 프로젝트의 다른 작업 폴더로 간 것이다.' % (m['switches_per_day'], per_day),
        actions=[
            _action('동시에 여는 작업 폴더를 줄인다', '새 작업 폴더를 열기 전에 열려 있는 것 하나를 끝내거나 멈춘다.',
                    '하루에 다룬 작업 폴더', 'units_per_day', '%g개', m['units_per_day'], max(1.0, round(m['units_per_day'] - 1, 1))),
            _action('비슷한 티켓은 한 세션에서 차례로 처리한다', '영역이 같은 작은 티켓은 폴더를 나누지 않고 순서대로 넘긴다.',
                    '같은 프로젝트 안 전환', 'level_per_day.same_repo', '하루 %g번', per_day, _down(per_day, 0.7)),
        ])


def _cross_project(m, logs):
    lv = m['by_level']['cross']
    per_day = m['level_per_day']['cross']
    if lv['per_hour'] < C.THRESHOLDS['cross_per_hour'][0] or m['repos_per_week'] < C.THRESHOLDS['repos_per_week'][0]:
        return None
    return dict(
        severity=lv['per_hour'] / C.THRESHOLDS['cross_per_hour'][1],
        evidence='하루 %g번 다른 프로젝트로 넘어간다. 하루에 프로젝트 %g개를 다룬다.' % (per_day, m['repos_per_day']),
        actions=[
            _action('프로젝트별로 시간대를 나눈다', '오전은 A, 오후는 B처럼 정하고 다른 프로젝트 요청은 메모해 두었다가 모아서 처리한다.',
                    '다른 프로젝트로 전환', 'level_per_day.cross', '하루 %g번', per_day, _down(per_day, 0.6)),
        ])


def _session_sprawl(m, logs):
    lv = m['by_level']['same_unit']
    per_day = m['level_per_day']['same_unit']
    if lv['share'] < 35:
        return None
    return dict(
        severity=lv['share'] / 50,
        evidence='하루 전환 %g번 중 %g번이 같은 작업 폴더에서 세션만 바꾼 것이다.' % (m['switches_per_day'], per_day),
        actions=[
            _action('한 작업 폴더에는 세션 하나를 기본으로 한다', '곁가지 조사는 서브에이전트에 맡기고, 끝난 세션은 바로 닫는다.',
                    '같은 작업 폴더의 세션 전환', 'level_per_day.same_unit', '하루 %g번', per_day, _down(per_day, 0.6)),
        ])


def _waiting_switch(m, logs):
    if not logs or logs['unfinished_share'] < C.THRESHOLDS['unfinished_share'][0]:
        return None
    soon = logs['left_soon_per_day']
    if soon >= 1:   # 조금만 기다리면 끝났을 실행이 하루 한 번은 있을 때
        then = '그중 %g%%는 떠난 뒤 %d분 안에 실행이 끝났다.' % (logs['left_soon_share'], C.SOON_MIN)
        wait = _action('곧 끝날 실행은 기다린다', '맡기고 %d분은 그 세션에 머문다. 그 안에 끝나면 결과를 확인하고 넘어간다.' % C.SOON_MIN,
                       '떠난 뒤 %d분 안에 끝난 실행' % C.SOON_MIN, 'logs.left_soon_per_day', '하루 %g번', soon, _down(soon, 0.5))
    else:
        then = '그때 돌던 실행은 중앙값 %s 길이다.' % _dur(logs['left_run_median_s'])
        wait = _action('5분 안에 끝날 실행은 기다린다', '결과를 확인하고 넘어간다. 오래 걸릴 일만 맡기고 떠난다.',
                       'AI 실행 중에 떠난 전환', 'logs.unfinished_share', '%g%%', logs['unfinished_share'], _lower(logs['unfinished_share'], 15, 20))
    return dict(
        severity=logs['unfinished_share'] / C.THRESHOLDS['unfinished_share'][1],
        evidence='전환의 %g%%가 AI 실행이 끝나기 전에 일어난다. %s' % (logs['unfinished_share'], then),
        actions=[
            wait,
            _action('떠날 때 돌아와서 볼 것을 한 줄 적는다', '예: "돌아오면 diff에서 테스트 코드만 바뀌었는지 확인".',
                    '응답 뒤 10분 넘게 놓아 둔 비율', 'logs.wait_over10', '%g%%', logs['wait_over10'], _lower(logs['wait_over10'], 5, 5)),
        ])


def _quick_ping(m, logs):
    short = m['by_kind']['short']
    if short['share'] < 25 or short['switch_prob'] < 33 or m['switch_under60'] < 40:
        return None
    return dict(
        severity=m['switch_under60'] / 50,
        evidence='입력의 %g%%가 %d자 이하이고, 전환의 %g%%가 1분 안에 일어난다.' % (short['share'], C.SHORT_LEN, m['switch_under60']),
        actions=[
            _action('첫 지시에 끝낼 조건을 같이 적는다', '"계속", "커밋해줘" 같은 짧은 입력이 줄어든다. 자주 승인하는 명령은 허용 목록에 넣는다.',
                    '1분 안에 일어난 전환', 'switch_under60', '%g%%', m['switch_under60'], _lower(m['switch_under60'], 10, 20)),
        ])


def _fragmented(m, logs):
    if m['focus_share'] >= C.THRESHOLDS['focus_share'][0]:
        return None
    return dict(
        severity=C.THRESHOLDS['focus_share'][1] / max(m['focus_share'], 1),
        evidence='한 작업 폴더에 %d분 이상 머문 시간이 하루 %g시간이다. 사용 시간의 %g%%다.' % (C.FOCUS_MIN, m['focus_hours_per_day'], m['focus_share']),
        actions=[
            _action('하루에 %d분 블록을 먼저 잡는다' % C.FOCUS_MIN, '가장 어려운 일 하나를 골라 그동안은 그 작업 폴더에만 입력한다.',
                    '한 작업 폴더에 머문 시간', 'focus_hours_per_day', '하루 %g시간', m['focus_hours_per_day'], round(m['focus_hours_per_day'] + 0.5, 1)),
        ])


def _overtime(m, logs):
    weekend_rate = m['weekend_days'] / m['weeks']
    if m['night_share'] < C.THRESHOLDS['night_share'][0] and weekend_rate < 1:
        return None
    start, end = m['night']
    return dict(
        severity=max(m['night_share'] / C.THRESHOLDS['night_share'][1], weekend_rate / 2),
        evidence='밤(%d시~%d시) 작업이 하루 %g시간이다. 주말에 일한 날은 %d일이다.' % (start, end, m['night_hours_per_day'], m['weekend_days']),
        actions=[
            _action('하루를 끝내는 시각을 정한다', '그 시각 뒤에는 새 세션을 열지 않고, 열린 세션에 메모만 남기고 닫는다.',
                    '밤 작업', 'night_hours_per_day', '하루 %g시간', m['night_hours_per_day'], _down(m['night_hours_per_day'], 0.6)),
        ])


PATTERNS = (
    ('parallel_tickets', '같은 프로젝트의 여러 작업 폴더를 오간다', _parallel_tickets),
    ('cross_project', '여러 프로젝트를 오간다', _cross_project),
    ('session_sprawl', '같은 작업 폴더에 세션을 여러 개 띄운다', _session_sprawl),
    ('waiting_switch', 'AI 실행이 끝나기 전에 다른 세션으로 간다', _waiting_switch),
    ('quick_ping', '짧은 입력을 여러 세션에 돌린다', _quick_ping),
    ('fragmented', '한 작업 폴더에 오래 머무는 시간이 적다', _fragmented),
    ('overtime', '밤과 주말에도 일한다', _overtime),
)


def detect(core, logs):
    """해당하는 유형을 심한 순서로 돌려준다."""
    found = []
    for pid, name, test in PATTERNS:
        hit = test(core, logs)
        if hit:
            found.append(dict(id=pid, name=name, **hit))
    found.sort(key=lambda p: -p['severity'])
    return found
