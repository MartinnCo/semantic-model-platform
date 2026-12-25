# Semantic Studio design system

Based on the owner's reference image of 2026-12-24. For the Studio, this file replaces `DESIGN.md`, which stays the portfolio system. Tokens: `tokens-studio.css`.

## Language

Everything is in English: screens, messages, errors, documents, code, comments, data and labels. Only the chat with the owner is in Vietnamese. Numbers use the `1,234.5` format, dates `31 Dec 2026`.

## Logo

The owner's Martin Co artwork, in its original violet gradient. Do not recolor it. Source files: `src/logo/`.

- Monogram: header, 42px. The dark version on dark backgrounds, the light version on light ones.
- Seal: footer of the Overview page, 128px. Too detailed for small sizes.
- Favicon: browser tab.

## Color

| Role | Light | Dark |
|---|---|---|
| Page background | `#f2f6f7` | `#020509` |
| Card background | `#ffffff` | `#0a121a` |
| Primary text | `#08141a` | `#f1f5f7` |
| Secondary text | `#4b5c66` | `#97a5b0` |
| Card border | `#b4c5cb` | `#2a3f4c` |
| Accent (text, icons, lines) | `#00717c` | `#00d5e4` |
| Primary button | `#00c9d8` to `#35dfea` | `#00d5e4` to `#4fe9f3` |
| Passed / warning / error | `#0a7a48` / `#8f5600` / `#c02a26` | `#4ade9c` / `#f7b84b` / `#ff7a76` |

Bright cyan lacks contrast on white, so the light theme uses dark cyan for text and keeps bright cyan for buttons. A status always has an icon and a word, never color alone.

## Type

| Role | Font |
|---|---|
| Page and section headings | Noto Serif Display 400 |
| Card headings from 18px | Noto Serif Display 500 |
| Body, buttons, numbers | Inter 400 to 600, numbers with `tabular-nums` |
| Field names, SQL | JetBrains Mono |

No serif below 17px: the strokes become too thin.

## Components

- Horizontal menu in 12.5px capitals, with a cyan dot under the current item. Below 980px it becomes a five-button bar at the bottom.
- Each page opens with a small cyan label in capitals, then a serif heading.
- Primary button: cyan gradient with dark text. Secondary button: outline only. Publish in the header is a pill with a cyan outline.
- Cards: 1px border that brightens to cyan at two corners, 12px radius, no shadow. Inputs and buttons: 6px radius.
- Icons: 1.5px lines in a 20px box.
- Theme switch: on is dark, off is light, remembered in the browser. The first visit is dark.
- Model name under the brand opens the model switcher, also on phones.
- Every removal that affects other parts lists them first. Every change shows a message with Undo.
- Empty screens say what to do next and offer the button for it.
- Glow only on the KPI orb, completed steps and the current selection.

## Layout

- Content pages are at most 1320px wide.
- Model: 240px list, diagram, 364px properties. On phones the properties become a bottom sheet.
- KPI: 272px list, definition, 404px result.
- Dashboard: a grid of 12 columns with 48px rows. In edit mode each card has a grip (six dots), a chart type list, edit and remove, and a corner to resize. Grip and corner also work with the arrow keys. A cyan line shows where a dragged card lands. On phones cards take the full width, except small numbers, which stand two in a row.
- Dashboards of a model are a row of tabs above the period, in the order the owner chose.
- Charts use one cyan; a second series uses gray. Never two axes.
- Ask: a round button at the bottom right of every screen opens a panel for the current model. On phones the panel fills the screen. Escape closes it.
- Sign in: a full page with the monogram, a serif heading and one form, no decoration. The account button sits at the right of the header, also on phones.
- What a role cannot do is hidden, not greyed out. Settings that also carry information stay visible and disabled.
- Footer: name and purpose on the left, then Build, Verify and Use columns.
- Connectors show the mark of the product. Marks we could not license are plain drawings of our own, never imitations of a logo.
