# Describing your data

An agent, the data catalog, or a person new to your plugin can only use its
data as well as your plugin explains it. Table and column names like
`u_clicks` or `rs_com` don't explain themselves, so an agent guesses: it adds
money across currencies, or reads a half-finished month as a drop.

The SDK defines one way to explain a plugin's data, checks it, and scores it
out of 100. Everything here is optional: a plugin without these files installs
and runs. It just scores 0, and agents answer worse.

The starter plugin (`sdk/examples/starter-plugin/`) ships every file below,
filled in for its own tables. Copy it and replace the examples.

## Start with the questions

Before you design a table, write down what your users will ask. Those are the
plugin's **golden questions**, in `evals/questions.yaml`:

```yaml
version: 1
questions:
  - id: q-01
    question: Which stores sold less this month than last month?
    audience: shop owner
    verdict: planned            # nothing is built yet
    data: []
    key_points:
      - Compares full months and treats the current month as partial.
      - Says whether fewer orders or smaller orders explain the drop.
```

Each question carries a **verdict** on what the plugin's data can answer today:

| Verdict | Meaning |
|---|---|
| `planned` | The plugin should answer it, but the data isn't built yet. Every question starts here. |
| `answerable` | The data is here. |
| `partly` | Some of it is here. `missing` says what isn't. |
| `other_data` | It needs data this plugin doesn't hold. `missing` says which. |

As you build, move each question from `planned` to an honest verdict, and list
the columns it reads in `data`. A `partly` with a clear `missing` is more
useful than an optimistic `answerable`: it tells users what to expect and
tells you what to build next.

`key_points` say what a good answer must cover. They are how a person, or an
agent grading another agent, tells a good answer from a poor one. They never
contain the numbers.

**Never put real figures, customer names or expected answers in this file.**
Examples use made-up names.

## The files

| File | What it holds | Who reads it |
|---|---|---|
| `evals/questions.yaml` | Golden questions and verdicts | The data guide, agents, the score, the plugin builder |
| `plugin.yaml` `ai:` | Tables and columns hidden from AI | Core |
| `plugin.yaml` `datasets:` | Each table's label, description, grain and freshness | The data catalog, alerts, agents |
| `semantics.yaml` | Tables, columns, rules, glossary, data tests | Agents, database comments, the data guide |
| `metrics.yaml` | Certified KPIs, one SQL expression each | Agents, dashboards, alerts |
| `insights.yaml` | Queries core runs for insight cards | Core |

The formats are JSON Schemas in `nousviz_sdk/schemas/`, so editors and tools
can check them without Python.

### semantics.yaml

Describe every table and every column a migration creates:

```yaml
tables:
  shop_daily_sales:
    db: postgres
    label: Daily sales
    semantic_type: fact          # the figures you add up
    grain: one row per day, store and currency
    description: Orders and revenue per store per day.
    agent_notes: >
      Revenue is in the row's currency: group by currency before adding.
      The current month is partial.
    freshness: {updates: daily, lag: 1d, partial_latest: month}
    columns:
      day: {description: "Sales day (store's time zone).", unit: date, dimension: date}
      country: {description: "ISO country code of the store.", unit: text, dimension: country_iso2}
      revenue: {description: "Order value, before refunds.", unit: money_native}
    tests:
      not_negative: [orders]
      unique: [day, store_id, currency]
```

- **`description`** says what the column is. Put the trap in it: "before
  refunds", "a level: don't sum across days".
- **`unit`** is one of `count`, `money_native`, `usd`, `pct`, `ratio`, `date`,
  `timestamp_utc`, `flag`, `id`, `text`.
- **`dimension`** marks a join key that plugins agree on: `date`,
  `country_iso2`, `currency_iso4217`, `domain`, `url`, `program_id`, `brand`.
  Your own are written `<plugin-name>:<name>`.
- **`freshness`** lets an agent say "data through yesterday; this month is
  partial" and not report a false drop.
- **`tests`** are read-only checks you can run after a sync with
  `semantics.run_data_tests`. A failure is a warning, never a stopped sync.
- **`sensitive: true`** on a column keeps its values out of sample values.

Columns shared by several tables (`id`, `created_at`) go once under a
top-level `columns:` section. The file also has `entities`, `rules`,
`glossary`, `sensitive` and `not_in_this_data`; the starter shows each.

The `datasets:` section of `plugin.yaml` is generated from this file:

```bash
python -m nousviz_sdk.semantics build-comments . --update-manifest
```

The same command writes Postgres `COMMENT` statements for a migration
(`--out storage/migrations/00N_comments.sql`), so SQL tools show your
descriptions too. A plugin's database role can't comment its own tables at
run time, which is why this ships as a migration.

### metrics.yaml

A KPI defined once is calculated the same way by every agent, dashboard and
alert:

```yaml
version: 1
metrics:
  - id: average_order_value
    label: Average order value
    description: Revenue per order.
    sql: "SUM(revenue) / NULLIF(SUM(orders), 0)"
    table: shop_daily_sales
    grain: [store_id, currency]
    unit: money_native
    caveat: Group by currency first; never mix currencies.
    certified: true
```

One expression, over one table. The check fails if it names a column the
table doesn't have. `certified: false` marks a draft.

## What AI may read

AI apps connected to NousViz can query a plugin's Postgres tables, but only
if the plugin allows it. You decide that, and what stays hidden, with the
`ai:` block in `plugin.yaml`. A superadmin then decides whose AI may use the
plugin.

```yaml
ai:
  allowed: true
  exclude_tables:                          # whole tables
    - shop_sync_state
    - shop_raw_payloads
  exclude_columns:                         # columns, per table
    shop_customers: [email, first_name, last_name]
    shop_orders: [note, shipping_address]
```

- **Without `allowed: true`, AI reads nothing.** That is so with no block at
  all, and with a block that only has lists.
- **With it, everything you don't hide is readable**, including tables you
  add later. Look at the block again whenever you add a table or a column.
- **Hide personal data, secrets, raw payloads and free text written by
  outsiders.** Free text can carry instructions aimed at the AI.
- **`sensitive: true` in `semantics.yaml` is not enough.** It keeps values out
  of the SDK's sample values; only the `ai:` block stops AI reading a column.
- **Spell names exactly as your migrations do**, without wildcards. A
  misspelled table or column hides nothing, and the real one stays readable.
- **A mistake in the format hides the whole plugin from AI**, for example an
  unknown key or a single name where a list belongs.
- **It covers Postgres tables only.** Access to ClickHouse and MySQL data is
  set on the NousViz connection.

`check` reports a wrong format or an undeclared table as an error, and a
column no migration creates as a warning. It can't know which columns are
personal: that part is yours. NousViz versions without AI access ignore the
block.

## Check it and score it

```bash
python -m nousviz_sdk.semantics check .          # every problem, with a fix
python -m nousviz_sdk.semantics score .          # out of 100
python -m nousviz_sdk.semantics score . --min 80 # exit 1 below 80: use it in CI
python -m nousviz_sdk.semantics inventory .      # everything, as JSON
```

The score:

| Area | Points | What earns them |
|---|---|---|
| Tables | 35 | Every declared table has a description (20), a label and type (5); every `fact` table has agent notes (10) |
| Columns | 20 | Every created column is described |
| Metrics | 15 | Every metric has a definition and a source (10); formulas (5) |
| Context | 15 | `entities`, `rules`, `glossary`, `sensitive`, `not_in_this_data` (3 each) |
| Testing | 15 | Insight queries set `fallback_empty` (5); 8 valid golden questions (5); they carry key points (5) |

A full score doesn't mean you're finished. Questions still marked `partly` or
`planned` are your roadmap.

## Keep it true

Add `tests/test_semantics.py` (the starter has it):

```python
from pathlib import Path
from nousviz_sdk import testing

ROOT = Path(__file__).resolve().parents[1]

def test_data_is_described():  testing.assert_semantics_complete(ROOT)
def test_nothing_stale():      testing.assert_no_stale_descriptions(ROOT)
def test_golden_questions():   testing.assert_questions_valid(ROOT)
def test_metrics():            testing.assert_metrics_valid(ROOT)
```

Now a migration that adds a column fails the tests until the column is
described, and a question that names a column you removed fails too.

When you change a plugin:

1. Add or change the data.
2. Describe what's new; the tests tell you what is missing.
3. Revisit the verdicts: new data may move a question from `partly` to
   `answerable`.
4. Run `score`. It should not go down.

## How this reaches users and agents

The files stay in your plugin and travel with each version. NousViz reads
them from the installed plugin through this SDK: the data catalog, the data
guide and agents all see the same descriptions, questions and score, and an
update to the plugin updates them on that install. Nothing is copied
elsewhere, and a private plugin's score stays on the installs that have it.

Where an installed plugin's descriptions show:

| Where | What |
|---|---|
| **Data guide** (a tab on every plugin, and Datasets → Data guide) | *Using the data*: what you can ask, grouped by verdict; key numbers; tables with freshness and columns; what the data leaves out. *Building the plugin*: the score by area, what to add next, problems in the files, and **Test now**. |
| Marketplace card and Datasets page | The semantic score of the installed version. |
| `GET /api/catalog` | Score and counts for every installed plugin the caller can access. |
| `GET /api/catalog/plugins/{plugin}` | The whole `inventory()` for one plugin. This is what agents read. |
| `GET /api/catalog/plugins/{plugin}/tables` | The live tables, with your descriptions and units on each column. |
| `POST /api/catalog/plugins/{plugin}/test` | **Test now**: runs your `tests:` read-only and compares your described columns with the live ones. Runs only when asked, and stores nothing. |

Each install scores the plugin version it has, with the SDK its NousViz
ships. The API returns that SDK version as `scored_with`, so two scores are
only compared when they were computed by the same rules. A plugin with none
of the files is listed with a score of 0 and no questions; it runs as
before.
