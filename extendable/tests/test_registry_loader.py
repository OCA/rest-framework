# Copyright 2026 Comunitea
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl.html)

from unittest import mock

from odoo.tests import TransactionCase

from extendable.registry import ExtendableClassesRegistry

from ..registry import _extendable_registries_database


class TestExtendableRegistryLoader(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.loader = cls.env["extendable.registry.loader"]
        cls.dbname = cls.env.cr.dbname
        # Keep the registry built by Odoo for this database and restore it
        # at the end of the test class
        previous_registry = _extendable_registries_database.get(cls.dbname)
        if previous_registry is not None:
            cls.addClassCleanup(
                _extendable_registries_database.__setitem__,
                cls.dbname,
                previous_registry,
            )

    def _built_matchings(self, **kwargs):
        registry = mock.Mock(spec=ExtendableClassesRegistry)
        self.loader.build_registry(registry, **kwargs)
        registry.init_registry.assert_called_once()
        return registry.init_registry.call_args.args[0]

    def test_init_global_registry(self):
        registry = self.loader._init_global_registry()
        self.assertIsInstance(registry, ExtendableClassesRegistry)
        self.assertIs(_extendable_registries_database[self.dbname], registry)

    def test_register_hook_replaces_global_registry(self):
        old_registry = self.loader._init_global_registry()
        self.loader._register_hook()
        new_registry = _extendable_registries_database[self.dbname]
        self.assertIsInstance(new_registry, ExtendableClassesRegistry)
        self.assertIsNot(new_registry, old_registry)

    def test_build_registry_default_states(self):
        matchings = self._built_matchings()
        # `base` is always the first addon of the graph
        self.assertEqual(matchings[0], "odoo.addons.base.*")
        # this addon is installed (or about to be) while running its tests
        self.assertIn("odoo.addons.extendable.*", matchings)

    def test_build_registry_custom_states(self):
        matchings = self._built_matchings(states=("installed",))
        self.assertIn("odoo.addons.base.*", matchings)
        self.assertIn("odoo.addons.extendable.*", matchings)

    def test_build_registry_states_without_matching_module(self):
        # no module is in this state, only `base` remains in the graph
        matchings = self._built_matchings(states=("no-module-in-this-state",))
        self.assertEqual(matchings, ["odoo.addons.base.*"])

    def test_build_registry_exclude_addons(self):
        matchings = self._built_matchings(exclude_addons=["extendable"])
        self.assertIn("odoo.addons.base.*", matchings)
        self.assertNotIn("odoo.addons.extendable.*", matchings)

    def test_build_registry_addons_are_ordered_by_dependencies(self):
        matchings = self._built_matchings()
        # `extendable` depends (indirectly) on `base`, so `base` goes first
        self.assertLess(
            matchings.index("odoo.addons.base.*"),
            matchings.index("odoo.addons.extendable.*"),
        )
