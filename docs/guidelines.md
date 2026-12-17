# Entering your design guidelines

Coadesk stores guidelines as structured, numbered sections so it can match them to proposed work, cite them in
staff reports and on certificates, and show them to owners before they apply. Enter them in the admin under
**Design guidelines**.

## Work types

Work types are the vocabulary owners choose from ("Windows", "Roofing", "Solar panels"). Each has:

- **Synonyms**: words that signal it ("window, sash, glazing"), used to read imported decisions and free text.
- **Default review**: the track when no minor-works rule applies, usually *full commission review*.

## Chapters and sections

Each section has a citation number (`2.3`), a title, an **intent** (why it exists, shown to owners) and its
**standards**, one per line; they are numbered `2.3.1`, `2.3.2`... on the public page.

The matching fields decide when a section is cited:

| Field | Meaning |
|---|---|
| Work types | The kinds of work the section governs. The strongest matching signal. |
| Elevations | `front`, `side`, `rear`, `roof`, `site`, `whole`. Empty means all. |
| Actions | `repair`, `replace`, `install`, `remove`, `alter`, `construct`, `demolish`. Empty means all. |
| Keywords | Extra search words, weighted like the title. |
| Discouraged materials | Comma-separated terms such as `vinyl, snap-in grilles`. A proposal that mentions one is flagged and gets a first-pass finding of *inconsistent*. |
| Standard condition | The condition staff usually attach when approving work under this section; it seeds the suggested conditions. |
| Applies generally | A general principle to keep in mind on every full review. |

Add **figures** (JPEG or PNG) to a section and mark each *appropriate*, *not appropriate* or *illustration*.
The first figure becomes the thumbnail owners see while they fill in the form.

## Minor-works rules

Rules encode the ordinance's list of work that staff may approve, or that needs no certificate. A work item
satisfies a rule when **every** condition holds:

| Condition | Example |
|---|---|
| Work types | Windows, doors, porches... |
| Actions | Only `replace` |
| Elevations | Only `rear`, `side`, `roof`, `site` |
| Property statuses | Only `non_contributing` |
| Requires in kind | Same material, design and dimensions. Coadesk also checks that the stated existing and proposed materials agree. |
| Requires not visible | The work cannot be seen from a public street. |

The **track** is what the rule grants: *administrative approval* or *no certificate needed*. When several
rules apply, the lightest track wins; when none does, the work type's default review applies. Demolition and
new construction always go to the commission. Each triage result explains which rule applied, or which
conditions a near-miss rule failed, so staff and owners can see the reasoning.

## Tips

- Keep each standard to one sentence an owner can act on.
- Use discouraged terms the way applicants actually write them ("vinyl", "snap-in").
- Re-run `python manage.py rebuild_search_index` after bulk edits made outside the admin.
