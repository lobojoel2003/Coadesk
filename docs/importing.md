# Importing past decisions

Precedent matters from day one. `import_decisions` loads a spreadsheet of past decisions into the searchable
archive, where they appear in search results, on property pages and as "similar past decisions" in staff
reports.

```bash
python manage.py import_decisions decisions.csv
```

```bash
python manage.py import_decisions minutes-index.csv --map decided_on="Meeting Date" --map address=Property --map summary=Request --map outcome=Action
```

```bash
python manage.py import_decisions decisions.csv --dry-run
```

## Columns

Save the spreadsheet as CSV (UTF-8) with a header row. Column names are matched case-insensitively; map
others with `--map field=Column`.

| Field | Required | Accepted values |
|---|---|---|
| `decided_on` | yes | `2019-05-14`, `5/14/2019`, `May 14, 2019`, `14 May 2019`... |
| `address` | yes | Matched to a mapped property when the text is identical. |
| `summary` | yes | What was proposed or approved. |
| `outcome` | | `approved`, `approved with conditions`, `denied`, `withdrawn`, `not required`; also words like *granted*, *disapproved*, *conditional*. |
| `work_types` | | Slugs, names or synonyms separated by `;` or `,`. Left blank, they are guessed from the summary. |
| `conditions` | | One per line or separated by `;`. |
| `certificate_number` | | |
| `review_kind` | | `administrative`/`staff` or `commission`/`board`/`hearing`. |
| `source_reference` | | Where the record came from, such as a minutes page. |

Rows with an unreadable date or a missing address or summary are skipped and reported. Re-running the import
skips rows that are already in the archive.
