"""작업 폴더 경로를 (프로젝트, 작업 단위, 티켓)으로 바꾼다.

워크트리는 작업이 끝나면 지워지므로 경로 모양으로 먼저 판단하고,
폴더가 남아 있을 때만 git에 물어본다. 새 도구의 폴더 구조는 RULES에 규칙을 더해 대응한다.
규칙으로 알 수 없는 구조는 사용자가 알려 준 묶음(merge)으로 맞춘다.
"""
import os
import re
import subprocess
import unicodedata
from collections import namedtuple

Project = namedtuple('Project', 'repo unit ticket')
TICKET = re.compile(r'[A-Z][A-Z0-9]+-\d+')
MAIN = '기본 폴더'
HOME_REPO = '프로젝트 없는 일반 세션'   # 홈 폴더에서 연 세션. 프로젝트 수에는 넣지 않는다
CONTAINERS = {'orca', 'conductor', 'worktrees', 'workspaces', 'repos', 'projects', 'Projects',
              'src', 'dev', 'work', 'code', 'git', 'workspace', 'Documents', 'Developer'}


def _after(parts, name):
    return parts.index(name) if name in parts else -1


def _rule_workspaces(parts, _path):
    i = _after(parts, 'workspaces')
    if i < 0 or len(parts) <= i + 1:
        return None
    return parts[i + 1], (parts[i + 2] if len(parts) > i + 2 else MAIN)


def _rule_worktrees(parts, _path):
    i = _after(parts, 'worktrees')
    if i < 0 or len(parts) <= i + 1:
        return None
    if i >= 2 and parts[i - 1] == '.claude':
        return parts[i - 2], parts[i + 1]
    if len(parts) > i + 2:
        return parts[i + 1], parts[i + 2]
    m = TICKET.search(parts[i + 1])
    if m and m.start() > 0:
        return parts[i + 1][:m.start()].rstrip('-_'), parts[i + 1][m.start():]
    return parts[i + 1], MAIN


INSIDE_REPO = ('.worktrees', '.trees')   # 저장소 안에 워크트리를 두는 폴더 이름
SEPARATORS = '-_.@'


def _rule_dot_worktrees(parts, _path):
    for i, p in enumerate(parts[:-1]):
        if p in INSIDE_REPO:                       # 저장소/.worktrees/이름
            if i >= 1:
                return parts[i - 1], parts[i + 1]
        elif p.endswith('.worktrees'):             # 저장소.worktrees/이름
            return p[:-len('.worktrees')], parts[i + 1]
    return None


_REMOTE_OWNER = {}   # 원격 저장소 -> 처음 본 프로젝트 이름. 같은 저장소를 여러 번 클론해 쓰는 경우를 묶는다


def _remote_key(main_root):
    try:
        out = subprocess.run(['git', '-C', main_root, 'config', '--get', 'remote.origin.url'], capture_output=True, text=True, timeout=5)
    except Exception:
        return None
    url = out.stdout.strip().lower().rstrip('/')
    if not url:
        return None
    if url.endswith('.git'):
        url = url[:-4]
    return '/'.join(re.split(r'[/:]', url)[-2:])   # 주소 형식(ssh, https)이 달라도 같은 저장소로 본다


def _rule_git(parts, path):
    if not os.path.isdir(path):
        return None
    try:
        out = subprocess.run(['git', '-C', path, 'rev-parse', '--path-format=absolute', '--show-toplevel', '--git-common-dir'],
                             capture_output=True, text=True, timeout=5)
    except Exception:
        return None
    lines = out.stdout.strip().splitlines()
    if out.returncode != 0 or len(lines) < 2:
        return None
    top, common = lines[0], lines[1]
    main_root = os.path.dirname(common) if os.path.basename(common) == '.git' else top
    if os.path.expanduser('~') == main_root:
        return None
    name = os.path.basename(main_root)
    owner = _REMOTE_OWNER.setdefault(_remote_key(main_root) or main_root, name)
    if owner != name:                               # 같은 저장소의 다른 클론
        return owner, (name if top == main_root else os.path.basename(top))
    return name, (MAIN if top == main_root else os.path.basename(top))


def _rule_sibling(_parts, path):
    """지워진 워크트리: 옆에 `저장소`가 남아 있고 이름이 `저장소-무엇`인 폴더."""
    folder = path
    for _depth in range(4):
        parent, name = os.path.split(folder)
        if not name or parent == folder:
            return None
        for k in range(len(name) - 1, 0, -1):
            if name[k] in SEPARATORS and os.path.exists(os.path.join(parent, name[:k], '.git')):
                return name[:k], name[k + 1:]
        folder = parent
    return None


def _rule_fallback(parts, _path):
    rest = list(parts)
    while len(rest) > 1 and rest[0] in CONTAINERS:
        rest = rest[1:]
    if not rest:
        return HOME_REPO, MAIN
    m = TICKET.search(rest[0])
    if m and m.start() > 0:                         # 저장소-티켓 모양의 폴더
        return rest[0][:m.start()].rstrip(SEPARATORS), rest[0][m.start():]
    return rest[0], MAIN


RULES = (_rule_workspaces, _rule_worktrees, _rule_dot_worktrees, _rule_git, _rule_sibling, _rule_fallback)
# 리포트에 "어떻게 알아봤는지"를 적을 때 쓰는 이름
HOW = {_rule_workspaces: '도구가 만든 워크트리 경로', _rule_worktrees: '도구가 만든 워크트리 경로', _rule_dot_worktrees: '도구가 만든 워크트리 경로',
       _rule_git: 'git으로 확인', _rule_sibling: '지워진 워크트리로 추정', _rule_fallback: '폴더 이름으로만 구분'}


def norm(name):
    """폴더 이름 비교용. macOS는 한글 폴더 이름을 풀어서 저장한다."""
    return unicodedata.normalize('NFC', name).strip().lower()


class Resolver:
    """경로 해석 결과를 기억해 두고 같은 경로는 다시 계산하지 않는다."""

    def __init__(self, home=None, merge=None):
        self.home = home or os.path.expanduser('~')
        self.merge = {norm(a): b for a, b in (merge or {}).items()}   # 폴더 이름 -> 묶을 프로젝트
        self.how = {}                                                  # 경로 -> (알아본 방법, 프로젝트)
        self._cache = {}

    def resolve(self, path):
        if path not in self._cache:
            self._cache[path] = self._resolve(path)
        return self._cache[path]

    def _resolve(self, path):
        clean = (path or '').rstrip('/')
        if clean in ('', self.home):
            return Project(HOME_REPO, MAIN, None)
        rel = os.path.relpath(clean, self.home) if clean.startswith(self.home + '/') else clean
        parts = [p for p in rel.split('/') if p]
        for rule in RULES:
            hit = rule(parts, clean)
            if hit:
                repo, unit = hit
                how = HOW[rule]
                if norm(repo) in self.merge:
                    repo, unit, how = self.merge[norm(repo)], (repo if unit == MAIN else unit), '직접 묶음'
                self.how[path] = (how, repo)
                m = TICKET.search(unit)
                return Project(repo, unit, m.group(0) if m else None)
        return Project(HOME_REPO, MAIN, None)


class Namer:
    """리포트에 쓸 이름. alias 모드는 프로젝트와 작업 이름을 가린다."""

    def __init__(self, mode, repos_by_weight):
        self.mode = mode
        named = [r for r in repos_by_weight if r != HOME_REPO]
        self._repo = {r: self._label(i) for i, r in enumerate(named)}
        self._repo[HOME_REPO] = HOME_REPO

    @staticmethod
    def _label(i):
        letters = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
        return '프로젝트 ' + (letters[i] if i < 26 else str(i + 1))

    def repo(self, name):
        return name if self.mode == 'real' else self._repo.get(name, '프로젝트 ?')
