"""Conservative, inert Python occurrence evidence, version 1.

This is bounded syntax evidence, not proof of behavior through arbitrary callers
or dependencies. Unresolvable locations never fall back to fuzzy matching.
"""

from __future__ import annotations

import ast
import hashlib
import io
import json
import re
import tokenize
from pathlib import Path

MAX_SOURCE_BYTES = 512 * 1024
MAX_NODES = 30_000
VERSION = 1
SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


class Ineligible(ValueError):
    """The available evidence cannot safely identify a persistent occurrence."""


def digest(value) -> str:
    return hashlib.sha256(json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
    ).encode()).hexdigest()


def dump(node: ast.AST) -> str:
    return ast.dump(node, annotate_fields=True, include_attributes=False)


def read_source(root: Path, uri: str) -> tuple[bytes, str, str]:
    """Only literal repository-relative plugin paths, without symlink traversal."""
    if not isinstance(uri, str) or not re.fullmatch(
        r"plugins/[A-Za-z0-9_-]+/(?:[^/\\:%?#\x00-\x1f]+/)*[^/\\:%?#\x00-\x1f]+", uri,
    ):
        raise Ineligible("unsafe or unsupported source path")
    parts = uri.split("/")
    if any(part in (".", "..") for part in parts):
        raise Ineligible("unsafe source path")
    path = root
    for part in parts:
        path = path / part
        if path.is_symlink():
            raise Ineligible("symlink source path")
    try:
        with path.open("rb") as source:
            data = source.read(MAX_SOURCE_BYTES + 1)
    except OSError as exc:
        raise Ineligible("source unavailable") from exc
    if len(data) > MAX_SOURCE_BYTES:
        raise Ineligible("source size limit")
    return data, parts[1], "/".join(parts[2:])


def python_evidence(root: Path, physical: dict, *, column_kind: str = "utf16CodeUnits") -> dict:
    uri = physical.get("artifactLocation", {}).get("uri")
    data, plugin, path = read_source(root, uri)
    if not path.endswith(".py"):
        raise Ineligible("unsupported source language")
    try:
        encoding, _ = tokenize.detect_encoding(io.BytesIO(data).readline)
        source = data.decode(encoding)
        tree = ast.parse(source)
        nodes = list(ast.walk(tree))
    except (SyntaxError, ValueError, UnicodeError, RecursionError) as exc:
        raise Ineligible("Python source cannot be parsed") from exc
    if len(nodes) > MAX_NODES:
        raise Ineligible("Python syntax size limit")
    region = physical.get("region", {})
    line = region.get("startLine")
    end_line = region.get("endLine", line)
    lines = source.splitlines()
    if (type(line) is not int or type(end_line) is not int
            or not 1 <= line <= end_line <= len(lines)):
        raise Ineligible("unsupported source region")
    start_column, end_column = region.get("startColumn"), region.get("endColumn")
    if end_column is not None and start_column is None:
        raise Ineligible("incomplete column region")
    if start_column is not None and end_line != line and end_column is None:
        raise Ineligible("incomplete multiline column region")

    def byte_column(number, lineno):
        if type(number) is not int or number < 1:
            raise Ineligible("invalid source column")
        text = lines[lineno - 1]
        if column_kind == "unicodeCodePoints":
            prefix = text[:number - 1]
            if number > len(text) + 1:
                raise Ineligible("source column out of bounds")
        elif column_kind == "utf16CodeUnits":
            try:
                encoded = text.encode("utf-16-le")
                if (number - 1) * 2 > len(encoded):
                    raise Ineligible("source column out of bounds")
                prefix = encoded[:(number - 1) * 2].decode("utf-16-le")
            except UnicodeError as exc:
                raise Ineligible("invalid UTF-16 column") from exc
        else:
            raise Ineligible("unsupported column kind")
        return len(prefix.encode("utf-8"))

    candidates = []
    if start_column is not None:
        start = (line, byte_column(start_column, line))
        end = (end_line, byte_column(end_column, end_line)) if end_column is not None else start
        if end < start:
            raise Ineligible("reversed source region")
        for node in nodes:
            if isinstance(node, (ast.expr, ast.stmt)) and hasattr(node, "end_lineno"):
                begin, finish = (node.lineno, node.col_offset), (node.end_lineno, node.end_col_offset)
                if begin <= start and end <= finish and start < finish:
                    candidates.append(node)
    else:
        candidates = [node for node in nodes if isinstance(node, ast.stmt)
                      and not isinstance(node, SCOPES)
                      and node.lineno <= line <= end_line <= node.end_lineno]
    # A unique innermost containing syntax node is required, not a nearest line.
    smallest = [node for node in candidates if not any(
        other is not node and other in ast.walk(node) for other in candidates
    )]
    if len(smallest) != 1:
        raise Ineligible("ambiguous or unresolved source region")
    flagged = smallest[0]
    parents = {child: parent for parent in nodes for child in ast.iter_child_nodes(parent)}
    ancestors = []
    current = flagged
    while current in parents:
        current = parents[current]
        if isinstance(current, SCOPES):
            ancestors.append(current)
    ancestors.reverse()
    scope = ancestors[-1] if ancestors else tree
    # Duplicate named scopes cannot be distinguished by a scope chain.
    for named in ancestors:
        if not isinstance(parents[named], (ast.Module, *SCOPES)):
            raise Ineligible("conditional or ambiguous named scope")
        siblings = ast.iter_child_nodes(parents[named])
        if sum(isinstance(n, SCOPES) and n.name == named.name for n in siblings) != 1:
            raise Ineligible("ambiguous named scope")
    syntax = dump(flagged)
    if sum(dump(n) == syntax for n in ast.walk(scope) if type(n) is type(flagged)) != 1:
        raise Ineligible("duplicate syntax in reviewed scope")

    def structural_path(node, ancestor):
        result = []
        while node is not ancestor:
            parent = parents[node]
            for field, value in ast.iter_fields(parent):
                if value is node:
                    result.append([field])
                elif isinstance(value, list) and node in value:
                    # Unrelated top-level definitions do not shift a module anchor.
                    siblings = ([n for n in value if not isinstance(n, SCOPES)]
                                if isinstance(parent, ast.Module) else value)
                    result.append([field, siblings.index(node)])
            node = parent
        return list(reversed(result))

    # All non-function module bindings are conservatively relevant. Class method
    # bodies are excluded, but decorators, bases, assignments and imports remain.
    def bounded_body(container):
        return [dump(n) for n in container.body if not isinstance(n, SCOPES)]

    context = {"module": bounded_body(tree), "scopes": []}
    # Include known referenced definitions transitively, but not unrelated
    # function bodies or their position in the module.
    referenced = {n.id for n in ast.walk(flagged if scope is tree else scope)
                  if isinstance(n, ast.Name)}
    for binding in tree.body:
        if not isinstance(binding, SCOPES):
            referenced.update(n.id for n in ast.walk(binding) if isinstance(n, ast.Name))
    for named in ancestors:
        if isinstance(named, ast.ClassDef):
            for expression in named.bases + named.decorator_list + named.keywords:
                referenced.update(n.id for n in ast.walk(expression) if isinstance(n, ast.Name))
    for named in ancestors:
        if isinstance(named, ast.ClassDef):
            members = [n for n in named.body if isinstance(n, SCOPES)]
            attributes = {n.attr for n in ast.walk(scope) if isinstance(n, ast.Attribute)}
            relevant_members = {}
            while True:
                additions = [n for n in members if n.name in attributes
                             and n.name not in relevant_members and n not in ancestors]
                if not additions:
                    break
                for member in additions:
                    if sum(n.name == member.name for n in members) != 1:
                        raise Ineligible("ambiguous referenced class member")
                    relevant_members[member.name] = dump(member)
                    attributes.update(n.attr for n in ast.walk(member) if isinstance(n, ast.Attribute))
                    referenced.update(n.id for n in ast.walk(member) if isinstance(n, ast.Name))
            context["scopes"].append({
                "name": named.name, "bases": [dump(n) for n in named.bases],
                "keywords": [dump(n) for n in named.keywords],
                "decorators": [dump(n) for n in named.decorator_list],
                "type_params": [dump(n) for n in getattr(named, "type_params", [])],
                "bindings": bounded_body(named),
                "referenced_members": relevant_members,
            })
        else:
            context["scopes"].append({"syntax": dump(named)})
    definitions = [n for n in tree.body if isinstance(n, SCOPES)]
    relevant = {}
    while True:
        additions = [n for n in definitions if n.name in referenced and n.name not in relevant
                     and n not in ancestors]
        if not additions:
            break
        for definition in additions:
            if sum(n.name == definition.name for n in definitions) != 1:
                raise Ineligible("ambiguous referenced definition")
            relevant[definition.name] = dump(definition)
            referenced.update(n.id for n in ast.walk(definition) if isinstance(n, ast.Name))
    context["referenced_definitions"] = relevant
    # Keep directives separately. Ordinary comments and their offsets disappear.
    # All file directives are conservatively relevant, including standalone ones.
    try:
        directives = [" ".join(token.string[1:].split())
                      for token in tokenize.generate_tokens(io.StringIO(source).readline)
                      if token.type == tokenize.COMMENT
                      and re.search(r"codeql|nosec|noqa", token.string, re.IGNORECASE)]
    except (tokenize.TokenError, IndentationError) as exc:
        raise Ineligible("source tokenization failed") from exc
    return {
        "plugin": plugin, "path": path,
        "scope": [[type(n).__name__, n.name] for n in ancestors],
        "syntax": syntax, "position": structural_path(flagged, scope),
        "context": context, "directives": directives,
        "source_sha256": hashlib.sha256(data).hexdigest(),
    }
