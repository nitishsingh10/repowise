"""Tests for unified CommonJS export form matching (including ``module["exports"]``)."""

from __future__ import annotations

import json

from tree_sitter import Parser

from repowise.core.analysis.health.refactoring.reuse_names import exported_later
from repowise.core.ingestion.commonjs_exports import (
    CJS_EXPORT_MENTION_RE,
    CJS_NAMED_TARGET_RE,
    has_module_exports,
    is_module_exports,
)
from repowise.core.ingestion.extractors.bindings.ts_js import cjs_statement_is_reexport
from repowise.core.ingestion.framework_routes_fastify import fastify_plugins
from repowise.core.ingestion.framework_routes_next_pages import next_pages_api_verbs
from repowise.core.ingestion.parser.grammars import _get_language
from repowise.core.ingestion.resolvers.typescript import _exported_value
from repowise.core.workspace.extractors.base import ScanContext
from repowise.core.workspace.extractors.http.commonjs import exports_mounts
from repowise.core.workspace.extractors.http.express import _named_export_re
from repowise.core.workspace.extractors.http.express_handed import _DEFAULT_LEAD_RE, _NAMED_LEAD_RE
from repowise.core.workspace.extractors.http.url_builders import url_builder_mounts
from repowise.server.mcp_server._edit_sites import _CJS_EXPORT, _EXPORT_START


def test_module_exports_helpers_handle_dot_and_bracket_forms() -> None:
    assert has_module_exports("module.exports = app;")
    assert has_module_exports('module["exports"] = app;')
    assert has_module_exports("module['exports'].router = router;")
    assert not has_module_exports("const x = other.exports;")

    assert is_module_exports("module.exports")
    assert is_module_exports('module["exports"]')
    assert is_module_exports("module['exports']")
    assert not is_module_exports("other.exports")


def test_bracket_exports_recognized_by_http_and_framework_readers() -> None:
    assert _DEFAULT_LEAD_RE.search('module["exports"] = async ')
    named = _NAMED_LEAD_RE.search("module['exports'].users = ")
    assert named is not None
    assert CJS_NAMED_TARGET_RE.findall(named.group(0)) == ["users"]

    assert _named_export_re("usersRouter").search('module["exports"] = { usersRouter }')
    assert _named_export_re("usersRouter").search("module['exports'].usersRouter = usersRouter;")

    fastify_src = 'const fp = require("fastify-plugin");\nmodule["exports"] = async function (app) {};\n'
    plugins = fastify_plugins(fastify_src, {"app"})
    assert len(plugins) == 1 and plugins[0].names == ("default",)
    alias_src = 'async function pluginFn(app) {}\nmodule["exports"] = pluginFn;\n'
    alias_plugins = fastify_plugins(alias_src, {"app"})
    assert len(alias_plugins) == 1 and "default" in alias_plugins[0].names

    assert next_pages_api_verbs('module["exports"] = async function handler(req, res) { res.end(); }\n') == [("*", 0)]

    cjs_ctx = ScanContext(
        repo_alias="app",
        rel_path="config/endpoints.js",
        suffix=".js",
        content='module["exports"] = { apiUrl: "https://api.example.com" };\n',
    )
    assert json.loads(exports_mounts(cjs_ctx)["commonjs-exports:config/endpoints"]) == {
        "apiUrl": "https://api.example.com"
    }

    builder_ctx = ScanContext(
        repo_alias="app",
        rel_path="api/urls.js",
        suffix=".js",
        content='module["exports"] = { users: () => "/api/users" };\n',
    )
    assert url_builder_mounts(builder_ctx)["url-builder:urls:users"] == "/api/users"


def test_bracket_exports_recognized_by_edit_sites_reuse_bindings_and_ts_resolver() -> None:
    assert exported_later(["function helper() {}", 'module["exports"] = helper;'], "helper", "javascript")
    assert _EXPORT_START.match('  module["exports"] = foo;')
    assert _CJS_EXPORT.search("module['exports'].foo = 1;")
    assert CJS_EXPORT_MENTION_RE.search('module["exports"] = 1;')

    reexport_src = 'module["exports"] = require("./other");\n'
    lang = _get_language("javascript")
    assert lang is not None
    tree = Parser(lang).parse(reexport_src.encode("utf-8"))
    stmt = tree.root_node.named_child(0)
    assert stmt is not None
    assert cjs_statement_is_reexport(stmt, reexport_src)
    exported = _exported_value(stmt)
    assert exported is not None and exported.text == b'require("./other")'
