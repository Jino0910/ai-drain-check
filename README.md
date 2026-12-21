# ai-drain-check

AI 사용 피로도 점검. AI 코딩 도구가 일을 대신하는데도 더 피곤한 이유를 내 기록으로 확인하는 Claude Code 스킬이다.

이 컴퓨터에 남은 Claude Code와 Codex 입력 기록을 읽어, 세션을 얼마나 자주 오가며 일하는지를 100점 만점의 점수와 HTML, PDF 리포트로 보여 준다.

## 설치

두 가지 방법 가운데 하나만 고른다. 둘 다 설치하면 같은 스킬이 두 개 보인다.

필요한 것은 macOS, Claude Code, macOS에 기본으로 들어 있는 `python3`(3.9 이상)이다. 따로 설치할 것은 없다. Chrome이 있으면 PDF도 만든다.

### 방법 1. 플러그인으로 설치 (마켓플레이스)

터미널에서 두 줄을 실행한다.

```bash
claude plugin marketplace add Jino0910/ai-drain-check
claude plugin install ai-drain-check@ai-drain-check
```

설치한 뒤 Claude Code를 새로 열거나 `/reload-plugins`를 실행한다. 부르는 이름은 `/ai-drain-check:ai-drain-check`다.

### 방법 2. 스킬 폴더에 직접 설치

터미널에서 한 줄을 실행한다. `~/.claude/skills/ai-drain-check`에 스킬 파일을 넣는다.

```bash
rm -rf /tmp/ai-drain-check && git clone --depth 1 https://github.com/Jino0910/ai-drain-check.git /tmp/ai-drain-check && sh /tmp/ai-drain-check/install.sh
```

부르는 이름은 `/ai-drain-check`다. 보이지 않으면 `/reload-skills`를 실행한다.

| | 방법 1. 플러그인 | 방법 2. 직접 설치 |
|---|---|---|
| 설치 | 두 줄 | 한 줄 |
| 부르는 이름 | `/ai-drain-check:ai-drain-check` | `/ai-drain-check` |
| 관리 | Claude Code의 `/plugin` 화면 | 폴더를 직접 관리 |

## 실행

Claude Code에서 슬래시 명령을 입력하거나 말로 요청한다.

```
/ai-drain-check
```

```
AI 사용 피로도 점검해줘
```

묻지 않고 바로 리포트를 만든다. 기본값은 전체 점검, 기록이 있는 프로젝트 전부, 꾸준히 쓴 기간(1년, 안 되면 6개월, 3개월)이다. 바꾸고 싶은 것만 말하면 된다.

| 말하는 예 | 바뀌는 것 |
|---|---|
| `최근 4주만` | 기간 |
| `OO 프로젝트는 제외하고` | 집계에서 제외할 프로젝트 |
| `전환 부담 위주로` | 리포트의 관점 |
| `2~5월을 기준으로 견줘줘` | 덜 피곤했던 때를 기준선으로 |
| `이번 주 어땠는지만 짧게` | 리포트 없이 이번 주 점수와 지난 목표만 |

리포트는 `~/ai-drain-check/<기간>/`에 `report.html`과 `report.pdf`로 생긴다.

## 리포트에 나오는 것

- **피로도 점수**: 가장 최근 4주의 점수와 그 뜻, 평소보다 몇 점 높고 어느 항목에서 올랐는지
- **점수 읽는 법**: 점수가 어느 구간(한 번에 하나, 가끔 오감, 오가는 게 기본, 계속 옮김)인지와 다섯 항목별 점수, 기준을 넘은 항목
- **나의 패턴**: 하루 평균, 전환이 주로 생기는 곳, 떠났던 세션으로 돌아오는 비율, 프로젝트별, 도구별, 월별 추이
- **피로도를 낮추려면**: 내 기록에서 고른 할 일과 목표 수치. 다음 점검에서는 지난 목표와 그 뒤의 수치를 나란히 보여 준다

점수는 다섯 항목을 20점씩 더한다: 하루 전환 횟수, 동시에 연 세션 수, 하루에 다룬 작업 폴더 수, 한 작업 폴더에 오래 머문 시간, 밤 작업 시간.

## 내 기록은 내 컴퓨터 안에서만 쓴다

- **읽는 것**: `~/.claude/history.jsonl`, `~/.claude/projects/`의 세션 로그, `~/.codex/`의 입력 기록. 입력한 시각, 세션, 작업 폴더, 글자 수만 쓴다.
- **리포트에 넣지 않는 것**: 입력한 내용, 티켓 번호, 워크트리 이름
- **밖으로 나가는 것**: 없다. 스크립트는 파이썬 기본 기능만 쓰고 네트워크를 쓰는 코드가 없다. 바깥 프로그램은 내 컴퓨터의 `git`(어느 저장소의 워크트리인지 확인)과 Chrome(PDF 변환)만 부른다.
- **남는 것**: `~/ai-drain-check/` 아래의 리포트, 내 설정 파일(`settings.json`), 점검 때 고른 목표(`goals.json`: 날짜, 점수, 지표 이름과 숫자)

## 업데이트와 제거

방법 1로 설치한 경우:

```bash
claude plugin marketplace update ai-drain-check
claude plugin update ai-drain-check@ai-drain-check
```

```bash
claude plugin uninstall ai-drain-check@ai-drain-check
claude plugin marketplace remove ai-drain-check
```

방법 2로 설치한 경우 업데이트는 설치할 때 쓴 한 줄을 다시 실행한다. 지울 때는 폴더를 지운다.

```bash
rm -rf ~/.claude/skills/ai-drain-check
```

리포트, 내 설정, 지난 목표는 스킬 밖(`~/ai-drain-check/`)에 있어서 업데이트해도 남는다. 함께 지우려면 `rm -rf ~/ai-drain-check`를 실행한다.

## 알아 둘 것

- 점수는 세션 전환 기록으로 계산한 값이고, 느끼는 피로를 직접 잰 값은 아니다. 몇 점부터 피곤한지 가르는 기준은 없다. 덜 피곤했던 때의 점수를 기준선으로 두고 견줘 본다.
- 누가 돌려도 같은 식이라 서로 견줄 수 있다. 다만 항목별 기준값은 한 사람의 1년 기록으로 정한 임시값이다.
- 워크트리 없이 한 폴더에서 브랜치만 바꿔 가며 일하면 작업 폴더 하나로 세어서 전환이 실제보다 적게 나온다.
- Claude Code와 Codex 밖의 도구, 브라우저, 메신저, 회의로 생긴 전환은 세지 못한다.
- macOS에서만 확인했다.

## Claude 없이 직접 실행하기

```bash
python3 scripts/run.py --list                        # 기간과 프로젝트 목록만 본다
python3 scripts/run.py --last auto --format pdf      # 리포트를 만든다
python3 scripts/run.py --last 4w --exclude 이름1,이름2 # 최근 4주, 프로젝트 두 개를 제외한다
python3 scripts/run.py --last 1w --compare previous --format text   # 리포트 없이 이번 주 숫자만 본다
```

수치 정의는 `references/metrics.md`, 고를 수 있는 항목은 `references/questions.md`에 있다.

## 테스트

```bash
python3 -m unittest discover -s tests
```

가짜 기록을 만들어 점수와 수치가 그대로인지, 관점마다 리포트가 끝까지 만들어지는지, 지난 목표를 적고 견주는 흐름이 맞는지 확인한다. 내 기록과 설정 파일은 읽지도 바꾸지도 않는다.
