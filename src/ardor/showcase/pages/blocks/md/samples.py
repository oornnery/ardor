"""Sample Markdown of the MarkdownEditor demos."""

INTRO = (
    "A short guide with **bold**, *italic*, ~~strike~~ and `inline code`. This line is long on purpose, so it wraps "
    "in the editor and shows that the text keeps its place under the caret, line after line."
)
GUIDE_BODY = """## Packing list

- Passport and [travel insurance](https://example.com/insurance)
- A light jacket
  - Rain cover
- [ ] Charger
- [x] Tickets

1. Check in online
2. Leave for the airport

> Travel light, come back with more.

### A snippet

```python
def greet(name):
    return f"Hello, {name}"
```

---

That is all for now.
"""

GUIDE_TEXT = f"# Field notes\n\n{INTRO}\n\n{GUIDE_BODY}"
SHORT_TEXT = """# Source view

Syntax colours only: **bold**, *italic* and a [link](https://example.com).

- one
- two
"""

PREVIEW_TEXT = """# Release notes

Version **0.2.0** adds a *Markdown editor*:

- live, source, split and preview views
- shortcuts for the common marks

See the [docs](https://example.com/docs).
"""
