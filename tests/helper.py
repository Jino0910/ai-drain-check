"""테스트가 함께 쓰는 준비 코드: 스크립트 경로를 잡고 가짜 기록을 한 번 만들어 계산해 둔다."""
import os
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, '..', 'scripts')
sys.path.insert(0, SCRIPTS)
sys.path.insert(0, HERE)

import fixture  # noqa: E402

fixture.use_kst()
from switchcheck import config as C, metrics, projects, sources  # noqa: E402

_made = {}


def sample():
    """가짜 기록으로 계산한 (입력 목록, 입력 기록 지표, 대화 로그 지표, claude 폴더, codex 폴더)."""
    if not _made:
        tmp = tempfile.TemporaryDirectory()
        claude, codex = fixture.build(tmp.name)
        events = metrics.to_events(sources.read_all(dict(claude=claude, codex=codex)), projects.Resolver())
        logs = sources.read_session_logs(os.path.join(claude, 'projects'), fixture.START, fixture.END, C.MAX_SILENT)
        _made.update(tmp=tmp, value=(events, metrics.core(events), metrics.from_logs(events, logs), claude, codex))
    return _made['value']
