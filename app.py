"""Smart Laundry Service - Flask web application.

Routes only talk to the facade and to the repository; all business logic is in ``patterns/``.
Run:   python app.py      then open http://127.0.0.1:5000
"""
from datetime import datetime, timedelta
from functools import wraps

from flask import (Flask, flash, g, jsonify, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

import repository
from catalog import GARMENTS, build_catalog
from i18n import EXTRA_LABELS, SERVICE_LABELS, STATUS_LABELS, money, msg
from patterns import state
from patterns.builder import ValidationError
from patterns.command import UndoError
from patterns.decorator import EXTRAS_ORDER
from patterns.facade import LaundryFacade
from patterns.singleton import AppConfig, Database

# Seven steps the customer sees. The back-end has five statuses, so several steps are
# derived: "courier assigned" / "items received" appear once the order has been accepted.
TRACK_STEPS = ["Order placed", "Courier assigned", "Items received", "Being cleaned",
               "Quality check", "Ready for delivery", "Order delivered"]
TRACK_CURRENT = {"new": 0, "washing": 3, "drying": 4, "ready": 5, "delivered": 6}


def item_title(item):
    """'Dry clean · Coat + Stain removal' from a stored order line."""
    garment = GARMENTS.get(item["garment"], (None, item["garment"]))[1]
    extras = [EXTRA_LABELS.get(e, e) for e in filter(None, (item.get("extras") or "").split(","))]
    text = f"{SERVICE_LABELS.get(item['service'], item['service'])} · {garment}"
    return text + (" + " + ", ".join(extras) if extras else "")


def eta_of(data):
    created = datetime.strptime(data["order"]["created_at"], "%Y-%m-%d %H:%M:%S")
    express = any("express" in (i.get("extras") or "") for i in data["items"])
    days = max(GARMENTS.get(i["garment"], (0, 0, 0, 3))[3] for i in data["items"])
    return created + timedelta(days=1 if express else days)


def create_app():
    app = Flask(__name__)
    app.secret_key = AppConfig().secret_key
    Database().init_schema()
    if repository.get_user_by_username("admin") is None:       # staff account for the demo
        repository.create_user("admin", generate_password_hash("admin123"), "admin")
    facade = LaundryFacade()

    # ------------------------------------------------------------ helpers
    @app.before_request
    def load_user():
        g.user = repository.get_user(session["user_id"]) if "user_id" in session else None

    @app.context_processor
    def inject_globals():
        unread = repository.unread_count(g.user["id"]) if g.user else 0
        return {"cfg": AppConfig(), "unread": unread, "service_labels": SERVICE_LABELS,
                "label_of": lambda name: STATUS_LABELS.get(name, name),
                "msg": msg, "money": money, "item_title": item_title,
                "catalog": build_catalog()}

    def login_required(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if g.user is None:
                flash("Please log in first.", "error")
                return redirect(url_for("login", next=request.path))
            return view(*args, **kwargs)
        return wrapper

    def admin_required(view):
        @wraps(view)
        @login_required
        def wrapper(*args, **kwargs):
            if g.user["role"] != "admin":
                flash("Staff only.", "error")
                return redirect(url_for("dashboard"))
            return view(*args, **kwargs)
        return wrapper

    def customer_required(view):
        """Staff accounts only process orders; they cannot place them."""
        @wraps(view)
        @login_required
        def wrapper(*args, **kwargs):
            if g.user["role"] == "admin":
                if request.method == "POST":
                    return jsonify(ok=False, error="Staff accounts cannot place orders."), 403
                flash("Staff accounts cannot place orders. Use a customer account.", "error")
                return redirect(url_for("admin"))
            return view(*args, **kwargs)
        return wrapper

    def safe_next():
        target = request.values.get("next", "")
        return target if target.startswith("/") and not target.startswith("//") else ""

    # ------------------------------------------------------------ public pages
    @app.route("/")
    def index():
        return render_template("index.html", catalog=build_catalog())

    @app.route("/services")
    def services():
        return render_template("services.html", catalog=build_catalog())

    @app.route("/api/price", methods=["POST"])
    def api_price():
        """Price preview. Works for guests too (they just have no loyalty points)."""
        payload = request.get_json(silent=True) or {}
        try:
            result = facade.price_preview(g.user["id"] if g.user else None,
                                          payload.get("items", []), payload.get("promo", ""))
        except ValidationError as error:
            return jsonify(ok=False, error=msg(error)), 400
        return jsonify(ok=True, order=result)

    # ------------------------------------------------------------ accounts
    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            if len(username) < 3 or len(password) < 6:
                flash("Username: at least 3 characters, password: at least 6.", "error")
            elif repository.get_user_by_username(username):
                flash("This username is already taken.", "error")
            else:
                user_id = repository.create_user(username, generate_password_hash(password))
                session["user_id"] = user_id
                flash("Account created. Welcome!", "ok")
                return redirect(safe_next() or url_for("dashboard"))
        return render_template("register.html", next=safe_next())

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            user = repository.get_user_by_username(request.form.get("username", "").strip())
            if user and check_password_hash(user["password_hash"], request.form.get("password", "")):
                session["user_id"] = user["id"]
                return redirect(safe_next() or url_for("dashboard"))
            flash("Wrong username or password.", "error")
        return render_template("login.html", next=safe_next())

    @app.route("/logout")
    def logout():
        session.clear()
        flash("You are logged out.", "ok")
        return redirect(url_for("index"))

    # ------------------------------------------------------------ customer pages
    @app.route("/dashboard")
    @login_required
    def dashboard():
        if g.user["role"] == "admin":
            return redirect(url_for("admin"))
        orders = repository.list_orders(g.user["id"])
        return render_template("dashboard.html", stats=repository.user_stats(g.user["id"]),
                               orders=orders, notes=repository.list_notifications(g.user["id"]),
                               active=[o for o in orders if o["status"] in ("new", "washing", "drying", "ready")],
                               history=[o for o in orders if o["status"] in ("delivered", "cancelled")],
                               tiers=AppConfig().loyalty_tiers)

    @app.route("/orders/new", methods=["GET", "POST"])
    @customer_required
    def new_order():
        if request.method == "POST":
            payload = request.get_json(silent=True) or {}
            try:
                order_id = facade.place_order(g.user["id"], payload.get("items", []),
                                              payload.get("promo", ""))
            except ValidationError as error:
                return jsonify(ok=False, error=msg(error)), 400
            return jsonify(ok=True, order_id=order_id,
                           redirect=url_for("order_detail", order_id=order_id))
        return render_template("new_order.html", catalog=build_catalog(),
                               extras_order=EXTRAS_ORDER, extra_labels=EXTRA_LABELS)

    def _own_order_or_none(order_id):
        data = repository.get_order(order_id)
        if data is None:
            return None
        if g.user["role"] != "admin" and data["order"]["user_id"] != g.user["id"]:
            return None
        return data

    @app.route("/api/orders/<int:order_id>/items")
    @login_required
    def api_order_items(order_id):
        """Lines of an order, so the page can 'repeat' it into the cart."""
        data = _own_order_or_none(order_id)
        if data is None:
            return jsonify(ok=False, error="Order not found."), 404
        items = [{"garment": i["garment"], "service": i["service"], "qty": i["qty"],
                  "extras": [e for e in i["extras"].split(",") if e]} for i in data["items"]]
        return jsonify(ok=True, items=items)

    @app.route("/orders/<int:order_id>")
    @login_required
    def order_detail(order_id):
        data = _own_order_or_none(order_id)
        if data is None:
            flash("Order not found.", "error")
            return redirect(url_for("dashboard"))
        status = data["order"]["status"]
        return render_template("order.html", data=data, steps=TRACK_STEPS,
                               current=TRACK_CURRENT.get(status, -1), eta=eta_of(data),
                               can_cancel=state.state_from_name(status).can_cancel)

    @app.route("/orders/<int:order_id>/cancel", methods=["POST"])
    @login_required
    def cancel_order(order_id):
        if _own_order_or_none(order_id) is None:
            flash("Order not found.", "error")
            return redirect(url_for("dashboard"))
        try:
            facade.cancel_order(order_id)
            flash("Order cancelled.", "ok")
        except state.InvalidTransition as error:
            flash(msg(error), "error")
        return redirect(url_for("order_detail", order_id=order_id))

    @app.route("/notifications", methods=["GET", "POST"])
    @login_required
    def notifications():
        if request.method == "POST":
            repository.mark_all_read(g.user["id"])
            return redirect(request.form.get("back") or url_for("notifications"))
        return render_template("notifications.html",
                               notes=repository.list_notifications(g.user["id"]))

    # ------------------------------------------------------------ staff panel
    @app.route("/admin")
    @admin_required
    def admin():
        return render_template("admin.html", orders=repository.list_orders(),
                               stats=repository.admin_stats(),
                               history=[msg(h) for h in facade.history.recent(5)],
                               next_label=lambda name: state.state_from_name(name).next_state())

    @app.route("/admin/undo", methods=["POST"])
    @admin_required
    def admin_undo():
        try:
            flash("Undone: " + facade.undo_last(), "ok")
        except (UndoError, state.InvalidTransition, ValidationError) as error:
            flash(msg(error), "error")
        return redirect(url_for("admin"))

    @app.route("/admin/orders/<int:order_id>/advance", methods=["POST"])
    @admin_required
    def admin_advance(order_id):
        try:
            new_status = facade.advance_order(order_id)
            flash(f"Order #{order_id} -> {STATUS_LABELS.get(new_status, new_status)}", "ok")
        except (state.InvalidTransition, ValidationError) as error:
            flash(msg(error), "error")
        return redirect(url_for("admin"))

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("error.html", title="Page not found",
                               text="This page does not exist. Go back to the home page."), 404

    @app.errorhandler(500)
    def server_error(_error):
        return render_template("error.html", title="Something went wrong",
                               text="We already know about the problem. Try refreshing the page."), 500

    return app


if __name__ == "__main__":
    create_app().run(debug=True)
