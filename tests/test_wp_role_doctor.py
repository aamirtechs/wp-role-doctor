"""Tests for wp_role_doctor."""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import timezone

sys.path.insert(
    0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import wp_role_doctor as wrd

AS_OF = "2026-12-06"
HEADER = ("role,display_name,user_count,capabilities,custom,"
          "created_date,last_modified\n")

ADMIN_50 = {
    "activate_plugins", "create_users", "delete_others_pages",
    "delete_others_posts", "delete_pages", "delete_plugins",
    "delete_private_pages", "delete_private_posts",
    "delete_published_pages", "delete_published_posts",
    "delete_posts", "delete_themes", "delete_users",
    "edit_dashboard", "edit_files", "edit_others_pages",
    "edit_others_posts", "edit_pages", "edit_plugins",
    "edit_posts", "edit_private_pages", "edit_private_posts",
    "edit_published_pages", "edit_published_posts",
    "edit_theme_options", "edit_themes", "edit_users", "export",
    "import", "install_plugins", "install_themes", "list_users",
    "manage_categories", "manage_links", "manage_options",
    "moderate_comments", "promote_users", "publish_pages",
    "publish_posts", "read", "read_private_pages",
    "read_private_posts", "remove_users", "switch_themes",
    "unfiltered_html", "unfiltered_upload", "update_core",
    "update_plugins", "update_themes", "upload_files",
}

EDITOR_26 = {
    "delete_others_pages", "delete_others_posts", "delete_pages",
    "delete_private_pages", "delete_private_posts",
    "delete_published_pages", "delete_published_posts",
    "delete_posts", "edit_others_pages", "edit_others_posts",
    "edit_pages", "edit_private_pages", "edit_private_posts",
    "edit_published_pages", "edit_published_posts", "edit_posts",
    "manage_categories", "manage_links", "moderate_comments",
    "publish_pages", "publish_posts", "read",
    "read_private_pages", "read_private_posts", "unfiltered_html",
    "upload_files",
}

AUTHOR_7 = {
    "delete_posts", "delete_published_posts", "edit_posts",
    "edit_published_posts", "publish_posts", "read",
    "upload_files",
}

CONTRIBUTOR_3 = {"delete_posts", "edit_posts", "read"}

SUBSCRIBER_1 = {"read"}

NON_DANGEROUS_34 = sorted(ADMIN_50 - wrd.DANGEROUS_CAPABILITIES)
PLUGIN_6 = ["delete_products", "edit_products", "edit_shop_orders",
            "manage_woocommerce", "publish_products",
            "view_woocommerce_reports"]
CAPS_40 = sorted(NON_DANGEROUS_34 + PLUGIN_6)
CAPS_39 = sorted(NON_DANGEROUS_34 + PLUGIN_6[:5])


def row(slug, display=None, users=1, caps="read", custom="yes",
        created="2024-01-01", modified="2026-11-01"):
    """Build one CSV data row."""
    return "%s,%s,%s,%s,%s,%s,%s\n" % (
        slug, display if display is not None else slug.replace(
            "_", " ").title(), users, caps, custom, created, modified)


def audit_text(text, as_of=AS_OF, **kwargs):
    """Parse and audit CSV text, returning roles, findings, summary."""
    moment = wrd.parse_date(as_of)
    roles, findings = wrd.parse_csv(io.StringIO(text))
    findings.extend(wrd.audit(roles, moment, **kwargs))
    summary = wrd.summarize(roles, findings)
    return roles, findings, summary


def findings_for(findings, rule, subject=None):
    """Filter findings by rule and optionally subject."""
    return [item for item in findings
            if item.rule == rule
            and (subject is None or item.subject == subject)]


class TestCapabilitySeparators(unittest.TestCase):
    def test_comma_and_semicolon_lists_parse_the_same(self):
        text = (HEADER
                + row("comma_role", caps='"read,edit_posts"')
                + row("semicolon_role", caps="read;edit_posts"))
        roles, _ = wrd.parse_csv(io.StringIO(text))
        caps = {r["slug"]: r["capabilities"] for r in roles}
        self.assertEqual(caps["comma_role"], {"read", "edit_posts"})
        self.assertEqual(caps["semicolon_role"], {"read", "edit_posts"})

    def test_mixed_separators_split_on_both(self):
        self.assertEqual(
            wrd.parse_capabilities("read, edit_posts;upload_files"),
            {"read", "edit_posts", "upload_files"})

    def test_comma_list_is_lowercased_stripped_and_deduplicated(self):
        self.assertEqual(
            wrd.parse_capabilities(" Read ,read,, EDIT_POSTS "),
            {"read", "edit_posts"})


class TestBuiltinDefaults(unittest.TestCase):
    """The baked-in core default sets match WordPress 7.1.5."""

    def test_counts(self):
        self.assertEqual(len(wrd.BUILTIN_ROLES["administrator"]), 50)
        self.assertEqual(len(wrd.BUILTIN_ROLES["editor"]), 26)
        self.assertEqual(len(wrd.BUILTIN_ROLES["author"]), 7)
        self.assertEqual(len(wrd.BUILTIN_ROLES["contributor"]), 3)
        self.assertEqual(len(wrd.BUILTIN_ROLES["subscriber"]), 1)

    def test_exact_administrator_set(self):
        self.assertEqual(set(wrd.BUILTIN_ROLES["administrator"]),
                         ADMIN_50)

    def test_exact_editor_set(self):
        self.assertEqual(set(wrd.BUILTIN_ROLES["editor"]), EDITOR_26)

    def test_exact_author_set(self):
        self.assertEqual(set(wrd.BUILTIN_ROLES["author"]), AUTHOR_7)

    def test_exact_contributor_set(self):
        self.assertEqual(set(wrd.BUILTIN_ROLES["contributor"]),
                         CONTRIBUTOR_3)

    def test_exact_subscriber_set(self):
        self.assertEqual(set(wrd.BUILTIN_ROLES["subscriber"]),
                         SUBSCRIBER_1)

    def test_role_ladder(self):
        admin = wrd.BUILTIN_ROLES["administrator"]
        editor = wrd.BUILTIN_ROLES["editor"]
        author = wrd.BUILTIN_ROLES["author"]
        contributor = wrd.BUILTIN_ROLES["contributor"]
        subscriber = wrd.BUILTIN_ROLES["subscriber"]
        self.assertTrue(editor < admin)
        self.assertTrue(author < editor)
        self.assertTrue(contributor < author)
        self.assertTrue(subscriber < contributor)
        self.assertEqual(len(admin - editor), 24)
        self.assertEqual(len(editor - author), 19)
        self.assertEqual(len(author - contributor), 4)
        self.assertEqual(len(contributor - subscriber), 2)

    def test_no_legacy_caps_in_defaults(self):
        for slug, caps in wrd.BUILTIN_ROLES.items():
            self.assertFalse(caps & wrd.LEGACY_CAPABILITIES, slug)

    def test_no_activate_themes_in_any_default(self):
        for slug, caps in wrd.BUILTIN_ROLES.items():
            self.assertNotIn("activate_themes", caps, slug)

    def test_dangerous_set_has_seventeen(self):
        self.assertEqual(len(wrd.DANGEROUS_CAPABILITIES), 17)
        self.assertIn("install_plugins", wrd.DANGEROUS_CAPABILITIES)
        self.assertIn("activate_themes", wrd.DANGEROUS_CAPABILITIES)
        self.assertIn("unfiltered_html", wrd.DANGEROUS_CAPABILITIES)
        self.assertNotIn("update_plugins", wrd.DANGEROUS_CAPABILITIES)
        self.assertNotIn("update_themes", wrd.DANGEROUS_CAPABILITIES)
        self.assertNotIn("edit_users", wrd.DANGEROUS_CAPABILITIES)

    def test_legacy_levels_per_role(self):
        self.assertEqual(len(wrd.BUILTIN_LEVELS["administrator"]), 11)
        self.assertEqual(len(wrd.BUILTIN_LEVELS["editor"]), 8)
        self.assertEqual(len(wrd.BUILTIN_LEVELS["author"]), 3)
        self.assertEqual(len(wrd.BUILTIN_LEVELS["contributor"]), 2)
        self.assertEqual(len(wrd.BUILTIN_LEVELS["subscriber"]), 1)
        self.assertEqual(
            set(wrd.BUILTIN_LEVELS["administrator"]),
            {"level_%d" % number for number in range(11)})

    def test_editor_holds_unfiltered_html_by_default(self):
        self.assertIn("unfiltered_html",
                      wrd.BUILTIN_ROLES["editor"])
        self.assertNotIn("unfiltered_upload",
                         wrd.BUILTIN_ROLES["editor"])


class TestDangerousCapabilities(unittest.TestCase):
    """Custom roles holding dangerous capabilities fail."""

    def test_custom_role_with_manage_options(self):
        text = HEADER + row("shop_manager", caps="read;manage_options")
        _, findings, _ = audit_text(text)
        found = findings_for(findings, "dangerous-capability",
                             "shop_manager")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].severity, "error")
        self.assertIn("manage_options", found[0].message)

    def test_custom_role_with_two_dangerous_caps(self):
        text = HEADER + row(
            "support_agent",
            caps="read;install_plugins;unfiltered_html")
        _, findings, _ = audit_text(text)
        found = findings_for(findings, "dangerous-capability",
                             "support_agent")
        self.assertEqual(len(found), 2)
        self.assertEqual(
            sorted(item.message for item in found),
            sorted("custom role support_agent holds dangerous "
                   "capability %s, so remove it unless the role "
                   "genuinely needs it" % cap for cap in
                   ("install_plugins", "unfiltered_html")))

    def test_activate_themes_is_dangerous(self):
        text = HEADER + row("theme_helper",
                            caps="read;activate_themes")
        _, findings, _ = audit_text(text)
        self.assertEqual(
            len(findings_for(findings, "dangerous-capability",
                             "theme_helper")), 1)

    def test_editor_holding_unfiltered_html_passes(self):
        text = HEADER + row("editor", "Editor", users=3,
                            caps=";".join(sorted(EDITOR_26)),
                            custom="no")
        _, findings, _ = audit_text(text)
        self.assertEqual(
            findings_for(findings, "dangerous-capability"), [])

    def test_builtin_editor_with_install_plugins_is_drift_not_dangerous(self):
        caps = sorted(EDITOR_26 | {"install_plugins"})
        text = HEADER + row("editor", "Editor", users=3,
                            caps=";".join(caps), custom="no")
        _, findings, _ = audit_text(text)
        self.assertEqual(
            findings_for(findings, "dangerous-capability"), [])
        added = findings_for(findings, "drift-added", "editor")
        self.assertEqual(len(added), 1)
        self.assertIn("install_plugins", added[0].message)

    def test_administrator_never_flags_dangerous(self):
        text = HEADER + row("administrator", "Administrator",
                            users=5, caps=";".join(sorted(ADMIN_50)),
                            custom="no")
        _, findings, _ = audit_text(text)
        self.assertEqual(
            findings_for(findings, "dangerous-capability"), [])

    def test_custom_role_with_safe_caps_passes(self):
        text = HEADER + row("writer", caps="read;edit_posts")
        _, findings, _ = audit_text(text)
        self.assertEqual(
            findings_for(findings, "dangerous-capability"), [])


class TestDrift(unittest.TestCase):
    """Built-in roles are compared against the core defaults."""

    def test_exact_defaults_pass(self):
        text = HEADER
        for slug, caps in (("administrator", ADMIN_50),
                           ("editor", EDITOR_26),
                           ("author", AUTHOR_7),
                           ("contributor", CONTRIBUTOR_3),
                           ("subscriber", SUBSCRIBER_1)):
            text += row(slug, slug.title(), users=2,
                        caps=";".join(sorted(caps)), custom="no")
        _, findings, _ = audit_text(text)
        self.assertEqual(findings_for(findings, "drift-added"), [])
        self.assertEqual(findings_for(findings, "drift-removed"), [])

    def test_extra_capability_is_drift_added_error(self):
        caps = sorted(EDITOR_26 | {"edit_theme_options"})
        text = HEADER + row("editor", "Editor", users=3,
                            caps=";".join(caps), custom="no")
        _, findings, _ = audit_text(text)
        added = findings_for(findings, "drift-added", "editor")
        self.assertEqual(len(added), 1)
        self.assertEqual(added[0].severity, "error")
        self.assertIn("edit_theme_options", added[0].message)

    def test_missing_capability_is_drift_removed_warning(self):
        caps = sorted(EDITOR_26 - {"manage_links"})
        text = HEADER + row("editor", "Editor", users=3,
                            caps=";".join(caps), custom="no")
        _, findings, _ = audit_text(text)
        removed = findings_for(findings, "drift-removed", "editor")
        self.assertEqual(len(removed), 1)
        self.assertEqual(removed[0].severity, "warning")
        self.assertIn("manage_links", removed[0].message)

    def test_each_extra_and_missing_capability_named(self):
        caps = sorted((EDITOR_26 - {"manage_links",
                                     "manage_categories"})
                      | {"install_plugins", "delete_users"})
        text = HEADER + row("editor", "Editor", users=3,
                            caps=";".join(caps), custom="no")
        _, findings, _ = audit_text(text)
        self.assertEqual(
            len(findings_for(findings, "drift-added", "editor")), 2)
        self.assertEqual(
            len(findings_for(findings, "drift-removed", "editor")), 2)

    def test_legacy_levels_do_not_count_as_drift(self):
        caps = sorted(EDITOR_26 | {"level_%d" % n for n in range(8)})
        text = HEADER + row("editor", "Editor", users=3,
                            caps=";".join(caps), custom="no")
        _, findings, _ = audit_text(text)
        self.assertEqual(findings_for(findings, "drift-added"), [])
        self.assertEqual(findings_for(findings, "drift-removed"), [])
        self.assertEqual(
            len(findings_for(findings, "legacy-level", "editor")), 1)

    def test_custom_role_with_builtin_slug_skips_drift(self):
        text = HEADER + row("editor", "Custom Editor", users=1,
                            caps="read;edit_posts", custom="yes")
        _, findings, _ = audit_text(text)
        self.assertEqual(findings_for(findings, "drift-added"), [])
        self.assertEqual(findings_for(findings, "drift-removed"), [])

    def test_custom_no_with_unknown_slug_skips_drift(self):
        text = HEADER + row("partner", "Partner", users=1,
                            caps="read", custom="no")
        _, findings, _ = audit_text(text)
        self.assertEqual(findings_for(findings, "drift-added"), [])
        self.assertEqual(findings_for(findings, "drift-removed"), [])


class TestZeroUsersAndNoCapabilities(unittest.TestCase):
    """Zero users and empty capability lists fail."""

    def test_zero_users_is_error(self):
        text = HEADER + row("contributor", "Contributor", users=0,
                            caps=";".join(sorted(CONTRIBUTOR_3)),
                            custom="no")
        _, findings, _ = audit_text(text)
        found = findings_for(findings, "zero-users", "contributor")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].severity, "error")

    def test_one_user_passes_zero_users(self):
        text = HEADER + row("contributor", "Contributor", users=1,
                            caps=";".join(sorted(CONTRIBUTOR_3)),
                            custom="no")
        _, findings, _ = audit_text(text)
        self.assertEqual(findings_for(findings, "zero-users"), [])

    def test_empty_capability_list_fails(self):
        text = HEADER + row("empty_role", "Empty Role", users=2,
                            caps="")
        _, findings, _ = audit_text(text)
        found = findings_for(findings, "no-capabilities",
                             "empty_role")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].severity, "error")

    def test_role_with_only_level_10_has_no_capabilities(self):
        text = HEADER + row("legacy_only", "Legacy Only", users=1,
                            caps="level_10")
        _, findings, _ = audit_text(text)
        self.assertEqual(
            len(findings_for(findings, "no-capabilities",
                             "legacy_only")), 1)
        self.assertEqual(
            len(findings_for(findings, "legacy-level",
                             "legacy_only")), 1)

    def test_builtin_role_with_empty_caps_fails(self):
        text = HEADER + row("author", "Author", users=2, caps="",
                            custom="no")
        _, findings, _ = audit_text(text)
        self.assertEqual(
            len(findings_for(findings, "no-capabilities", "author")),
            1)


class TestDuplicateDisplayNames(unittest.TestCase):
    """Duplicate display names are flagged, ignoring case."""

    def test_case_only_difference_is_flagged(self):
        text = HEADER
        text += row("shop_manager", "Shop Manager", users=4,
                    caps="read;edit_posts")
        text += row("shop_manager_2", "SHOP MANAGER", users=1,
                    caps="read;edit_posts")
        _, findings, _ = audit_text(text)
        found = findings_for(findings, "duplicate-display-name")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].subject, "shop_manager_2")
        self.assertEqual(found[0].severity, "error")
        self.assertIn("shop_manager", found[0].message)

    def test_distinct_names_pass(self):
        text = HEADER
        text += row("shop_manager", "Shop Manager", users=4,
                    caps="read;edit_posts")
        text += row("store_manager", "Store Manager", users=1,
                    caps="read;edit_posts")
        _, findings, _ = audit_text(text)
        self.assertEqual(
            findings_for(findings, "duplicate-display-name"), [])

    def test_three_way_duplicate_flags_two(self):
        text = HEADER
        text += row("role_a", "Same Name", users=1, caps="read")
        text += row("role_b", "same name", users=1, caps="read")
        text += row("role_c", "SAME  NAME", users=1, caps="read")
        _, findings, _ = audit_text(text)
        found = findings_for(findings, "duplicate-display-name")
        self.assertEqual(len(found), 2)
        self.assertEqual([item.subject for item in found],
                         ["role_b", "role_c"])


class TestSlugCollisions(unittest.TestCase):
    """Custom roles must not shadow a built-in slug."""

    def test_custom_editor_slug_collides(self):
        text = HEADER + row("editor", "Custom Editor", users=1,
                            caps="read;edit_posts", custom="yes")
        _, findings, _ = audit_text(text)
        found = findings_for(findings, "slug-collision", "editor")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].severity, "error")

    def test_builtin_editor_slug_does_not_collide(self):
        text = HEADER + row("editor", "Editor", users=3,
                            caps=";".join(sorted(EDITOR_26)),
                            custom="no")
        _, findings, _ = audit_text(text)
        self.assertEqual(findings_for(findings, "slug-collision"),
                         [])

    def test_custom_unique_slug_passes(self):
        text = HEADER + row("shop_manager", "Shop Manager", users=1,
                            caps="read")
        _, findings, _ = audit_text(text)
        self.assertEqual(findings_for(findings, "slug-collision"),
                         [])

    def test_slug_collision_is_case_insensitive(self):
        text = HEADER + row("Editor", "Custom Editor", users=1,
                            caps="read", custom="yes")
        _, findings, _ = audit_text(text)
        self.assertEqual(
            len(findings_for(findings, "slug-collision", "Editor")),
            1)


class TestNearAdmin(unittest.TestCase):
    """Custom roles with 40 or more capabilities warn."""

    def test_exactly_forty_caps_warns(self):
        text = HEADER + row("seo_editor", "SEO Editor", users=1,
                            caps=";".join(CAPS_40))
        _, findings, _ = audit_text(text)
        found = findings_for(findings, "near-admin", "seo_editor")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].severity, "warning")
        self.assertIn("40", found[0].message)

    def test_thirty_nine_caps_passes(self):
        text = HEADER + row("content_manager", "Content Manager",
                            users=1, caps=";".join(CAPS_39))
        _, findings, _ = audit_text(text)
        self.assertEqual(findings_for(findings, "near-admin"), [])

    def test_administrator_never_flags_near_admin(self):
        text = HEADER + row("administrator", "Administrator",
                            users=5, caps=";".join(sorted(ADMIN_50)),
                            custom="no")
        _, findings, _ = audit_text(text)
        self.assertEqual(findings_for(findings, "near-admin"), [])

    def test_legacy_caps_do_not_count_toward_near_admin(self):
        caps = sorted(CAPS_39 + ["level_10"])
        text = HEADER + row("content_manager", "Content Manager",
                            users=1, caps=";".join(caps))
        _, findings, _ = audit_text(text)
        self.assertEqual(findings_for(findings, "near-admin"), [])

    def test_threshold_is_tunable(self):
        text = HEADER + row("seo_editor", "SEO Editor", users=1,
                            caps=";".join(CAPS_40))
        _, findings, _ = audit_text(text, near_admin_caps=41)
        self.assertEqual(findings_for(findings, "near-admin"), [])


class TestLegacyLevels(unittest.TestCase):
    """Legacy level capabilities warn, never error."""

    def test_level_10_alone_warns(self):
        text = HEADER + row("legacy_role", "Legacy Role", users=1,
                            caps="read;level_10")
        _, findings, _ = audit_text(text)
        found = findings_for(findings, "legacy-level", "legacy_role")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].severity, "warning")
        self.assertIn("level_10", found[0].message)

    def test_multiple_levels_listed_in_one_finding(self):
        text = HEADER + row("legacy_role", "Legacy Role", users=1,
                            caps="read;level_9;level_10")
        _, findings, _ = audit_text(text)
        found = findings_for(findings, "legacy-level", "legacy_role")
        self.assertEqual(len(found), 1)
        self.assertIn("level_9", found[0].message)
        self.assertIn("level_10", found[0].message)

    def test_no_levels_passes(self):
        text = HEADER + row("writer", "Writer", users=1,
                            caps="read;edit_posts")
        _, findings, _ = audit_text(text)
        self.assertEqual(findings_for(findings, "legacy-level"), [])

    def test_builtin_with_usual_levels_warns_once(self):
        caps = sorted(EDITOR_26 | {"level_%d" % n for n in range(8)})
        text = HEADER + row("editor", "Editor", users=3,
                            caps=";".join(caps), custom="no")
        _, findings, _ = audit_text(text)
        found = findings_for(findings, "legacy-level", "editor")
        self.assertEqual(len(found), 1)
        for number in range(8):
            self.assertIn("level_%d" % number, found[0].message)


class TestStaleCustomRoles(unittest.TestCase):
    """Stale custom roles with zero users warn."""

    def test_exactly_365_days_passes(self):
        text = HEADER + row("old_role", "Old Role", users=0,
                            caps="read;edit_posts",
                            modified="2025-12-06")
        _, findings, _ = audit_text(text)
        self.assertEqual(
            findings_for(findings, "stale-custom-role"), [])

    def test_366_days_warns(self):
        text = HEADER + row("old_role", "Old Role", users=0,
                            caps="read;edit_posts",
                            modified="2025-12-05")
        _, findings, _ = audit_text(text)
        found = findings_for(findings, "stale-custom-role",
                             "old_role")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].severity, "warning")
        self.assertIn("2025-12-05", found[0].message)

    def test_role_with_users_never_stale(self):
        text = HEADER + row("old_role", "Old Role", users=1,
                            caps="read;edit_posts",
                            modified="2020-01-01")
        _, findings, _ = audit_text(text)
        self.assertEqual(
            findings_for(findings, "stale-custom-role"), [])

    def test_builtin_role_never_stale(self):
        text = HEADER + row("contributor", "Contributor", users=0,
                            caps=";".join(sorted(CONTRIBUTOR_3)),
                            custom="no", modified="2020-01-01")
        _, findings, _ = audit_text(text)
        self.assertEqual(
            findings_for(findings, "stale-custom-role"), [])

    def test_missing_modified_date_never_stale(self):
        text = HEADER + row("old_role", "Old Role", users=0,
                            caps="read;edit_posts", modified="")
        _, findings, _ = audit_text(text)
        self.assertEqual(
            findings_for(findings, "stale-custom-role"), [])

    def test_stale_days_is_tunable(self):
        text = HEADER + row("old_role", "Old Role", users=0,
                            caps="read;edit_posts",
                            modified="2025-12-05")
        _, findings, _ = audit_text(text, stale_days=400)
        self.assertEqual(
            findings_for(findings, "stale-custom-role"), [])


class TestTooManyAdmins(unittest.TestCase):
    """The administrator role with more than 5 users warns."""

    def test_exactly_five_users_passes(self):
        text = HEADER + row("administrator", "Administrator",
                            users=5, caps=";".join(sorted(ADMIN_50)),
                            custom="no")
        _, findings, _ = audit_text(text)
        self.assertEqual(
            findings_for(findings, "too-many-admins"), [])

    def test_six_users_warns(self):
        text = HEADER + row("administrator", "Administrator",
                            users=6, caps=";".join(sorted(ADMIN_50)),
                            custom="no")
        _, findings, _ = audit_text(text)
        found = findings_for(findings, "too-many-admins",
                             "administrator")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].severity, "warning")
        self.assertIn("6", found[0].message)

    def test_custom_administrator_slug_is_not_counted(self):
        text = HEADER + row("administrator", "Custom Admin",
                            users=9, caps="read", custom="yes")
        _, findings, _ = audit_text(text)
        self.assertEqual(
            findings_for(findings, "too-many-admins"), [])
        self.assertEqual(
            len(findings_for(findings, "slug-collision",
                             "administrator")), 1)

    def test_other_roles_are_not_counted(self):
        text = HEADER + row("editor", "Editor", users=9,
                            caps=";".join(sorted(EDITOR_26)),
                            custom="no")
        _, findings, _ = audit_text(text)
        self.assertEqual(
            findings_for(findings, "too-many-admins"), [])

    def test_max_admins_is_tunable(self):
        text = HEADER + row("administrator", "Administrator",
                            users=6, caps=";".join(sorted(ADMIN_50)),
                            custom="no")
        _, findings, _ = audit_text(text, max_admins=6)
        self.assertEqual(
            findings_for(findings, "too-many-admins"), [])


class TestBadData(unittest.TestCase):
    """Bad rows are reported and skipped, one finding each."""

    def test_malformed_row(self):
        text = HEADER + "only,three,fields\n"
        _, findings, summary = audit_text(text)
        self.assertEqual(summary["roles"], 0)
        found = findings_for(findings, "malformed-row")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].subject, "row 2")
        self.assertIn("3 fields", found[0].message)

    def test_missing_slug(self):
        text = HEADER + row("", "No Slug", users=1, caps="read")
        _, findings, summary = audit_text(text)
        self.assertEqual(summary["roles"], 0)
        self.assertEqual(len(findings_for(findings, "missing-slug")),
                         1)

    def test_invalid_user_count(self):
        text = HEADER + row("bad_count", "Bad Count", users="many",
                            caps="read")
        _, findings, summary = audit_text(text)
        self.assertEqual(summary["roles"], 0)
        found = findings_for(findings, "invalid-user-count")
        self.assertEqual(len(found), 1)
        self.assertIn("many", found[0].message)

    def test_negative_user_count(self):
        text = HEADER + row("bad_count", "Bad Count", users="-1",
                            caps="read")
        _, findings, summary = audit_text(text)
        self.assertEqual(summary["roles"], 0)
        self.assertEqual(
            len(findings_for(findings, "invalid-user-count")), 1)

    def test_blank_user_count(self):
        text = HEADER + row("bad_count", "Bad Count", users="",
                            caps="read")
        _, findings, summary = audit_text(text)
        self.assertEqual(summary["roles"], 0)
        self.assertEqual(
            len(findings_for(findings, "invalid-user-count")), 1)

    def test_invalid_custom_flag(self):
        text = HEADER + row("bad_custom", "Bad Custom", users=1,
                            caps="read", custom="perhaps")
        _, findings, summary = audit_text(text)
        self.assertEqual(summary["roles"], 0)
        self.assertEqual(
            len(findings_for(findings, "invalid-custom")), 1)

    def test_invalid_modified_date(self):
        text = HEADER + row("bad_date", "Bad Date", users=1,
                            caps="read", modified="not-a-date")
        _, findings, summary = audit_text(text)
        self.assertEqual(summary["roles"], 0)
        self.assertEqual(
            len(findings_for(findings, "invalid-modified-date")), 1)

    def test_invalid_created_date(self):
        text = HEADER + row("bad_created", "Bad Created", users=1,
                            caps="read", created="not-a-date")
        _, findings, summary = audit_text(text)
        self.assertEqual(summary["roles"], 0)
        self.assertEqual(
            len(findings_for(findings, "invalid-created-date")), 1)

    def test_one_bad_row_does_not_stop_the_run(self):
        text = HEADER
        text += row("bad_count", "Bad Count", users="many",
                    caps="read")
        text += row("writer", "Writer", users=1, caps="read")
        _, findings, summary = audit_text(text)
        self.assertEqual(summary["roles"], 1)
        self.assertEqual(summary["bad_data"], 1)

    def test_empty_input(self):
        with self.assertRaises(ValueError):
            wrd.parse_csv(io.StringIO(""))

    def test_missing_role_column(self):
        text = "display_name,user_count\nWriter,1\n"
        with self.assertRaises(ValueError):
            wrd.parse_csv(io.StringIO(text))

    def test_missing_capabilities_column(self):
        text = "role,display_name\nwriter,Writer\n"
        with self.assertRaises(ValueError):
            wrd.parse_csv(io.StringIO(text))


class TestParsing(unittest.TestCase):
    """Parsing handles the export variations a real file has."""

    def test_custom_flag_variants(self):
        for value, expected in (("YES", True), ("True", True),
                                ("1", True), ("NO", False),
                                ("false", False), ("0", False)):
            text = HEADER + row("helper", "Helper", users=1,
                                caps="read;manage_options",
                                custom=value)
            roles, _, _ = audit_text(text)
            self.assertEqual(roles[0]["custom"], expected, value)

    def test_blank_custom_flag_inferred_from_slug(self):
        text = HEADER + row("editor", "Editor", users=1,
                            caps=";".join(sorted(EDITOR_26)),
                            custom="")
        roles, findings, _ = audit_text(text)
        self.assertFalse(roles[0]["custom"])
        self.assertEqual(findings_for(findings, "drift-added"), [])
        text = HEADER + row("helper", "Helper", users=1,
                            caps="read", custom="")
        roles, _, _ = audit_text(text)
        self.assertTrue(roles[0]["custom"])

    def test_capabilities_are_lowercased_and_deduplicated(self):
        text = HEADER + row("writer", "Writer", users=1,
                            caps="Read; read;EDIT_POSTS")
        roles, _, _ = audit_text(text)
        self.assertEqual(roles[0]["capabilities"],
                         {"read", "edit_posts"})

    def test_blank_display_name_uses_slug(self):
        text = HEADER + row("writer", "", users=1, caps="read")
        roles, _, _ = audit_text(text)
        self.assertEqual(roles[0]["display_name"], "writer")

    def test_column_aliases(self):
        text = ("slug,name,users,caps,is_custom,created,"
                "last_modified\n"
                "writer,Writer,1,read,yes,2024-01-01,2026-11-01\n")
        roles, findings, summary = audit_text(text)
        self.assertEqual(summary["roles"], 1)
        self.assertEqual(roles[0]["slug"], "writer")
        self.assertEqual(roles[0]["user_count"], 1)
        self.assertTrue(roles[0]["custom"])
        self.assertEqual(findings, [])

    def test_missing_optional_columns_skip_those_checks(self):
        text = "role,capabilities\nwriter,read\n"
        roles, findings, summary = audit_text(text)
        self.assertEqual(summary["roles"], 1)
        self.assertIsNone(roles[0]["user_count"])
        self.assertTrue(roles[0]["custom"])
        self.assertEqual(findings, [])

    def test_bom_header_is_handled(self):
        text = "\ufeff" + HEADER + row("writer", "Writer", users=1,
                                        caps="read")
        _, _, summary = audit_text(text)
        self.assertEqual(summary["roles"], 1)

    def test_extra_columns_are_ignored(self):
        text = ("role,display_name,user_count,capabilities,custom,"
                "created_date,last_modified,notes\n"
                "writer,Writer,1,read,yes,2024-01-01,2026-11-01,"
                "hello\n")
        _, _, summary = audit_text(text)
        self.assertEqual(summary["roles"], 1)

    def test_blank_lines_are_skipped(self):
        text = HEADER + "\n" + row("writer", "Writer", users=1,
                                    caps="read") + "\n"
        _, _, summary = audit_text(text)
        self.assertEqual(summary["roles"], 1)


class TestRoleTable(unittest.TestCase):
    """The per-role capability table ranks risk correctly."""

    def test_duplicate_slugs_get_separate_rows(self):
        text = HEADER
        text += row("editor", "Editor", users=3,
                    caps=";".join(sorted(EDITOR_26)), custom="no")
        text += row("editor", "Custom Editor", users=1,
                    caps="read", custom="yes")
        _, _, summary = audit_text(text)
        rows = summary["role_table"]
        self.assertEqual(len(rows), 2)
        builtin = [item for item in rows
                   if item["display_name"] == "Editor"][0]
        custom = [item for item in rows
                  if item["display_name"] == "Custom Editor"][0]
        self.assertEqual(builtin["findings"], 0)
        self.assertEqual(custom["findings"], 1)
        self.assertEqual(builtin["risk"], "clean")
        self.assertEqual(custom["risk"], "high")

    def test_ranking_is_errors_then_warnings_then_slug(self):
        text = HEADER
        text += row("zebra", "Zebra", users=0, caps="read")
        text += row("alpha", "Alpha", users=1, caps="read;level_1")
        text += row("mid", "Mid", users=1,
                    caps="read;manage_options")
        _, _, summary = audit_text(text)
        slugs = [item["slug"] for item in summary["role_table"]]
        self.assertEqual(slugs, ["mid", "zebra", "alpha"])

    def test_custom_rows_show_dashes_for_core(self):
        text = HEADER + row("writer", "Writer", users=1,
                            caps="read;edit_posts")
        _, _, summary = audit_text(text)
        table_row = summary["role_table"][0]
        self.assertIsNone(table_row["core"])
        self.assertIsNone(table_row["added"])
        self.assertIsNone(table_row["removed"])
        self.assertEqual(table_row["caps"], 2)

    def test_builtin_rows_show_core_and_drift_counts(self):
        caps = sorted((EDITOR_26 - {"manage_links"})
                      | {"install_plugins"})
        text = HEADER + row("editor", "Editor", users=3,
                            caps=";".join(caps), custom="no")
        _, _, summary = audit_text(text)
        table_row = summary["role_table"][0]
        self.assertEqual(table_row["core"], 26)
        self.assertEqual(table_row["added"], 1)
        self.assertEqual(table_row["removed"], 1)
        self.assertEqual(table_row["caps"], 26)
        self.assertEqual(table_row["dangerous"], 0)


class TestSampleFiles(unittest.TestCase):
    """The example files produce their documented counts."""

    def setUp(self):
        self.base = os.path.join(
            os.path.dirname(os.path.dirname(
                os.path.abspath(__file__))), "examples")

    def run_file(self, name, argv=None):
        path = os.path.join(self.base, name)
        args = [path, "--as-of", AS_OF]
        if argv:
            args.extend(argv)
        with io.StringIO() as buffer, redirect_stdout(buffer):
            code = wrd.main(args)
            return code, buffer.getvalue()

    def test_sample_counts(self):
        _, output = self.run_file("sample.csv")
        self.assertIn(
            "Roles: 15, findings: 24, errors: 17, warnings: 7",
            output)
        self.assertIn(
            "Users: 24, custom roles: 10, built-in roles: 5, "
            "distinct capabilities: 56", output)
        self.assertIn(
            "Dangerous capabilities: 3, drift added: 1, "
            "drift removed: 1, zero users: 4, no capabilities: 1, "
            "duplicate display names: 1, slug collisions: 1, "
            "near-admin roles: 1, legacy levels: 2, "
            "stale custom roles: 2, too many admins: 1, "
            "bad data: 6", output)

    def test_sample_headline_findings(self):
        _, output = self.run_file("sample.csv")
        self.assertIn(
            "ERROR [dangerous-capability] shop_manager: custom "
            "role shop_manager holds dangerous capability "
            "manage_options", output)
        self.assertIn(
            "ERROR [drift-added] editor: built-in role editor "
            "has extra capability install_plugins", output)
        self.assertIn(
            "WARNING [drift-removed] editor: built-in role "
            "editor is missing core capability manage_links",
            output)
        self.assertIn(
            "WARNING [near-admin] seo_editor: custom role "
            "seo_editor holds 40 capabilities", output)
        self.assertIn(
            "WARNING [stale-custom-role] old_role_b: custom role "
            "old_role_b has no users and was last modified "
            "2025-12-05", output)
        self.assertNotIn(
            "WARNING [stale-custom-role] old_role_a", output)

    def test_sample_boundary_rows_pass(self):
        _, output = self.run_file("sample.csv")
        self.assertIn("content_manager", output)
        table = output.split("Role capability table:")[1]
        content = [line for line in table.splitlines()
                   if line.startswith("content_manager")][0]
        self.assertIn("0  clean", content)

    def test_clean_file(self):
        code, output = self.run_file("clean.csv")
        self.assertEqual(code, 0)
        self.assertIn(
            "Roles: 5, findings: 0, errors: 0, warnings: 0",
            output)
        self.assertIn("All roles clean.", output)

    def test_warnings_only_file(self):
        code, output = self.run_file("warnings-only.csv")
        self.assertEqual(code, 0)
        self.assertIn(
            "Roles: 2, findings: 2, errors: 0, warnings: 2",
            output)
        code, _ = self.run_file("warnings-only.csv",
                                ["--check"])
        self.assertEqual(code, 0)
        code, _ = self.run_file("warnings-only.csv",
                                ["--check", "--strict"])
        self.assertEqual(code, 1)

    def test_json_mirrors_text(self):
        _, text_output = self.run_file("sample.csv")
        _, json_output = self.run_file("sample.csv", ["--json"])
        report = json.loads(json_output)
        self.assertEqual(report["roles"], 15)
        self.assertEqual(report["errors"], 17)
        self.assertEqual(report["warnings"], 7)
        self.assertEqual(len(report["findings"]), 24)
        self.assertEqual(len(report["role_table"]), 15)
        self.assertEqual(report["dangerous_capabilities"], 3)
        self.assertEqual(report["bad_data"], 6)
        self.assertIn("Roles: 15, findings: 24", text_output)


class TestCli(unittest.TestCase):
    """CLI flags, exit codes, and input routes behave."""

    def run_main(self, args, stdin_text=None):
        old_stdin = sys.stdin
        if stdin_text is not None:
            sys.stdin = io.StringIO(stdin_text)
        try:
            with io.StringIO() as buffer, redirect_stdout(buffer):
                code = wrd.main(args)
                return code, buffer.getvalue()
        finally:
            sys.stdin = old_stdin

    def test_sample_check_exits_one(self):
        path = os.path.join(
            os.path.dirname(os.path.dirname(
                os.path.abspath(__file__))),
            "examples", "sample.csv")
        code, _ = self.run_main([path, "--as-of", AS_OF, "--check"])
        self.assertEqual(code, 1)

    def test_clean_check_exits_zero(self):
        path = os.path.join(
            os.path.dirname(os.path.dirname(
                os.path.abspath(__file__))),
            "examples", "clean.csv")
        code, _ = self.run_main([path, "--as-of", AS_OF, "--check"])
        self.assertEqual(code, 0)

    def test_bad_as_of_exits_two(self):
        code, _ = self.run_main(["-", "--as-of", "not-a-date"])
        self.assertEqual(code, 2)

    def test_missing_file_exits_two(self):
        code, _ = self.run_main(["/tmp/does-not-exist-roles.csv"])
        self.assertEqual(code, 2)

    def test_invalid_flag_value_exits_two(self):
        with self.assertRaises(SystemExit) as caught:
            self.run_main(["-", "--near-admin-caps", "0"])
        self.assertEqual(caught.exception.code, 2)

    def test_stdin_input(self):
        text = HEADER + row("writer", "Writer", users=1,
                            caps="read")
        code, output = self.run_main(["--as-of", AS_OF],
                                     stdin_text=text)
        self.assertEqual(code, 0)
        self.assertIn("Roles: 1, findings: 0", output)

    def test_out_writes_file(self):
        path = os.path.join(
            os.path.dirname(os.path.dirname(
                os.path.abspath(__file__))),
            "examples", "clean.csv")
        with tempfile.NamedTemporaryFile(
                "w", suffix=".txt", delete=False) as handle:
            out_path = handle.name
        try:
            code, output = self.run_main(
                [path, "--as-of", AS_OF, "--out", out_path])
            self.assertEqual(code, 0)
            self.assertEqual(output, "")
            with open(out_path, encoding="utf-8") as handle:
                self.assertIn("All roles clean.", handle.read())
        finally:
            os.unlink(out_path)

    def test_flag_variants_change_sample_counts(self):
        path = os.path.join(
            os.path.dirname(os.path.dirname(
                os.path.abspath(__file__))),
            "examples", "sample.csv")
        _, output = self.run_main(
            [path, "--as-of", AS_OF, "--near-admin-caps", "41"])
        self.assertIn("near-admin roles: 0", output)
        _, output = self.run_main(
            [path, "--as-of", AS_OF, "--max-admins", "6"])
        self.assertIn("too many admins: 0", output)
        _, output = self.run_main(
            [path, "--as-of", AS_OF, "--stale-days", "400"])
        self.assertIn("stale custom roles: 0", output)


if __name__ == "__main__":
    unittest.main()
