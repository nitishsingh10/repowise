"""The owner of the CommonJS export forms. A pattern reads comments and strings as code."""

from __future__ import annotations

import re

_EXPORTS_NAME = r"""["'`]exports["'`]"""
MODULE_EXPORTS_SOURCE = rf"\bmodule\s*(?:\.\s*exports\b|\[\s*{_EXPORTS_NAME}\s*\])"
CJS_EXPORT_TARGET_SOURCE = rf"(?:{MODULE_EXPORTS_SOURCE}|(?<![.\w$])exports)"
MODULE_EXPORTS_RE = re.compile(MODULE_EXPORTS_SOURCE)
MODULE_EXPORTS_TOKENS = ("module.exports", '"exports"', "'exports'", "`exports`")
CJS_NAMED_TARGET_RE = re.compile(rf"{CJS_EXPORT_TARGET_SOURCE}\s*\.\s*([\w$]+)")
CJS_EXPORT_MENTION_RE = re.compile(rf"{MODULE_EXPORTS_SOURCE}|(?<![\w$.])exports\.")
_MEMBER = r"(?:\.\s*[A-Za-z_$][\w$]*|\[[^\]\n]*\])"
_ASSIGN = r"\s*=(?![=>])"
_ONTO = r"\b(?:defineProperty|assign)\(\s*"

# CommonJS is a write to ``exports``, never a read: ``ext.exports``,
# ``const prev = module.exports`` or a local ``exports.enabled`` is ordinary
# code, and treating it as CommonJS kept every non-exported declaration in the
# file public. A write assigns ``module.exports`` (or a member of it) or a
# member of bare ``exports``, or ``Object.assign``/``defineProperty`` onto one.
EXPORTS_WRITE_RE = re.compile(
    rf"{MODULE_EXPORTS_SOURCE}(?:\s*{_MEMBER})*{_ASSIGN}"
    rf"|(?<![.\w$])exports(?:\s*{_MEMBER})+{_ASSIGN}"
    rf"|{_ONTO}(?:{MODULE_EXPORTS_SOURCE}|exports\b|module\s*,\s*{_EXPORTS_NAME})"
)
# A member ``exports`` of any name counts, since the name may be ``module``.
EXPORTS_RE = re.compile(
    rf"{MODULE_EXPORTS_SOURCE}|\bmodule\s*,\s*{_EXPORTS_NAME}|(?<![\w$])exports(?![\w$])"
)
# A whole-module ``module.exports = x`` (not an object of names) is the default;
# any member ``exports.name`` / ``module.exports.name``, or ``Object.assign`` /
# ``defineProperty`` onto the object, is a named export.
EXPORTS_DEFAULT_RE = re.compile(
    rf"^[ \t]*{MODULE_EXPORTS_SOURCE}[ \t]*=(?![=>])(?![ \t]*\{{)", re.MULTILINE
)
EXPORTS_MEMBER_RE = re.compile(
    rf"(?:{MODULE_EXPORTS_SOURCE}|\bexports)\s*(?:\.\s*[A-Za-z_$]|\[)"
    rf"|{_ONTO}(?:{MODULE_EXPORTS_SOURCE}|exports\b)"
)


def has_module_exports(text: str) -> bool:
    """Whether *text* contains a ``module.exports`` or ``module['exports']`` form."""
    return "exports" in text and MODULE_EXPORTS_RE.search(text) is not None


def is_module_exports(text: str) -> bool:
    """Whether *text* is exactly a ``module.exports`` or ``module['exports']`` target."""
    return "exports" in text and MODULE_EXPORTS_RE.fullmatch(text.strip()) is not None
