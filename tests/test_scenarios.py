"""User-scenario tests.  Run from the project folder:   python -m unittest -v

Every test starts with an EMPTY temporary database, so tests do not depend on each other.
"""
import os
import tempfile
import unittest

import repository
from app import create_app
from patterns.adapter import LegacySmsAdapter, SmsProvider
from patterns.builder import OrderBuilder, ValidationError
from patterns.command import CommandHistory, UndoError
from patterns.facade import LaundryFacade
from patterns.singleton import AppConfig, Database
from patterns.state import InvalidTransition, advance, cancel


class BaseCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        cfg = AppConfig()
        cfg.db_path = os.path.join(self.tmp.name, "test.db")
        cfg.outbox_path = os.path.join(self.tmp.name, "outbox.log")
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    # helpers
    def register(self, client, name="anna", password="secret1"):
        return client.post("/register", data={"username": name, "password": password},
                           follow_redirects=True)

    def login(self, client, name, password):
        return client.post("/login", data={"username": name, "password": password},
                           follow_redirects=True)

    def place(self, client, items, promo=""):
        return client.post("/orders/new", json={"items": items, "promo": promo})

    def admin_client(self):
        client = self.app.test_client()
        self.login(client, "admin", "admin123")
        return client


class Scenario1_Accounts(BaseCase):
    def test_register_logout_login(self):
        page = self.register(self.client)
        self.assertIn(b"Hello, anna", page.data)                    # registered and logged in
        page = self.client.get("/logout", follow_redirects=True)
        self.assertIn(b"You are logged out", page.data)
        page = self.login(self.client, "anna", "secret1")
        self.assertIn(b"Hello, anna", page.data)

    def test_wrong_password_and_duplicate_name(self):
        self.register(self.client)
        other = self.app.test_client()
        self.assertIn(b"Wrong username or password", self.login(other, "anna", "bad-pass").data)
        self.assertIn(b"already taken", self.register(other, "anna", "another1").data)

    def test_password_is_not_stored_in_plain_text(self):
        self.register(self.client)
        self.assertNotEqual(repository.get_user_by_username("anna")["password_hash"], "secret1")


class Scenario2_PriceCalculation(BaseCase):
    def test_price_with_services_and_extras(self):
        # shirt 300: wash = 300, + stain 200 = 500, express +30% = 650  -> 2 pcs = 1300
        # trousers 400: dry clean x2.0 = 800
        # jacket 800: iron x0.6 = 480
        order = (OrderBuilder()
                 .add_item("shirt", 2, "wash", ["stain", "express"])
                 .add_item("trousers", 1, "dry_clean")
                 .add_item("jacket", 1, "iron")
                 .build())
        self.assertEqual([i.line_total for i in order.items], [1300, 800, 480])
        self.assertEqual(order.subtotal, 2580)
        self.assertEqual(order.total, 2580)

    def test_preview_api_matches_saved_order(self):
        self.register(self.client)
        items = [{"garment": "shirt", "qty": 2, "service": "wash", "extras": ["stain", "express"]}]
        preview = self.client.post("/api/price", json={"items": items}).get_json()
        self.assertEqual(preview["order"]["total"], 1300)
        order_id = self.place(self.client, items).get_json()["redirect"].rsplit("/", 1)[1]
        saved = repository.get_order(int(order_id))["order"]
        self.assertEqual(saved["total"], 1300)

    def test_invalid_data_is_rejected(self):
        with self.assertRaises(ValidationError):
            OrderBuilder().add_item("spaceship", 1, "wash")
        with self.assertRaises(ValidationError):
            OrderBuilder().add_item("shirt", 0, "wash")
        with self.assertRaises(ValidationError):
            OrderBuilder().add_item("shirt", 1, "teleport")
        with self.assertRaises(ValidationError):
            OrderBuilder().build()                                  # empty order


class Scenario3_Discounts(BaseCase):
    def test_bulk_discount(self):
        order = OrderBuilder().add_item("shirt", 10, "wash").build()   # 3000, bulk 10%
        self.assertEqual((order.discount_name, order.discount_amount, order.total),
                         ("Bulk order", 300, 2700))

    def test_promo_code(self):
        order = OrderBuilder().add_item("coat", 1, "wash").with_promo("student15").build()  # 1200
        self.assertEqual((order.discount_name, order.discount_amount, order.total),
                         ("Promo code", 180, 1020))

    def test_loyalty_and_best_discount_wins(self):
        order = OrderBuilder(points=150).add_item("coat", 1, "wash").build()      # loyalty 5%
        self.assertEqual((order.discount_name, order.discount_percent), ("Loyalty", 5))
        order = OrderBuilder(points=150).add_item("coat", 1, "wash").with_promo("STUDENT15").build()
        self.assertEqual((order.discount_name, order.discount_percent), ("Promo code", 15))


class Scenario4_StatusLifecycleAndNotifications(BaseCase):
    def test_full_lifecycle_with_notifications_and_points(self):
        self.register(self.client)
        items = [{"garment": "coat", "qty": 1, "service": "dry_clean"}]          # 1200 x 2 = 2400
        order_id = int(self.place(self.client, items).get_json()["redirect"].rsplit("/", 1)[1])
        staff = self.admin_client()
        statuses = []
        for _ in range(4):
            staff.post(f"/admin/orders/{order_id}/advance")
            statuses.append(repository.get_order(order_id)["order"]["status"])
        self.assertEqual(statuses, ["washing", "drying", "ready", "delivered"])

        user = repository.get_user_by_username("anna")
        notes = repository.list_notifications(user["id"])
        self.assertEqual(len(notes), 5)                                          # accepted + 4 changes
        self.assertIn("Delivered", notes[0]["message"])
        self.assertEqual(user["points"], 24)                                     # 2400 // 100
        with open(AppConfig().outbox_path, encoding="utf-8") as outbox:
            text = outbox.read()
        self.assertIn("EMAIL to anna", text)
        self.assertIn("SMS to anna", text)

    def test_cannot_advance_after_delivered(self):
        with self.assertRaises(InvalidTransition):
            advance("delivered")


class Scenario5_CancelRules(BaseCase):
    def test_cancel_only_new_order(self):
        self.register(self.client)
        items = [{"garment": "shirt", "qty": 1, "service": "wash"}]
        first = int(self.place(self.client, items).get_json()["redirect"].rsplit("/", 1)[1])
        self.client.post(f"/orders/{first}/cancel")
        self.assertEqual(repository.get_order(first)["order"]["status"], "cancelled")

        second = int(self.place(self.client, items).get_json()["redirect"].rsplit("/", 1)[1])
        self.admin_client().post(f"/admin/orders/{second}/advance")               # now: washing
        page = self.client.post(f"/orders/{second}/cancel", follow_redirects=True)
        self.assertIn(b"Only a new order can be cancelled", page.data)
        self.assertEqual(repository.get_order(second)["order"]["status"], "washing")

    def test_state_functions(self):
        self.assertEqual(cancel("new"), "cancelled")
        with self.assertRaises(InvalidTransition):
            cancel("ready")


class Scenario6_AccessControl(BaseCase):
    def test_login_required(self):
        response = self.client.get("/dashboard")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    def test_customer_cannot_open_staff_panel_or_foreign_order(self):
        self.register(self.client, "anna", "secret1")
        items = [{"garment": "shirt", "qty": 1, "service": "wash"}]
        order_id = int(self.place(self.client, items).get_json()["redirect"].rsplit("/", 1)[1])

        other = self.app.test_client()
        self.register(other, "boris", "secret2")
        self.assertIn(b"Staff only", other.get("/admin", follow_redirects=True).data)
        self.assertIn(b"Order not found", other.get(f"/orders/{order_id}", follow_redirects=True).data)
        # a customer must not be able to move an order forward
        other.post(f"/admin/orders/{order_id}/advance")
        self.assertEqual(repository.get_order(order_id)["order"]["status"], "new")


class Scenario7_DashboardAndPatterns(BaseCase):
    def test_dashboard_statistics(self):
        self.register(self.client)
        items = [{"garment": "shirt", "qty": 2, "service": "wash"}]               # 600
        self.place(self.client, items)
        self.place(self.client, items)
        stats = repository.user_stats(repository.get_user_by_username("anna")["id"])
        self.assertEqual((stats["orders_count"], stats["spent"], stats["active"]), (2, 1200, 2))
        self.assertEqual(stats["favorite_service"], "wash")

    def test_singletons_are_unique(self):
        self.assertIs(AppConfig(), AppConfig())
        self.assertIs(Database(), Database())


class Scenario8_AdapterSms(BaseCase):
    def test_adapter_translates_send_into_gateway_call(self):
        calls = []

        class FakeGateway:                       # foreign class with a different interface
            def push_message(self, recipient_id, body, priority=0):
                calls.append((recipient_id, body))
                return 0

        provider = LegacySmsAdapter(FakeGateway())
        self.assertIsInstance(provider, SmsProvider)
        provider.send("anna", "Order #1 is accepted.")
        self.assertEqual(calls, [("anna", "Order #1 is accepted.")])

    def test_adapter_reports_gateway_error(self):
        class BrokenGateway:
            def push_message(self, recipient_id, body, priority=0):
                return 500

        with self.assertRaises(RuntimeError):
            LegacySmsAdapter(BrokenGateway()).send("anna", "text")

    def test_sms_goes_to_outbox_through_adapter(self):
        self.register(self.client)
        self.place(self.client, [{"garment": "shirt", "qty": 1, "service": "wash"}])
        with open(AppConfig().outbox_path, encoding="utf-8") as outbox:
            self.assertIn("SMS to anna: Order #1 is accepted.", outbox.read())


class Scenario9_CommandUndo(BaseCase):
    def _new_order(self):
        self.register(self.client)
        items = [{"garment": "shirt", "qty": 1, "service": "wash"}]
        return int(self.place(self.client, items).get_json()["redirect"].rsplit("/", 1)[1])

    def test_undo_advance_restores_previous_status(self):
        order_id = self._new_order()
        staff = self.admin_client()
        staff.post(f"/admin/orders/{order_id}/advance")
        staff.post(f"/admin/orders/{order_id}/advance")           # drying
        page = staff.post("/admin/undo", follow_redirects=True)
        self.assertIn(b"Undone:", page.data)
        self.assertEqual(repository.get_order(order_id)["order"]["status"], "washing")

    def test_undo_cancel_and_history_list(self):
        order_id = self._new_order()
        self.client.post(f"/orders/{order_id}/cancel")
        staff = self.admin_client()
        self.assertIn(b"Cancel order #1", staff.get("/admin").data)
        staff.post("/admin/undo")
        self.assertEqual(repository.get_order(order_id)["order"]["status"], "new")

    def test_delivered_cannot_be_undone(self):
        order_id = self._new_order()
        staff = self.admin_client()
        for _ in range(4):
            staff.post(f"/admin/orders/{order_id}/advance")
        page = staff.post("/admin/undo", follow_redirects=True)
        self.assertIn(b"cannot be undone", page.data)
        self.assertEqual(repository.get_order(order_id)["order"]["status"], "delivered")
        self.assertEqual(repository.get_user_by_username("anna")["points"], 0 + 3)  # 300 // 100

    def test_nothing_to_undo(self):
        with self.assertRaises(UndoError):
            CommandHistory().undo_last()
        with self.assertRaises(UndoError):
            LaundryFacade().undo_last()

    def test_customer_cannot_undo(self):
        self._new_order()
        page = self.client.post("/admin/undo", follow_redirects=True)
        self.assertIn(b"Staff only", page.data)


class Scenario10_StaffCannotOrder(BaseCase):
    """Staff accounts process orders, they must not be able to place them."""

    def test_staff_cannot_place_order(self):
        staff = self.admin_client()
        response = self.place(staff, [{"garment": "shirt", "qty": 1, "service": "wash"}])
        self.assertEqual(response.status_code, 403)
        page = staff.get("/orders/new", follow_redirects=True)
        self.assertIn(b"Staff accounts cannot place orders", page.data)
        self.assertIn(b"Staff panel", page.data)
        self.assertNotIn(b"Place order", page.data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
