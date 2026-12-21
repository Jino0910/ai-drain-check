"""사람마다 다른 설정(제외할 프로젝트, 묶을 폴더, 기준선)을 스킬 폴더 밖에 둔다.

스킬 폴더를 그대로 나눠 써도 개인 설정은 따라가지 않는다.
저장한 값을 스크립트가 알아서 적용하지는 않는다. 미리 보기에서 보여 주고, 쓸지는 실행하는 쪽이 정한다.
"""
import json
import os

DEFAULT_PATH = '~/ai-drain-check/settings.json'
KEYS = ('exclude', 'merge', 'baseline')


def load(path=DEFAULT_PATH):
    try:
        with open(os.path.expanduser(path), encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    return {k: data[k] for k in KEYS if data.get(k)} or None


def save(values, path=DEFAULT_PATH):
    path = os.path.expanduser(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump({k: values[k] for k in KEYS if values.get(k)}, f, ensure_ascii=False, indent=2)
    return path
