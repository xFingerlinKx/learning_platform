"""Серверный рендер Markdown уроков: admonitions, подсветка Pygments, TOC, санитизация."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

import nh3
from markdown_it import MarkdownIt
from markdown_it.token import Token
from mdit_py_plugins.anchors import anchors_plugin
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import TextLexer, get_lexer_by_name, guess_lexer
from pygments.util import ClassNotFound

_ADMONITION_RE = re.compile(
    r"^:::\s*(note|tip|warning)\s*$\n?(.*?)^:::\s*$\n?",
    re.MULTILINE | re.DOTALL,
)

_ADMONITION_TITLES = {
    "note": "Заметка",
    "tip": "Совет",
    "warning": "Важно",
}

_HEADING_RE = re.compile(r"^(#{2,3})\s+(.+)$", re.MULTILINE)


@dataclass(frozen=True)
class TocEntry:
    id: str
    title: str
    level: int


@dataclass(frozen=True)
class LessonRenderResult:
    html: str
    toc: tuple[TocEntry, ...]
    word_count: int


def _slugify_heading(text: str) -> str:
    cleaned = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE).strip().lower()
    cleaned = re.sub(r"[\s_-]+", "-", cleaned, flags=re.UNICODE)
    return cleaned or "section"


def _render_code_block(code: str, lang: str) -> str:
    text = code.strip("\n")
    lexer = TextLexer()
    if lang:
        try:
            lexer = get_lexer_by_name(lang, stripall=False)
        except ClassNotFound:
            try:
                lexer = guess_lexer(text)
            except ClassNotFound:
                lexer = TextLexer()
    elif text:
        try:
            lexer = guess_lexer(text)
        except ClassNotFound:
            lexer = TextLexer()

    formatter = HtmlFormatter(nowrap=True, cssclass="highlight")
    inner = highlight(text, lexer, formatter)
    label = (lang or "text").lower()
    return (
        f'<div class="code-block not-prose" data-lang="{label}">'
        f'<div class="code-block__toolbar">'
        f'<span class="code-block__lang">{label}</span>'
        f'<button type="button" class="code-block__copy" data-copy-code>Копировать</button>'
        f"</div>"
        f'<pre class="code-block__pre"><code>{inner}</code></pre>'
        f"</div>"
    )


def _fence_renderer(self, tokens, idx, options, env):
    token = tokens[idx]
    info = token.info.strip() if token.info else ""
    lang = info.split()[0] if info else ""
    return _render_code_block(token.content, lang)


def _build_markdown_parser() -> MarkdownIt:
    md = MarkdownIt("commonmark", {"html": True, "linkify": True, "typographer": True})
    md.enable("table")
    anchors_plugin(
        md,
        slug_func=_slugify_heading,
        permalink=False,
    )
    md.add_render_rule("fence", _fence_renderer)
    return md


def _inline_markdown(parser: MarkdownIt, text: str) -> str:
    return parser.render(text.strip())


def _replace_admonitions(markdown: str, parser: MarkdownIt) -> str:
    def repl(match: re.Match[str]) -> str:
        kind = match.group(1)
        body = match.group(2).strip()
        title = _ADMONITION_TITLES[kind]
        inner = _inline_markdown(parser, body) if body else ""
        return (
            f'<div class="admonition admonition-{kind}" data-admonition="{kind}">'
            f'<p class="admonition-title">{title}</p>{inner}</div>\n\n'
        )

    replaced = _ADMONITION_RE.sub(repl, markdown)
    return re.sub(r"\n{3,}", "\n\n", replaced)


def _extract_toc_from_markdown(markdown: str) -> tuple[TocEntry, ...]:
    toc: list[TocEntry] = []
    for match in _HEADING_RE.finditer(markdown):
        level = len(match.group(1))
        title = match.group(2).strip()
        toc.append(TocEntry(id=_slugify_heading(title), title=title, level=level))
    return tuple(toc)


def _heading_text(tokens: list[Token], index: int) -> str:
    parts: list[str] = []
    i = index + 1
    while i < len(tokens) and tokens[i].type != "heading_close":
        if tokens[i].type == "inline":
            parts.append(tokens[i].content)
        i += 1
    return "".join(parts).strip()


def _refine_toc_ids(markdown: str, toc: tuple[TocEntry, ...]) -> tuple[TocEntry, ...]:
    """Сопоставить якоря из markdown-it anchors с заголовками."""
    md = _build_markdown_parser()
    tokens = md.parse(markdown)
    refined: list[TocEntry] = []
    toc_idx = 0
    for idx, token in enumerate(tokens):
        if token.type != "heading_open":
            continue
        level = int(token.tag[1])
        if level < 2 or level > 3:
            continue
        title = _heading_text(tokens, idx)
        anchor = token.attrs.get("id") if token.attrs else None
        if not anchor and toc_idx < len(toc):
            anchor = toc[toc_idx].id
        if anchor and title:
            refined.append(TocEntry(id=anchor, title=title, level=level))
        toc_idx += 1
    return tuple(refined) if refined else toc


def _allowed_tags() -> set[str]:
    base = set(nh3.ALLOWED_TAGS)
    extra = {
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "table",
        "thead",
        "tbody",
        "tr",
        "th",
        "td",
        "pre",
        "code",
        "span",
        "div",
        "button",
        "blockquote",
        "hr",
        "img",
        "article",
        "details",
        "summary",
    }
    return base | extra


def _allowed_attributes() -> dict[str, set[str]]:
    attrs = dict(nh3.ALLOWED_ATTRIBUTES)
    for tag in ("div", "span", "code", "a", "h1", "h2", "h3", "h4", "h5", "h6"):
        attrs[tag] = attrs.get(tag, set()) | {"class", "id"}
    attrs["div"] = attrs.get("div", set()) | {"data-admonition", "data-lang"}
    attrs["button"] = {"type", "class", "data-copy-code"}
    attrs["pre"] = attrs.get("pre", set()) | {"class"}
    attrs["li"] = attrs.get("li", set()) | {"class"}
    attrs["p"] = attrs.get("p", set()) | {"class"}
    attrs["a"] = (attrs.get("a", set()) | {"href", "title"}) - {"rel"}
    attrs["table"] = attrs.get("table", set()) | {"class"}
    attrs["th"] = attrs.get("th", set()) | {"align", "class"}
    attrs["td"] = attrs.get("td", set()) | {"align", "class"}
    attrs["details"] = attrs.get("details", set()) | {"open", "class"}
    attrs["summary"] = attrs.get("summary", set()) | {"class"}
    return attrs


def sanitize_lesson_html(html: str) -> str:
    return nh3.clean(
        html,
        tags=_allowed_tags(),
        attributes=_allowed_attributes(),
        link_rel="noopener noreferrer nofollow",
        url_schemes={"http", "https", "mailto"},
    )


def render_lesson_markdown(markdown_body: str) -> LessonRenderResult:
    parser = _build_markdown_parser()
    prepared = _replace_admonitions(markdown_body.strip(), parser)
    word_count = len(re.findall(r"\S+", markdown_body))
    toc = _refine_toc_ids(prepared, _extract_toc_from_markdown(markdown_body))
    raw_html = parser.render(prepared)
    safe_html = sanitize_lesson_html(raw_html)
    return LessonRenderResult(html=safe_html, toc=toc, word_count=word_count)


def lesson_render_to_meta(result: LessonRenderResult) -> dict[str, Any]:
    return {
        "toc": [{"id": entry.id, "title": entry.title, "level": entry.level} for entry in result.toc],
        "word_count": result.word_count,
    }