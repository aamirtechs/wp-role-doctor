# wp-role-doctor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/aamirtechs/wp-role-doctor/blob/main/LICENSE) [![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/aamirtechs/wp-role-doctor/issues)

A zero-dependency Python CLI that audits a WordPress
roles CSV export for the role problems that
WordPress hardening guides and role editor plugin
docs flag: custom roles holding a dangerous
capability, built-in roles drifted from the
WordPress core default capability sets, roles with
zero users, roles with no capabilities at all,
duplicate display names, custom roles whose slug
collides with a built-in slug, custom roles holding
near-admin numbers of capabilities, roles carrying
legacy level_0 to level_10 capabilities, custom
roles with zero users not modified in a long time,
and an administrator role with too many users, plus
bad data. It also prints a per-role capability table
showing each role against its core default and a
risk-ranked summary, so a site owner can see which
roles to fix or remove before anything is changed.

WordPress powers about 39 percent of all websites,
and custom roles are widespread: User Role Editor
alone has 700,000 plus active installs, Members
300,000 plus, and PublishPress Capabilities 90,000
plus. Roles are database state stored in the
wp_user_roles option, so they outlive the plugin
that created them, and audits keep finding that
nearly everyone is an Administrator because that
was the quickest way to make a permission error go
away. Role editor plugins edit roles live inside
wp-admin with a checkbox grid and never audit them,
and WP-CLI lists roles and capabilities but never
judges them, so this tool audits the roles export
offline, before anything is touched, and ranks
which roles are the risk.

## Install

Requires Python 3.9 or newer. No dependencies beyond the
standard library.

```bash
pip install wp-role-doctor
```

Or run it straight from the source checkout:

```bash
python3 wp_role_doctor.py examples/sample.csv
```

## Input format

A CSV export with a header row, one row per role.
Columns used: `role` (or `slug`, `role_slug`),
`display_name` (or `name`, `display name`),
`user_count` (or `users`, `user count`),
`capabilities` (or `caps`, `capability`), `custom`
(or `is_custom`), `created` (or `created_date`,
`created date`), and `last_modified` (or `modified`,
`modified_date`, `last modified`,
`last_modified_date`). Extra columns are ignored, so
a full roles export works as-is. A UTF-8 BOM header
is handled. Only `role` and `capabilities` are
required; the other columns are optional, and the
checks that need a missing column are skipped.

The `capabilities` column is a semicolon- or
comma-separated list, such as
`read;edit_posts;upload_files` or
`"read,edit_posts,upload_files"` (quote the cell when
it uses commas). A cell may mix both separators. Names
are lowercased, stripped, and deduplicated, so
`Read; read` counts as one capability. An empty
list means the role grants nothing.

The `custom` column accepts yes, y, true, and 1 as
custom, and no, n, false, and 0 as built-in,
case-insensitively. A blank custom flag is inferred
from the slug: a built-in slug means built-in, any
other slug means custom.

## Built-in role defaults

The built-in default capability sets are pinned to
WordPress 7.1.5 core and baked into the tool as
data. They were verified against the
populate_roles() definitions in WordPress core
(wp-admin/includes/schema.php in the WordPress
WordPress GitHub mirror, master branch, read
2026-12-08; the last populate_roles_* function is
populate_roles_300 from WordPress 3.0, so the
definitions have not changed since) and cross
checked against the WordPress 7.1.5 map at
wpdeveloper.ca/blog/wordpress-user-roles, which
counts the same sets from the same source.

| Role | Real capabilities | Including legacy level_* entries |
| ---- | ----------------- | -------------------------------- |
| Administrator | 50 | 61 |
| Editor | 26 | 34 |
| Author | 7 | 10 |
| Contributor | 3 | 5 |
| Subscriber | 1 | 2 |

The legacy level_* entries are not part of the real
sets: an Administrator carries level_0 to
level_10, an Editor level_0 to level_7, an Author
level_0 to level_2, a Contributor level_0 and
level_1, and a Subscriber level_0, which is why
published counts disagree. The drift check compares
real capabilities only; the legacy check reports
the level entries separately. The 17 dangerous
capabilities are install_plugins, activate_plugins,
edit_plugins, delete_plugins, install_themes,
activate_themes, edit_themes, delete_themes,
create_users, delete_users, promote_users,
remove_users, manage_options, unfiltered_html,
unfiltered_upload, update_core, and edit_files.

## Checks

| Rule | Severity | What it flags |
| ---- | -------- | ------------- |
| dangerous-capability | error | Custom role holding one of the 17 dangerous capabilities, one finding per capability, naming it |
| drift-added | error | Built-in role with a capability WordPress core does not grant it, one finding per extra capability, naming it |
| drift-removed | warning | Built-in role missing a core capability, one finding per missing capability, naming it |
| zero-users | error | Role with no users |
| no-capabilities | error | Role with no real capabilities at all |
| duplicate-display-name | error | Role sharing a display name with another role, ignoring case |
| slug-collision | error | Custom role whose slug is a built-in slug |
| near-admin | warning | Custom role holding at least `--near-admin-caps` (default 40) capabilities |
| legacy-level | warning | Role carrying legacy level_0 to level_10 capabilities, one finding per role, listing them |
| stale-custom-role | warning | Custom role with zero users not modified in `--stale-days` (default 365) days |
| too-many-admins | warning | Administrator role with more than `--max-admins` (default 5) users |
| malformed-row | error | Row with the wrong number of fields, skipped |
| missing-slug | error | Row with no role slug, skipped |
| invalid-user-count | error | Row with a user count that is not a whole number, skipped |
| invalid-custom | error | Row with a custom flag that is not yes or no, skipped |
| invalid-created-date | error | Row with an unreadable created date, skipped |
| invalid-modified-date | error | Row with an unreadable last modified date, skipped |

## Example: sample audit

```bash
python3 wp_role_doctor.py examples/sample.csv --as-of 2026-12-06
```

```
ERROR [malformed-row] row 17: row has 3 fields but the header has 7, so the row was skipped
ERROR [missing-slug] row 18: row has no role slug, so it was skipped
ERROR [invalid-user-count] row 19: user count 'many' is not a whole number, so the row was skipped
ERROR [invalid-custom] row 20: custom flag 'perhaps' is not yes or no, so the row was skipped
ERROR [invalid-modified-date] row 21: last modified date 'not-a-date' is not a readable date, so the row was skipped
ERROR [invalid-created-date] row 22: created date 'not-a-date' is not a readable date, so the row was skipped
ERROR [dangerous-capability] shop_manager: custom role shop_manager holds dangerous capability manage_options, so remove it unless the role genuinely needs it
ERROR [dangerous-capability] support_agent: custom role support_agent holds dangerous capability install_plugins, so remove it unless the role genuinely needs it
ERROR [dangerous-capability] support_agent: custom role support_agent holds dangerous capability unfiltered_html, so remove it unless the role genuinely needs it
ERROR [drift-added] editor: built-in role editor has extra capability install_plugins that WordPress core does not grant it, so check which plugin or edit added it and remove it
WARNING [drift-removed] editor: built-in role editor is missing core capability manage_links, so check whether a plugin or edit removed it and restore it if the role should match core
ERROR [zero-users] contributor: role contributor has no users, so remove it or assign it to someone if it is still needed
ERROR [zero-users] seo_editor: role seo_editor has no users, so remove it or assign it to someone if it is still needed
ERROR [zero-users] old_role_a: role old_role_a has no users, so remove it or assign it to someone if it is still needed
ERROR [zero-users] old_role_b: role old_role_b has no users, so remove it or assign it to someone if it is still needed
ERROR [no-capabilities] empty_role: role empty_role grants no capabilities at all, so remove it or give it the capabilities it needs
ERROR [duplicate-display-name] shop_manager_2: role shop_manager_2 has the same display name as role shop_manager, so rename one of them to stop the role picker showing two identical names
ERROR [slug-collision] editor: custom role editor uses the slug of the built-in editor role, so rename it; a custom role must not shadow a built-in slug
WARNING [near-admin] seo_editor: custom role seo_editor holds 40 capabilities, at least the --near-admin-caps threshold of 40, so it is close to an administrator and should be split or trimmed
WARNING [legacy-level] editor: role editor carries legacy capabilities level_7, which grant nothing since WordPress 2.0, so remove them to stop the counts disagreeing
WARNING [legacy-level] legacy_role: role legacy_role carries legacy capabilities level_10, which grant nothing since WordPress 2.0, so remove them to stop the counts disagreeing
WARNING [stale-custom-role] seo_editor: custom role seo_editor has no users and was last modified 2025-12-01, more than 365 days ago, so remove it
WARNING [stale-custom-role] old_role_b: custom role old_role_b has no users and was last modified 2025-12-05, more than 365 days ago, so remove it
WARNING [too-many-admins] administrator: administrator role has 6 users, more than the --max-admins limit of 5, so move the extra users to a lower role

Roles: 15, findings: 24, errors: 17, warnings: 7
Users: 24, custom roles: 10, built-in roles: 5, distinct capabilities: 56
Dangerous capabilities: 3, drift added: 1, drift removed: 1, zero users: 4, no capabilities: 1, duplicate display names: 1, slug collisions: 1, near-admin roles: 1, legacy levels: 2, stale custom roles: 2, too many admins: 1, bad data: 6

Role capability table:
slug             display name     users caps core added removed dangerous findings   risk
support_agent    Support Agent        2    4    -     -       -         2        2   high
editor           Editor               3   26   26     1       1         0        3   high
seo_editor       SEO Editor           0   40    -     -       -         0        3   high
old_role_b       Old Role B           0    2    -     -       -         0        2   high
contributor      Contributor          0    3    3     0       0         0        1   high
editor           Custom Editor        1    3    -     -       -         0        1   high
empty_role       Empty Role           2    0    -     -       -         0        1   high
old_role_a       Old Role A           0    2    -     -       -         0        1   high
shop_manager     Shop Manager         4    6    -     -       -         1        1   high
shop_manager_2   SHOP MANAGER         1    2    -     -       -         0        1   high
administrator    Administrator        6   50   50     0       0         0        1 medium
legacy_role      Legacy Role          1    1    -     -       -         0        1 medium
author           Author               2    7    7     0       0         0        0  clean
content_manager  Content Manager      1   39    -     -       -         0        0  clean
subscriber       Subscriber           1    1    1     0       0         0        0  clean
```

The sample file holds 21 data rows. Six are skipped
(row 17 is malformed, row 18 has no slug, row 19
has a user count of `many`, row 20 has a custom flag
of `perhaps`, row 21 has a bad modified date, row 22
has a bad created date), so 15 roles are audited:
10 custom and 5 built-in, with 24 users between
them and 56 distinct capabilities. The headline
cases are support_agent, a custom role holding
install_plugins and unfiltered_html; shop_manager,
a custom role holding manage_options; the Editor,
drifted with an extra install_plugins and a missing
manage_links, plus a legacy level_7; seo_editor, a
custom role with exactly 40 capabilities, zero
users, and a last modified date 370 days before the
audit; and the Administrator with 6 users. The
boundary rows pass on purpose: the Author and the
Subscriber hold exactly their core default sets,
content_manager holds exactly 39 capabilities, and
old_role_a was modified exactly 365 days before
the audit date. The boundary rows that fail on
purpose are seo_editor with exactly 40
capabilities, old_role_b modified 366 days before
the audit date, and the Administrator with 6 users.
The Editor holding unfiltered_html passes the
dangerous check, since core grants it, while the
same capability on the custom support_agent fails.

## Example: clean run

`examples/clean.csv` holds the five built-in roles
with exactly their core default sets, no legacy
level entries, every role with at least one user,
and the Administrator with exactly 5 users. It
passes at the default "now" on 2026-12-08 as well
as with the pinned date.

```bash
python3 wp_role_doctor.py examples/clean.csv --as-of 2026-12-06
```

```

Roles: 5, findings: 0, errors: 0, warnings: 0
Users: 15, custom roles: 0, built-in roles: 5, distinct capabilities: 50
Dangerous capabilities: 0, drift added: 0, drift removed: 0, zero users: 0, no capabilities: 0, duplicate display names: 0, slug collisions: 0, near-admin roles: 0, legacy levels: 0, stale custom roles: 0, too many admins: 0, bad data: 0

Role capability table:
slug             display name     users caps core added removed dangerous findings   risk
administrator    Administrator        5   50   50     0       0         0        0  clean
author           Author               2    7    7     0       0         0        0  clean
contributor      Contributor          1    3    3     0       0         0        0  clean
editor           Editor               3   26   26     0       0         0        0  clean
subscriber       Subscriber           4    1    1     0       0         0        0  clean

All roles clean.
```

## Example: warnings only

`examples/warnings-only.csv` holds the administrator
with 6 users and an editor carrying a legacy
level_3, and nothing else. That is 2 findings, 0
errors, 2 warnings. It passes `--check` and fails
`--check --strict`.

```bash
python3 wp_role_doctor.py examples/warnings-only.csv --as-of 2026-12-06 --check
```

```
WARNING [legacy-level] editor: role editor carries legacy capabilities level_3, which grant nothing since WordPress 2.0, so remove them to stop the counts disagreeing
WARNING [too-many-admins] administrator: administrator role has 6 users, more than the --max-admins limit of 5, so move the extra users to a lower role

Roles: 2, findings: 2, errors: 0, warnings: 2
Users: 9, custom roles: 0, built-in roles: 2, distinct capabilities: 50
Dangerous capabilities: 0, drift added: 0, drift removed: 0, zero users: 0, no capabilities: 0, duplicate display names: 0, slug collisions: 0, near-admin roles: 0, legacy levels: 1, stale custom roles: 0, too many admins: 1, bad data: 0

Role capability table:
slug             display name     users caps core added removed dangerous findings   risk
administrator    Administrator        6   50   50     0       0         0        1 medium
editor           Editor               3   26   26     0       0         0        1 medium
```

Exit code 0 with `--check`, exit code 1 with
`--check --strict`.

## Example: flag variations

Raising the near-admin threshold to 41 clears the
seo_editor warning, since it holds exactly 40
capabilities:

```bash
python3 wp_role_doctor.py examples/sample.csv --as-of 2026-12-06 \
  --near-admin-caps 41
```

```
Roles: 15, findings: 23, errors: 17, warnings: 6
Users: 24, custom roles: 10, built-in roles: 5, distinct capabilities: 56
Dangerous capabilities: 3, drift added: 1, drift removed: 1, zero users: 4, no capabilities: 1, duplicate display names: 1, slug collisions: 1, near-admin roles: 0, legacy levels: 2, stale custom roles: 2, too many admins: 1, bad data: 6
```

Raising the administrator limit to 6 clears the
too-many-admins warning, since the administrator
role has exactly 6 users:

```bash
python3 wp_role_doctor.py examples/sample.csv --as-of 2026-12-06 \
  --max-admins 6
```

```
Roles: 15, findings: 23, errors: 17, warnings: 6
Users: 24, custom roles: 10, built-in roles: 5, distinct capabilities: 56
Dangerous capabilities: 3, drift added: 1, drift removed: 1, zero users: 4, no capabilities: 1, duplicate display names: 1, slug collisions: 1, near-admin roles: 1, legacy levels: 2, stale custom roles: 2, too many admins: 0, bad data: 6
```

Lengthening the stale window to 400 days clears
both stale custom role warnings, since the oldest
is 370 days:

```bash
python3 wp_role_doctor.py examples/sample.csv --as-of 2026-12-06 \
  --stale-days 400
```

```
Roles: 15, findings: 22, errors: 17, warnings: 5
Users: 24, custom roles: 10, built-in roles: 5, distinct capabilities: 56
Dangerous capabilities: 3, drift added: 1, drift removed: 1, zero users: 4, no capabilities: 1, duplicate display names: 1, slug collisions: 1, near-admin roles: 1, legacy levels: 2, stale custom roles: 0, too many admins: 1, bad data: 6
```

## Flags

```bash
python3 wp_role_doctor.py roles.csv [options]
cat roles.csv | python3 wp_role_doctor.py
```

| Flag | Default | Meaning |
| ---- | ------- | ------- |
| `csv_file` | stdin | CSV file to audit, or `-` to read stdin |
| `--stale-days` | 365 | Days since the last modification after which a custom role with zero users counts as stale |
| `--near-admin-caps` | 40 | Capabilities held by a custom role that count as near-admin |
| `--max-admins` | 5 | Users on the administrator role above which it counts as too many |
| `--as-of` | now | Audit reference time; a date-only value means midnight UTC at the start of that day |
| `--json` | off | Emit JSON instead of text, with the same summary counts, a findings list, and the role table |
| `--check` | off | Exit 1 when any error is found |
| `--strict` | off | With `--check`, also exit 1 on warnings |
| `--out` | none | Write the report to a file instead of stdout |

Exit codes: 0 means the audit ran and, with `--check`,
no error was found; 1 means `--check` found an error
(or a warning with `--strict`); 2 means the input, the
`--as-of` date, or a flag value could not be read.

## Judgment calls

* A dangerous capability held by a built-in role as
  part of its core default never fires the
  dangerous-capability check: an Editor holding
  unfiltered_html passes, since core grants it. The
  same capability on a custom role fails. A built-in
  role holding a dangerous capability outside its
  core default does not fire the dangerous check
  either; it fires drift-added instead, which is
  also an error and names the capability.
* Drift is judged against the real capabilities
  only. The legacy level_* entries are excluded
  from the drift comparison and are reported by the
  legacy check instead, so a built-in role that
  lists its usual level entries is not flagged as
  drifted for them.
* A built-in role with an extra capability fires one
  drift-added error per extra capability, naming
  it. A built-in role missing a core capability
  fires one drift-removed warning per missing
  capability, naming it. A built-in role holding
  exactly its core default set passes.
* A role with zero users is an error, for built-in
  and custom roles alike. A role with no real
  capabilities at all is an error, for built-in and
  custom roles alike; a role holding only legacy
  level entries counts as having no capabilities.
* Duplicate display names are compared
  case-insensitively with whitespace collapsed, so
  "Shop Manager" and "SHOP MANAGER" are duplicates.
  One finding is reported per role after the first
  in file order, naming the role it duplicates.
* A custom role whose slug is one of the five
  built-in slugs (administrator, editor, author,
  contributor, subscriber) is a slug-collision
  error. A role is built-in when its custom flag
  says no; a role is custom when its custom flag
  says yes. A custom flag of no with a slug that
  is not one of the five built-in slugs has no core
  default to compare against, so the drift check
  is skipped for it.
* A near-admin custom role is a custom role holding
  at least --near-admin-caps (default 40) distinct
  non-legacy capabilities, so exactly 40 warns and
  39 passes. Built-in roles are never flagged
  here, even though an Administrator holds 50.
* A legacy level capability is any of level_0 to
  level_10. One warning is reported per role,
  listing the legacy capabilities it carries.
  level_10 alone warns, it never errors.
* A stale custom role is a custom role with zero
  users whose last modified date is more than
  --stale-days (default 365) days before --as-of,
  so a role modified exactly 365 days before
  --as-of passes and one modified 366 days before
  warns. A role with users, a built-in role, or a
  role with no modified date recorded is never
  flagged here.
* Too many administrators is the built-in
  administrator role holding more than --max-admins
  (default 5) users, so exactly 5 passes and 6
  warns. A custom role that collides with the
  administrator slug is not counted here; it is
  reported as a slug collision instead.
* The custom flag accepts yes, y, true, and 1 as
  custom, and no, n, false, and 0 as built-in,
  case-insensitively. A blank custom flag is
  inferred from the slug: a built-in slug means
  built-in, any other slug means custom.
* Capability names are lowercased, stripped, and
  deduplicated, so "Read; read" counts as one
  capability. The capabilities column is a
  semicolon- or comma-separated list; an empty
  list means the role grants nothing.
* --as-of is the audit reference time. A date-only
  value means midnight UTC at the start of that
  day, so use the day after your last export date,
  for example --as-of 2026-12-06 for an export
  ending 2026-12-05. A role modified after --as-of
  is not stale.
* Rows with the wrong number of fields, no slug, a
  user count that is not a whole number, a custom
  flag that is not yes or no, or an unreadable
  created or modified date are reported as bad-data
  errors and skipped, one finding each, so one bad
  row never crashes the run. A row with a blank
  display name uses its slug as the display name.
  A row with a blank user count is a bad-data error.
* Dates are parsed defensively: ISO 8601 with or
  without a timezone, plus common day/month/year
  forms. A naive date is read as UTC.
* Findings attach to one role: dangerous-capability,
  drift-added, drift-removed, zero-users,
  no-capabilities, duplicate-display-name,
  slug-collision, near-admin, legacy-level,
  stale-custom-role, and too-many-admins attach to
  the role slug; bad-data findings attach to the
  row number and appear in no table row. Two roles
  sharing one slug keep separate table rows, each
  with its own findings.

## Tests

97 tests, covering the exact built-in default sets
(Administrator 50, Editor 26, Author 7,
Contributor 3, Subscriber 1, plus the role ladder
and the legacy level counts), every check, the
boundary cases (a custom role with exactly 40
capabilities warns and 39 passes, an administrator
role with exactly 5 users passes and 6 warns, a
custom role modified exactly 365 days before the
audit date passes and 366 warns, a built-in role
holding exactly its core default set passes with
one extra capability failing as drift-added and
one missing capability warning as drift-removed, a
dangerous capability held by a built-in role as
part of its core default passing while the same
capability on a custom role fails, a custom role
with an empty capability list failing, legacy
level_10 alone warning, and duplicate display
names differing only in case being flagged),
malformed rows, the sample files with their exact
counts, the JSON output mirroring the text output,
and the CLI exit codes.

```bash
python3 -m unittest discover -s tests
```
