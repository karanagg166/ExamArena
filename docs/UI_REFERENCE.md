# ExamArena: UI reference

The source of truth for how ExamArena looks and reads. Tokens live in
`src/app/globals.css` (semantic) and `src/app/palette.css` (generated hue
scales). Before/after screenshots are in `docs/ui/`.

## The idea

ExamArena is where students sit long, timed papers, so the default is a
calm **graphite** dark theme: a warm charcoal ground (never pure black, never
a blue-slate) with chalk-white text and hairline rules. The light theme is
**paper**: a tinted exam-sheet tone with pencil-dark ink. Neither theme uses a
plain white page or white cards. One restrained accent, **verdigris** (a muted
blue-green), marks actions, links and selection; nothing decorative uses it.

## Colour

| Role | Token | Use |
|---|---|---|
| Page ground | `bg-background` | Graphite (dark, default) / tinted paper (light) |
| Sheet | `bg-card` | Cards, panels, the question paper |
| Well | `bg-muted` | Sidebar, chips, quiet fills |
| Ink | `text-foreground` | Body and headings |
| Secondary ink | `text-muted-foreground` | Hints, metadata (≥ 5:1 on every surface) |
| Accent | `bg-primary`, `text-primary` | Verdigris. Primary actions, selection, links. Nothing decorative. |
| Success | `text-success`, `bg-success-soft` | Saved, correct, approved |
| Warning | `text-warning`, `bg-warning-soft` | Time running low, flagged, pending |
| Error | `text-destructive`, `bg-danger-soft` | The teacher's red pen: errors, wrong answers, destructive actions |
| Selected tint | `bg-accent`, `text-accent-foreground` | Selected option, active nav item |

Tailwind's named hues (`indigo-600`, `emerald-50`, `zinc-400`...) are remapped
onto these four families in `palette.css` (the blue names now resolve to
verdigris), so older markup stays on-system. New code uses the semantic tokens
and the `Button` variants instead of hand-coloured buttons. Never introduce
violet, gradients, glows, glass/blur panels or `bg-white`.

## Type

- **Atkinson Hyperlegible Next** for everything people read and operate. It
  was drawn for readers with low vision; `I l 1` and `O 0` never get confused.
- **Source Serif 4** (600) for page titles (`.page-title`, `h1`) and section
  titles (`.section-title`): the voice of a printed paper. Never for labels,
  buttons or data.
- **Atkinson Hyperlegible Mono** for the exam clock, exam codes and join codes.
- Sentence case everywhere. No all-caps tracked labels, no kicker text above
  titles (`PageHeader`'s `overline` prop is ignored on purpose).
- Numbers that line up use `tabular-nums`.

## Shape and depth

- Radius: 6px tags and small controls, 8px buttons and inputs, 12px cards.
- One depth rule: in-flow sheets have a 1px border and **no** shadow. Only
  floating layers (menus, dialogs, toasts, the assistant) cast a shadow.
- Tags (`Badge`) are small and square-cornered; buttons are taller and filled,
  so the two never look alike.

## Components to reach for

| Need | Use |
|---|---|
| Page title + actions | `PageHeader` |
| Action | `Button` (`default`, `outline`, `secondary`, `ghost`, `destructive`, `link`) |
| Link styled as a button | `<Button asChild><Link/></Button>` (never a button inside a link) |
| Status label | `Badge` (`success`, `warning`, `danger`, `info`, `neutral`) |
| Labelled number | `StatCard` |
| View switcher | `SegmentedTabs` |
| Form controls | `Input`, `Textarea`, `Select`, `Checkbox`, `Label`, `FormMessage` |
| Nothing to show | `EmptyState`: say what is missing and what will fill it |
| Failed to load | `LoadError` with a retry |
| Sign-in style pages | `AuthShell` + `GuideList` |
| Role home pages | `RoleHome` (config in `components/dashboard/home-config.ts`) |
| Enum to words | `humanizeEnum`, `humanizeStatus`, `plural` in `lib/format.ts` |

## Motion

Short (150–250 ms), ease-out (`--ease-out`), and only to explain a change of
state: a dialog appearing, a button pressing (`scale(0.97)`), a progress bar
filling. No page-load choreography, no hover lifts, no pulsing. Everything
collapses to near-instant under `prefers-reduced-motion`.

## The exam screen

The attempt page has no sidebar and no assistant. It always shows the clock,
whether the last answer was saved, and where the student is in the paper.

- Clock: calm by default, amber under five minutes, red in the last minute.
  It never flashes; a screen reader hears "Less than five minutes left".
- Save status sits in the header and is visible on phones too.
- Question list: answered (accent fill), flagged (ochre), seen but blank (dashed
  red outline), not opened (blank). Each cell is announced as
  "Question 3, flagged for review".
- On phones the list opens only when asked; it never covers the paper.
- Proctoring warnings say what happened, that it was recorded, and how many
  remain, without accusing anyone.

## Copy

Write like a good invigilator: firm about rules, kind to the person. Name the
thing, say what happens next. No hype ("seamless", "command center"), no emoji,
no invented numbers, testimonials or "most popular" labels. Errors say what
went wrong and what to do; empty states say what will appear here.

## Accessibility checklist

- Text contrast ≥ 4.5:1 (secondary ink is ≥ 5:1); control edges ≥ 3:1.
- Every control has a visible label or an `aria-label`; focus is a 2px verdigris
  outline with offset, never removed.
- Clickable cards are real links; nothing important is a clickable `div`.
- Respect `prefers-reduced-motion`; test both themes.
