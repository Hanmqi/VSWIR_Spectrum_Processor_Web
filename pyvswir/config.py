import json
from pathlib import Path


def save_config(path, config):
    Path(path).write_text(json.dumps(config, indent=2), encoding="utf-8")


def load_config(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))
