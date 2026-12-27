import os
import re

_KEY = re.compile(r"nvapi-[A-Za-z0-9_\-]+|gsk_[A-Za-z0-9]+")
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")


def redact(text):
    return _KEY.sub("***", text)

def safe_output(text):
    return _CONTROL.sub("", text)

def is_inside(path, folder):
    root = os.path.realpath(folder)
    try:
        return os.path.commonpath([root, os.path.realpath(path)]) == root
    except ValueError:
        return False

def doc_path(name, folder):
    """Turn a user-supplied document name into a path directly inside folder."""
    if not name or name in (".", "..") or os.path.basename(name) != name or "\\" in name:
        raise ValueError("Use a file name only, without folders.")
    return os.path.join(folder, name)

def neutralise_tags(text):
    """Stop document text from closing or opening the prompt's source tags."""
    return re.sub(r"<(\s*/?\s*(sources?|question)\b)", r"&lt;\1", text, flags=re.I)