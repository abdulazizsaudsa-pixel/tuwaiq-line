# TUWAIQ — From Ideas to Excel. Instantly.

A SaaS-style site that turns a plain-language description into a **real, editable .xlsx** (formulas, tables, dropdowns,
conditional formatting, native charts, dashboard) in Arabic or English.

## Run
```
pip install -r requirements.txt      # plus LibreOffice (soffice) on PATH
./run.sh                             # http://127.0.0.1:8080
python3 -W ignore tests/test_all.py  # 48 workbooks + API tests
```

## How it works
`planner` (text -> template + numbers) -> `templates` (JSON spec) -> `builder` (openpyxl workbook) ->
`recalc` (LibreOffice recalculates a copy; any formula error fails the job) -> `preview` (values read from the recalculated copy).
The UI polls the job and shows the stages the server actually completed.

## Honest limits
* **Engines.** The default *Template engine* is deterministic: keyword match + number extraction into one of 8 template families.
  It is labelled as such everywhere. *AI-assisted* mode is offered only if `ANTHROPIC_API_KEY` is set on the server; Claude then picks the
  template/parameters (and a task list for project plans); output is strictly validated. If the AI call fails, the user sees an error — there is no silent fallback.
  The AI path was tested with a mocked provider, not against the live API.
* **Accounts.** None. Projects are tied to an anonymous cookie in this browser (SQLite). Add real auth before multi-user hosting.
* **Excel.** Files were verified by recalculating in LibreOffice and by openpyxl; they have not been opened in desktop Microsoft Excel.
* **Edit Plan** edits input cells only; formulas are regenerated. Free-form structural changes happen in Excel itself.
* Fonts are system stacks (no external font hosts); Arabic uses the visitor's installed Arabic font.
