"""로그 읽기. 프롬프트 본문은 메모리에 남기지 않고 길이와 종류만 꺼낸다."""
import glob
import json
import os
from collections import namedtuple
from datetime import datetime

RawPrompt = namedtuple('RawPrompt', 't session project length pasted slash tool')
SessionLog = namedtuple('SessionLog', 'busy waits edits prs agents')
EDIT_TOOLS = {'Edit', 'Write', 'MultiEdit', 'NotebookEdit'}
AGENT_TOOLS = {'Agent', 'Task'}


def read_prompts(history_path, start, end):
    """직접 입력한 프롬프트를 시간순으로 돌려준다."""
    out = []
    if not os.path.exists(history_path):
        return out
    with open(history_path, encoding='utf-8', errors='replace') as fh:
        for line in fh:
            try:
                d = json.loads(line)
                t = datetime.fromtimestamp(d['timestamp'] / 1000)
            except Exception:
                continue
            if not (start <= t < end) or not d.get('sessionId'):
                continue
            text = d.get('display') or ''
            out.append(RawPrompt(t, d['sessionId'], d.get('project') or '', len(text),
                                 bool(d.get('pastedContents')), text.startswith('/'), 'claude'))
    out.sort(key=lambda p: p.t)
    return out


def _codex_session_dirs(sessions_dir, wanted):
    """Codex 세션 기록의 첫 줄에서 작업 폴더를 꺼낸다. 입력 기록에는 폴더가 없어서 여기서 채운다."""
    out = {}
    for path in glob.glob(os.path.join(sessions_dir, '**', 'rollout-*.jsonl'), recursive=True):
        sid = os.path.basename(path)[:-len('.jsonl')][-36:]
        if sid not in wanted:
            continue
        try:
            with open(path, encoding='utf-8', errors='replace') as fh:
                d = json.loads(fh.readline())
            out[sid] = (d.get('payload') or d).get('cwd') or ''
        except Exception:
            continue
    return out


def read_codex_prompts(codex_dir, start, end):
    """Codex에 직접 입력한 프롬프트. exec나 다른 도구가 부른 실행은 입력 기록에 남지 않는다."""
    path = os.path.join(codex_dir, 'history.jsonl')
    rows = []
    if not os.path.exists(path):
        return rows
    with open(path, encoding='utf-8', errors='replace') as fh:
        for line in fh:
            try:
                d = json.loads(line)
                t = datetime.fromtimestamp(d['ts'])
            except Exception:
                continue
            if start <= t < end and d.get('session_id'):
                text = d.get('text') or ''
                rows.append((t, d['session_id'], len(text), text.startswith('/')))
    dirs = _codex_session_dirs(os.path.join(codex_dir, 'sessions'), {r[1] for r in rows})
    return [RawPrompt(t, 'codex:' + sid, dirs.get(sid, ''), length, False, slash, 'codex') for t, sid, length, slash in rows]


Source = namedtuple('Source', 'id name read')
# 도구를 더하려면 읽는 함수를 만들고 여기에 한 줄을 넣는다. read(그 도구의 폴더, 시작, 끝)
SOURCES = (
    Source('claude', 'Claude Code', lambda d, a, b: read_prompts(os.path.join(d, 'history.jsonl'), a, b)),
    Source('codex', 'Codex', read_codex_prompts),
)
TOOL_NAMES = {src.id: src.name for src in SOURCES}


def read_all(dirs, start=datetime.min, end=datetime.max, only=None):
    """고른 도구의 입력을 합쳐 시간순으로 돌려준다. dirs는 {도구 id: 폴더}."""
    out = []
    for src in SOURCES:
        if (only is None or src.id in only) and dirs.get(src.id):
            out.extend(src.read(dirs[src.id], start, end))
    out.sort(key=lambda p: p.t)
    return out


def _local(ts):
    return datetime.fromisoformat(ts.replace('Z', '+00:00')).astimezone().replace(tzinfo=None)


def _is_tool_result(content):
    return isinstance(content, list) and content and isinstance(content[0], dict) and content[0].get('type') == 'tool_result'


def _is_human(d, content):
    origin = d.get('origin') or {}
    if origin.get('kind'):
        return origin['kind'] == 'human'
    return (not d.get('isMeta') and not d.get('promptSource')
            and isinstance(content, str) and not content.startswith('<'))


def _parse_session(path, start, end, max_silent):
    events, edits, prs, agents = [], [], [], []
    with open(path, 'rb') as fh:
        for line in fh:
            head = line[:80]
            is_pr = b'"type":"pr-link"' in head
            if not is_pr and not (b'"type":"assistant"' in line or b'"type":"user"' in line):
                continue
            try:
                d = json.loads(line)
                t = _local(d['timestamp'])
            except Exception:
                continue
            if not (start <= t < end):
                continue
            kind = d.get('type')
            if kind == 'pr-link':
                prs.append((t, d.get('prUrl')))
                continue
            if kind not in ('assistant', 'user') or d.get('isSidechain'):
                continue
            content = (d.get('message') or {}).get('content')
            if kind == 'assistant':
                for block in content if isinstance(content, list) else []:
                    if isinstance(block, dict) and block.get('type') == 'tool_use':
                        if block.get('name') in EDIT_TOOLS:
                            edits.append((t, (block.get('input') or {}).get('file_path')))
                        elif block.get('name') in AGENT_TOOLS:
                            agents.append(t)
                events.append((t, False, False))
            else:
                trigger = not _is_tool_result(content)
                events.append((t, trigger, trigger and _is_human(d, content)))
    if not events:
        return None
    events.sort(key=lambda e: e[0])
    busy, waits = [], []
    seg_start = seg_end = events[0][0]
    prev_trigger = events[0][1]
    for t, trigger, human in events[1:]:
        if human and not prev_trigger and (t - seg_end).total_seconds() < 4 * 3600:
            waits.append((t - seg_end).total_seconds())
        if trigger or (t - seg_end) > max_silent:
            busy.append((seg_start, seg_end))
            seg_start = t
        seg_end = t
        prev_trigger = trigger
    busy.append((seg_start, seg_end))
    return SessionLog([b for b in busy if b[1] > b[0]], waits, edits, prs, agents)


def read_session_logs(projects_dir, start, end, max_silent):
    """세션 id -> SessionLog. 기간 시작 전에 마지막으로 쓰인 파일은 열지 않는다."""
    logs = {}
    for path in glob.glob(os.path.join(projects_dir, '*', '*.jsonl')):
        try:
            if os.path.getmtime(path) < start.timestamp():
                continue
            log = _parse_session(path, start, end, max_silent)
        except OSError:
            continue
        if log:
            logs[os.path.basename(path)[:-len('.jsonl')]] = log
    return logs
