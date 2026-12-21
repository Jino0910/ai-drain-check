"""측정 기준값. 판정 기준은 연구 수치가 아니라 경험칙이라 여기서 한곳에 모아 고친다."""
from datetime import timedelta

GAP = timedelta(minutes=30)         # 이 안에 다시 입력하면 그 세션을 계속 다루는 중으로 본다
TAIL = timedelta(minutes=10)        # 마지막 입력 뒤 결과를 기다리는 시간
FOCUS_MIN = 25                      # 한 작업에 이만큼 머물면 집중 블록
BREAK_MIN = 15                      # 이만큼 비면 쉰 것으로 본다
LONG_STRETCH_MIN = 180              # 쉬지 않고 이어진 구간으로 셀 길이
MAX_SILENT = timedelta(minutes=30)  # AI 로그가 이만큼 조용하면 멈춘 것으로 본다
SHORT_LEN = 15                      # 이하면 짧은 확인
LONG_LEN = 80                       # 넘으면 긴 지시
NIGHT_START, NIGHT_END = 21, 6      # 근무 외 시간 기본값
MIN_WEEK_PROMPTS_REPO = 5           # 한 주에 이만큼 입력해야 그 주에 맡은 프로젝트로 센다
MIN_WEEK_PROMPTS_UNIT = 3           # 작업(워크트리)도 같은 방식
RETURN_MIN = 10                     # 떠난 세션에 이 안에(분) 다시 입력하면 다녀온 것으로 본다
SOON_MIN = 1                        # 떠난 뒤 이 안에(분) 끝난 AI 실행은 조금만 기다리면 됐던 것으로 센다
FOLLOWUP_MIN_DAYS = 3               # 지난 점검 뒤로 일한 날이 이만큼은 돼야 그때 목표와 견준다
FOLLOWUP_FEW_DAYS = 7               # 그 뒤로 일한 날이 이보다 적으면 수치가 크게 움직일 수 있다고 적는다

# 지표별 (보통 시작, 높음 시작, 클수록 부담인가)
THRESHOLDS = {
    'switches_per_hour':   (4, 8, True),
    'cross_per_hour':      (1.5, 3, True),
    'avg_open':            (1.5, 2.5, True),
    'focus_share':         (50, 30, False),
    'night_share':         (10, 20, True),
    'repos_per_week':      (3, 5, True),
    'units_per_week':      (5, 10, True),
    'unfinished_share':    (30, 50, True),
    'hourly_units_p90':    (3, 5, True),
}
LEVELS = ('낮음', '보통', '높음')


def level(key, value):
    """지표 값을 부담 수준(낮음/보통/높음)으로 바꾼다."""
    mid, high, worse_up = THRESHOLDS[key]
    if value is None:
        return None
    if worse_up:
        return LEVELS[2] if value >= high else LEVELS[1] if value >= mid else LEVELS[0]
    return LEVELS[2] if value < high else LEVELS[1] if value < mid else LEVELS[0]

# 리포트가 문제 정의의 기준으로 삼는 영상
VIDEO = dict(title='AI가 코딩을 다 해주는데 왜 더 피곤할까?', channel='실용주의 개발', url='https://youtu.be/q2EprqS4US4')
SESSION_CAP = 3   # 영상 화자가 줄여 본 동시 세션 수(두세 개)

# 피로도 점수: (id, 이름, 지표, 0점인 값, 만점인 값, 표시). 항목마다 SCORE_ITEM_MAX점이고 합이 100점이다.
# 기준값은 연구 수치가 아니라 한 사람의 1년 기록에서 잡은 값이다. 팀 기록이 모이면 여기서 고친다.
SCORE_ITEM_MAX = 20
SCORE_ITEMS = (
    ('switch', '하루 전환', 'switches_per_day', 0, 60, '%g번'),
    ('open', '동시에 연 세션', 'avg_open', 1, 2.5, '%g개'),
    ('spread', '하루 작업 폴더', 'units_per_day', 1, 8, '%g개'),
    ('broken', '한 작업 폴더에 오래 머문 시간', 'focus_share', 80, 20, '%g%%'),
    ('night', '하루 밤 작업', 'night_hours_per_day', 0, 3, '%g시간'),
)
SCORE_LEVELS = (0, 25, 50, 75, 100)   # 점수 읽는 법 표에 보여 주는 기준 점수
SCORE_CHANGE_MIN = 3               # 두 구간의 점수 차이가 이보다 작으면 달라졌다고 쓰지 않는다

# 꾸준히 쓴 기간만 집계한다
USED_MONTH_MIN_DAYS = 5            # 한 달에 이만큼 입력한 날이 있어야 "쓴 달"로 본다
AUTO_WINDOWS = ((12, 9), (6, 5), (3, 2))   # (최근 몇 달, 그중 쓴 달이 몇 달 이상이면 고르는가). 앞에서부터 본다
RECENT_MONTHS = 3                  # 긴 기간을 볼 때 아래에 따로 보여 주는 최근 구간
LATEST_DAYS = 28                   # "지금"으로 보는 구간. 고른 기간이 이것의 두 배보다 길 때 따로 보여 준다

# 점수 구간에 붙이는 이름: (이 점수 미만, 이름, 뜻). 좋고 나쁨이 아니라 일하는 방식을 말한다
SCORE_STAGES = (
    (25, '한 번에 하나', '세션 하나로 한 작업을 한다'),
    (50, '가끔 오감', '주로 한 작업에 머물고 가끔 다른 세션으로 옮긴다'),
    (75, '오가는 게 기본', '한 작업에 머무는 시간보다 세션을 오가는 시간이 많다'),
    (101, '계속 옮김', '세션 여러 개를 띄워 놓고 쉬지 않고 옮겨 다닌다'),
)
