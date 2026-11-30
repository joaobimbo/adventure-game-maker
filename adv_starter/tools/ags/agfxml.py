"""Minimal splice-based XML editing for AGS Game.agf (no dependencies).

Parses element spans (start/end offsets) and edits by replacing only the bytes concerned,
so everything untouched - formatting, comments, CDATA dialog scripts - stays byte-identical.
After each edit the document is re-indexed (Game.agf is small enough).
"""
import re
from xml.sax.saxutils import escape

TOKEN = re.compile(r'<!--.*?-->|<!\[CDATA\[.*?\]\]>|<\?.*?\?>|<(/?)([A-Za-z_][\w.:-]*)((?:\s+[\w:.-]+\s*=\s*"[^"]*")*)\s*(/?)>', re.S)
ATTR = re.compile(r'([\w:.-]+)\s*=\s*"([^"]*)"')


class Node:
    __slots__ = ('tag', 'attrs', 'start', 'end', 'inner_start', 'inner_end', 'children', 'parent')

    def __init__(self, tag, attrs, start, parent):
        self.tag, self.attrs, self.start, self.parent = tag, attrs, start, parent
        self.children, self.end, self.inner_start, self.inner_end = [], None, None, None

    def child(self, tag):
        for c in self.children:
            if c.tag == tag:
                return c
        return None

    def kids(self, tag=None):
        return [c for c in self.children if tag is None or c.tag == tag]

    def iter(self, tag=None):
        if tag is None or self.tag == tag:
            yield self
        for c in self.children:
            yield from c.iter(tag)

    def __repr__(self):
        return f'<{self.tag} {self.start}-{self.end}>'


class Doc:
    def __init__(self, text):
        self.text = text
        self.nl = '\r\n' if '\r\n' in text else '\n'
        self.index()

    def index(self):
        root = Node('#doc', {}, 0, None)
        stack = [root]
        for m in TOKEN.finditer(self.text):
            if m.group(2) is None:
                continue
            closing, tag, attrs, selfclose = m.group(1), m.group(2), m.group(3), m.group(4)
            if closing:
                node = stack.pop()
                if node.tag != tag:
                    raise ValueError(f'mismatched </{tag}> at {m.start()} (open <{node.tag}>)')
                node.inner_end, node.end = m.start(), m.end()
            else:
                node = Node(tag, dict(ATTR.findall(attrs or '')), m.start(), stack[-1])
                stack[-1].children.append(node)
                if selfclose:
                    node.inner_start = node.inner_end = node.end = m.end()
                else:
                    node.inner_start = m.end()
                    stack.append(node)
        if len(stack) != 1:
            raise ValueError('unclosed elements')
        self.root = root

    # ---- reading
    def find(self, path, node=None):
        node = node or self.root
        for part in path.split('/'):
            if not part:
                continue
            node = node.child(part) if node else None
        return node

    def value(self, node, tag=None):
        if tag is not None:
            node = node.child(tag)
            if node is None:
                return None
        raw = self.text[node.inner_start:node.inner_end]
        if raw.startswith('<![CDATA[') and raw.endswith(']]>'):
            return raw[9:-3]
        return raw.replace('&lt;', '<').replace('&gt;', '>').replace('&quot;', '"').replace('&apos;', "'").replace('&amp;', '&')

    def indent_of(self, node):
        line = self.text.rfind('\n', 0, node.start) + 1
        return self.text[line:node.start]

    def raw(self, node):
        return self.text[node.start:node.end]

    # ---- editing (each call re-indexes)
    def splice(self, start, end, new):
        self.text = self.text[:start] + new + self.text[end:]
        self.index()

    def set_value(self, node, tag, value, cdata=False):
        """Set a child's text; creates nothing (AGS elements always exist)."""
        target = node.child(tag) if tag else node
        if target is None:
            raise KeyError(f'<{node.tag}> has no <{tag}>')
        body = f'<![CDATA[{value}]]>' if cdata else escape(str(value))
        open_tag = self.text[target.start:target.inner_start if target.inner_start != target.end else target.end]
        if target.inner_start == target.end:  # self-closing <Tag /> -> <Tag>value</Tag>
            name = target.tag
            attrs = self.text[target.start + 1 + len(name):target.end - 2].rstrip()
            new = f'<{name}{attrs}>{body}</{name}>' if body else self.raw(target)
            self.splice(target.start, target.end, new)
        else:
            if body == '' and not cdata:
                name = target.tag
                attrs = open_tag[1 + len(name):-1].rstrip()
                self.splice(target.start, target.end, f'<{name}{attrs} />')
            else:
                self.splice(target.inner_start, target.inner_end, body)

    def set_attr(self, node, name, value):
        open_end = node.inner_start if node.inner_start is not None else node.end
        head = self.text[node.start:open_end]
        new, n = re.subn(rf'(\s{re.escape(name)}\s*=\s*")[^"]*(")', lambda m: m.group(1) + escape(str(value), {'"': '&quot;'}) + m.group(2), head, count=1)
        if not n:
            raise KeyError(f'<{node.tag}> has no attribute {name}')
        self.splice(node.start, open_end, new)

    def remove(self, node):
        """Remove an element together with the whitespace line it sits on."""
        start = node.start
        line = self.text.rfind('\n', 0, start)
        if not self.text[line + 1:start].strip():
            start = line - (1 if line > 0 and self.text[line - 1] == '\r' else 0)
        self.splice(start, node.end, '')

    def append(self, parent, xml):
        """Append raw XML as the last child, indented like the existing children (or one level in)."""
        sib = parent.children[-1] if parent.children else None
        if parent.inner_start == parent.end:   # <Tags /> -> open it
            ind = self.indent_of(parent)
            name = parent.tag
            attrs = self.text[parent.start + 1 + len(name):parent.end - 2].rstrip()
            new = f'<{name}{attrs}>{self.nl}{ind}  {reindent(xml, ind + "  ", self.nl)}{self.nl}{ind}</{name}>'
            self.splice(parent.start, parent.end, new)
            return
        ind = self.indent_of(sib) if sib else self.indent_of(parent) + '  '
        at = sib.end if sib else parent.inner_start
        self.splice(at, at, f'{self.nl}{ind}{reindent(xml, ind, self.nl)}')

    def insert_after(self, node, xml):
        ind = self.indent_of(node)
        self.splice(node.end, node.end, f'{self.nl}{ind}{reindent(xml, ind, self.nl)}')


def reindent(xml, indent, nl):
    """Re-base a copied element's lines on a new indentation; text inside CDATA is never touched."""
    xml = xml.replace('\r\n', '\n')
    lines = xml.split('\n')
    if len(lines) == 1:
        return xml
    last = lines[-1]
    shift = len(last) - len(last.lstrip(' '))   # the closing tag's indent = the element's own
    out, in_cdata = [lines[0]], '<![CDATA[' in lines[0] and ']]>' not in lines[0].split('<![CDATA[', 1)[1]
    for l in lines[1:]:
        if in_cdata:
            out.append(l)
        else:
            lead = len(l) - len(l.lstrip(' '))
            out.append(indent + l[min(shift, lead):] if l.strip() else l)
        opened = l.rfind('<![CDATA['); closed = l.rfind(']]>')
        if opened > closed:
            in_cdata = True
        elif closed > opened and closed != -1:
            in_cdata = False
    return nl.join(out)
