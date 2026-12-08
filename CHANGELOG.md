# Changelog

## Unreleased

- The capabilities column accepts commas as well as
  semicolons, alone or mixed in one cell (#4).

## 1.0.0 - 2026-12-08

Initial release.

* WordPress roles audit over a roles CSV export:
  custom roles holding any of 17 dangerous
  capabilities (install_plugins, activate_plugins,
  edit_plugins, delete_plugins, install_themes,
  activate_themes, edit_themes, delete_themes,
  create_users, delete_users, promote_users,
  remove_users, manage_options, unfiltered_html,
  unfiltered_upload, update_core, edit_files),
  built-in roles drifted from the WordPress core
  default capability sets (an extra capability is
  an error naming it, a missing one is a warning
  naming it), roles with zero users, roles with no
  capabilities at all, duplicate display names
  ignoring case, custom roles whose slug collides
  with a built-in slug, custom roles holding at
  least --near-admin-caps (default 40)
  capabilities, roles carrying legacy level_0 to
  level_10 capabilities, custom roles with zero
  users not modified in --stale-days (default 365)
  days, and an administrator role with more than
  --max-admins (default 5) users, plus bad data.
* The built-in default capability sets are pinned
  to WordPress 7.1.5 core and baked in as data:
  Administrator 50 real capabilities, Editor 26,
  Author 7, Contributor 3, Subscriber 1. They were
  verified against the populate_roles()
  definitions in WordPress core
  (wp-admin/includes/schema.php in the WordPress
  WordPress GitHub mirror, master branch, read
  2026-12-08; the last populate_roles_* function
  is populate_roles_300 from WordPress 3.0, so the
  definitions have not changed since) and cross
  checked against the WordPress 7.1.5 map at
  wpdeveloper.ca/blog/wordpress-user-roles, which
  counts the same sets from the same source. The
  legacy level_* entries are not part of those
  sets: an Administrator carries level_0 to
  level_10, an Editor level_0 to level_7, an
  Author level_0 to level_2, a Contributor level_0
  and level_1, and a Subscriber level_0.
* Per-role capability table (one row per role,
  ranked by errors, then warnings, then slug, with
  a high, medium, or clean risk label) showing
  each role against its core default: capability
  count, core default count, added and removed
  counts, and dangerous capability count, plus
  totals for users, custom and built-in roles, and
  distinct capabilities, plus per-rule counts.
* Thresholds are strict: a custom role with exactly
  --near-admin-caps capabilities warns and one
  fewer passes, an administrator role with exactly
  --max-admins users passes and one more warns, a
  custom role modified exactly --stale-days before
  --as-of passes and one day earlier warns, a
  built-in role holding exactly its core default
  set passes, one extra capability fails as
  drift-added and one missing capability warns as
  drift-removed.
* Judgment calls: a dangerous capability held by a
  built-in role as part of its core default never
  fires the dangerous-capability check (an Editor
  holding unfiltered_html passes, since core
  grants it), while the same capability on a
  custom role fails; a built-in role holding a
  dangerous capability outside its default fires
  drift-added instead; drift is judged on real
  capabilities only, with legacy level entries
  excluded and reported by the legacy check; a
  role with zero users is an error and a role with
  no real capabilities at all is an error; a role
  holding only legacy level entries counts as
  having no capabilities; duplicate display names
  are compared case-insensitively with whitespace
  collapsed, one finding per role after the first;
  near-admin counts distinct non-legacy
  capabilities and never applies to built-in
  roles; a legacy level capability alone warns,
  never errors; a stale custom role needs zero
  users and a recorded modified date; too many
  administrators counts the built-in administrator
  role only; a blank custom flag is inferred from
  the slug; capability names are lowercased,
  stripped, and deduplicated; --as-of is the audit
  reference time and a date-only value means
  midnight UTC at the start of that day.
* Data quality checks: malformed rows, missing
  slugs, user counts that are not whole numbers,
  custom flags that are not yes or no, and
  unreadable created or modified dates. A bad row
  is reported and skipped, one finding each, so
  one bad row never crashes the run.
* Text and --json output, --out file output, --as-of,
  --stale-days, --near-admin-caps, and --max-admins
  flags, CSV input from a file argument or stdin,
  and a --check CI gate that exits 1 on errors
  (and on warnings with --strict).
* Zero dependencies, Python 3.9 or newer.
