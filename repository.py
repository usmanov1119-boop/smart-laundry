"""All SQL queries in one place. Everything goes through the Database singleton."""
from datetime import datetime

from patterns.singleton import Database


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ---------------------------------------------------------------- users
def create_user(username, password_hash, role="customer"):
    with Database().session() as conn:
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, role, created_at) VALUES (?, ?, ?, ?)",
            (username, password_hash, role, now()))
        return cur.lastrowid


def get_user_by_username(username):
    with Database().session() as conn:
        return conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()


def get_user(user_id):
    with Database().session() as conn:
        return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def add_points(user_id, points):
    with Database().session() as conn:
        conn.execute("UPDATE users SET points = points + ? WHERE id = ?", (points, user_id))


# ---------------------------------------------------------------- orders
def insert_order(user_id, order):
    """Save an Order object (made by the Builder) with all its lines."""
    with Database().session() as conn:
        cur = conn.execute(
            "INSERT INTO orders (user_id, status, subtotal, discount_name, discount_amount, total,"
            " created_at, updated_at) VALUES (?, 'new', ?, ?, ?, ?, ?, ?)",
            (user_id, order.subtotal, order.discount_name, order.discount_amount,
             order.total, now(), now()))
        order_id = cur.lastrowid
        for item in order.items:
            conn.execute(
                "INSERT INTO order_items (order_id, garment, qty, service, extras, description,"
                " unit_price, line_total) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (order_id, item.garment, item.qty, item.service, ",".join(item.extras),
                 item.description, item.unit_price, item.line_total))
        return order_id


def get_order(order_id):
    with Database().session() as conn:
        order = conn.execute(
            "SELECT o.*, u.username FROM orders o JOIN users u ON u.id = o.user_id WHERE o.id = ?",
            (order_id,)).fetchone()
        if order is None:
            return None
        items = conn.execute("SELECT * FROM order_items WHERE order_id = ? ORDER BY id",
                             (order_id,)).fetchall()
        return {"order": dict(order), "items": [dict(i) for i in items]}


def list_orders(user_id=None):
    sql = ("SELECT o.*, u.username, (SELECT SUM(qty) FROM order_items WHERE order_id = o.id) AS pieces "
           "FROM orders o JOIN users u ON u.id = o.user_id")
    params = ()
    if user_id is not None:
        sql += " WHERE o.user_id = ?"
        params = (user_id,)
    sql += " ORDER BY o.id DESC"
    with Database().session() as conn:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


def set_status(order_id, status):
    with Database().session() as conn:
        conn.execute("UPDATE orders SET status = ?, updated_at = ? WHERE id = ?",
                     (status, now(), order_id))


# ---------------------------------------------------------------- notifications
def add_notification(user_id, order_id, message, channel="app"):
    with Database().session() as conn:
        conn.execute(
            "INSERT INTO notifications (user_id, order_id, channel, message, created_at)"
            " VALUES (?, ?, ?, ?, ?)", (user_id, order_id, channel, message, now()))


def list_notifications(user_id):
    with Database().session() as conn:
        rows = conn.execute("SELECT * FROM notifications WHERE user_id = ? ORDER BY id DESC",
                            (user_id,)).fetchall()
        return [dict(r) for r in rows]


def unread_count(user_id):
    with Database().session() as conn:
        return conn.execute("SELECT COUNT(*) FROM notifications WHERE user_id = ? AND is_read = 0",
                            (user_id,)).fetchone()[0]


def mark_all_read(user_id):
    with Database().session() as conn:
        conn.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (user_id,))


# ---------------------------------------------------------------- statistics (data processing)
def user_stats(user_id):
    with Database().session() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS orders_count, COALESCE(SUM(total), 0) AS spent, "
            "COALESCE(SUM(discount_amount), 0) AS saved FROM orders "
            "WHERE user_id = ? AND status != 'cancelled'", (user_id,)).fetchone()
        active = conn.execute(
            "SELECT COUNT(*) FROM orders WHERE user_id = ? AND status NOT IN ('delivered', 'cancelled')",
            (user_id,)).fetchone()[0]
        favorite = conn.execute(
            "SELECT i.service, SUM(i.qty) AS pieces FROM order_items i JOIN orders o ON o.id = i.order_id "
            "WHERE o.user_id = ? AND o.status != 'cancelled' GROUP BY i.service ORDER BY pieces DESC LIMIT 1",
            (user_id,)).fetchone()
        return {"orders_count": row["orders_count"], "spent": row["spent"], "saved": row["saved"],
                "active": active, "favorite_service": favorite["service"] if favorite else None}


def admin_stats():
    with Database().session() as conn:
        by_status = {r["status"]: r["n"] for r in conn.execute(
            "SELECT status, COUNT(*) AS n FROM orders GROUP BY status").fetchall()}
        revenue = conn.execute(
            "SELECT COALESCE(SUM(total), 0) FROM orders WHERE status = 'delivered'").fetchone()[0]
        customers = conn.execute("SELECT COUNT(*) FROM users WHERE role = 'customer'").fetchone()[0]
        return {"by_status": by_status, "revenue": revenue, "customers": customers}
