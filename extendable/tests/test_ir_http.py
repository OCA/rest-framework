# Copyright 2026 Comunitea
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl.html)

from unittest import mock

from odoo.tests import TransactionCase

from extendable import context
from extendable.registry import ExtendableClassesRegistry

from ..registry import _extendable_registries_database

IR_HTTP_REQUEST = "odoo.addons.extendable.models.ir_http.request"


class TestExtendableContextRegistry(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ir_http = cls.env["ir.http"]
        cls.dbname = cls.env.cr.dbname

    def _patch_request(self):
        # `request` is an unbound werkzeug proxy outside of an HTTP request,
        # so it must be replaced explicitly (mock can't introspect it)
        request = mock.MagicMock()
        request.env.cr.dbname = self.dbname
        patcher = mock.patch(IR_HTTP_REQUEST, new=request)
        patcher.start()
        self.addCleanup(patcher.stop)
        return request

    def test_context_registry_is_set_during_the_request(self):
        self._patch_request()
        registry = ExtendableClassesRegistry()
        with mock.patch.dict(_extendable_registries_database, {self.dbname: registry}):
            self.assertIsNone(context.extendable_registry.get())
            with self.ir_http._extendable_context_registry():
                self.assertIs(context.extendable_registry.get(), registry)
            self.assertIsNone(context.extendable_registry.get())

    def test_context_registry_without_registry_for_the_database(self):
        self._patch_request()
        with mock.patch.dict(_extendable_registries_database, clear=True):
            with self.ir_http._extendable_context_registry():
                # a database without registry gets an empty one
                self.assertEqual(context.extendable_registry.get(), {})
            self.assertIsNone(context.extendable_registry.get())

    def test_context_registry_is_reset_on_error(self):
        self._patch_request()
        registry = ExtendableClassesRegistry()
        with mock.patch.dict(_extendable_registries_database, {self.dbname: registry}):
            with self.assertRaises(ValueError):
                with self.ir_http._extendable_context_registry():
                    raise ValueError("boom")
            self.assertIsNone(context.extendable_registry.get())

    def test_context_registry_restores_the_previous_value(self):
        self._patch_request()
        outer = ExtendableClassesRegistry()
        inner = ExtendableClassesRegistry()
        token = context.extendable_registry.set(outer)
        self.addCleanup(context.extendable_registry.reset, token)
        with mock.patch.dict(_extendable_registries_database, {self.dbname: inner}):
            with self.ir_http._extendable_context_registry():
                self.assertIs(context.extendable_registry.get(), inner)
            self.assertIs(context.extendable_registry.get(), outer)


class TestExtendableDispatch(TransactionCase):
    def test_dispatch_runs_inside_the_extendable_context(self):
        dbname = self.env.cr.dbname
        registry = ExtendableClassesRegistry()
        seen = []

        def endpoint(**kwargs):
            # called by the standard `ir.http._dispatch`, once the extendable
            # context has been set up
            seen.append(context.extendable_registry.get())
            return "result"

        endpoint.routing = {}
        request = mock.MagicMock()
        request.env.cr.dbname = dbname
        request.params = {}
        # The extendable `ir.http` and the standard one both read `request`
        with (
            mock.patch(IR_HTTP_REQUEST, new=request),
            mock.patch("odoo.addons.base.models.ir_http.request", new=request),
            mock.patch.dict(_extendable_registries_database, {dbname: registry}),
        ):
            result = type(self.env["ir.http"])._dispatch(endpoint)
        self.assertEqual(result, "result")
        self.assertEqual(seen, [registry])
        # and the context is restored once the request has been dispatched
        self.assertIsNone(context.extendable_registry.get())
