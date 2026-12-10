from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from app.db import query_all, query_one, transaction
from app.security import roles_required

admin_bp = Blueprint("admin", __name__)


@admin_bp.get("/")
@roles_required("ADMIN")
def dashboard():
    return render_template("admin_dashboard.html")


def _date_range():
    end = request.args.get("end") or date.today().isoformat()
    start = request.args.get("start") or (date.today() - timedelta(days=90)).isoformat()
    try:
        start_date, end_date = date.fromisoformat(start), date.fromisoformat(end)
        if start_date > end_date:
            raise ValueError
    except ValueError:
        return None, None
    return start_date, end_date


@admin_bp.get("/api/analytics")
@roles_required("ADMIN")
def analytics():
    start, end = _date_range()
    if not start:
        return jsonify({"error": "Período inválido."}), 400
    params = (start, end + timedelta(days=1))
    monthly = query_all(
        """SELECT DATE_FORMAT(created_at, '%Y-%m') AS month, SUM(total) AS revenue, COUNT(*) AS orders
           FROM orders WHERE created_at >= %s AND created_at < %s AND status <> 'CANCELLED'
           GROUP BY DATE_FORMAT(created_at, '%Y-%m') ORDER BY month""", params,
    )
    channel = query_all(
        """SELECT order_source AS source, COUNT(*) AS orders, COALESCE(SUM(total),0) AS revenue
           FROM orders WHERE created_at >= %s AND created_at < %s AND status <> 'CANCELLED'
           GROUP BY order_source""", params,
    )
    kpis = query_one(
        """SELECT COUNT(*) AS orders, COALESCE(SUM(total),0) AS revenue,
                  COALESCE(AVG(total),0) AS average_ticket
           FROM orders WHERE created_at >= %s AND created_at < %s AND status <> 'CANCELLED'""", params,
    )
    flavors = query_all(
        """SELECT flavor_name, SUM(quantity) AS sold FROM (
             SELECT p.name AS flavor_name,
                    SUM(oi.quantity * CASE WHEN oi.second_product_id IS NULL THEN 1 ELSE 0.5 END) AS quantity
             FROM order_items oi JOIN orders o ON o.id = oi.order_id
             JOIN products p ON p.id = oi.product_id
             WHERE o.created_at >= %s AND o.created_at < %s AND o.status <> 'CANCELLED'
             GROUP BY p.id, p.name
             UNION ALL
             SELECT p2.name AS flavor_name, SUM(oi.quantity * 0.5) AS quantity
             FROM order_items oi JOIN orders o ON o.id = oi.order_id
             JOIN products p2 ON p2.id = oi.second_product_id
             WHERE oi.second_product_id IS NOT NULL AND o.created_at >= %s AND o.created_at < %s
               AND o.status <> 'CANCELLED'
             GROUP BY p2.id, p2.name
           ) ranked GROUP BY flavor_name ORDER BY sold DESC LIMIT 8""",
        (start, end + timedelta(days=1), start, end + timedelta(days=1)),
    )
    employees = query_all(
        """SELECT u.name, COUNT(o.id) AS orders, COALESCE(SUM(o.total),0) AS revenue
           FROM orders o JOIN users u ON u.id = o.employee_id
           WHERE o.created_at >= %s AND o.created_at < %s AND o.order_source = 'POS'
             AND o.status <> 'CANCELLED'
           GROUP BY u.id, u.name ORDER BY orders DESC, revenue DESC LIMIT 8""", params,
    )
    quarter = query_all(
        """SELECT CONCAT(YEAR(created_at), '-T', QUARTER(created_at)) AS quarter,
                  SUM(total) AS revenue, COUNT(*) AS orders
           FROM orders WHERE created_at >= %s AND created_at < %s AND status <> 'CANCELLED'
           GROUP BY YEAR(created_at), QUARTER(created_at) ORDER BY YEAR(created_at), QUARTER(created_at)""",
        params,
    )
    def serialize(rows, keys):
        result = []
        for row in rows:
            result.append({key: (float(row[key]) if isinstance(row.get(key), Decimal) else row.get(key)) for key in keys})
        return result
    return jsonify({
        "kpis": {"orders": int(kpis["orders"]), "revenue": float(kpis["revenue"]), "average_ticket": float(kpis["average_ticket"])},
        "monthly": serialize(monthly, ("month", "revenue", "orders")),
        "channel": serialize(channel, ("source", "orders", "revenue")),
        "flavors": serialize(flavors, ("flavor_name", "sold")),
        "employees": serialize(employees, ("name", "orders", "revenue")),
        "quarter": serialize(quarter, ("quarter", "revenue", "orders")),
    })


@admin_bp.get("/produtos")
@roles_required("ADMIN")
def products():
    rows = query_all(
        """SELECT p.*, c.name AS category_name FROM products p
           JOIN categories c ON c.id = p.category_id ORDER BY p.created_at DESC"""
    )
    categories = query_all("SELECT id, name FROM categories WHERE active = 1 ORDER BY sort_order")
    sizes = query_all("SELECT id, name FROM pizza_sizes WHERE active = 1 ORDER BY sort_order")
    product_prices = query_all("SELECT product_id, size_id, price FROM pizza_prices")
    return render_template("admin_products.html", products=rows, categories=categories, sizes=sizes, product_prices=product_prices)


@admin_bp.post("/produtos")
@roles_required("ADMIN")
def create_product():
    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()
    product_type = request.form.get("product_type", "")
    category_id = request.form.get("category_id", type=int)
    try:
        base_price = Decimal(request.form.get("base_price", "0")).quantize(Decimal("0.01"))
        if not name or base_price < 0 or product_type not in ("PIZZA", "DRINK", "DESSERT", "EXTRA") or not category_id:
            raise ValueError
        pizza_price_values = {}
        if product_type == "PIZZA":
            for size in query_all("SELECT id FROM pizza_sizes WHERE active = 1"):
                raw = request.form.get(f"price_{size['id']}", "").strip()
                if raw:
                    size_price = Decimal(raw).quantize(Decimal("0.01"))
                    if size_price < 0:
                        raise ValueError
                    pizza_price_values[size["id"]] = size_price
            if not pizza_price_values:
                raise ValueError
        with transaction() as conn:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO products (category_id, name, description, product_type, base_price) VALUES (%s,%s,%s,%s,%s)",
                (category_id, name, description, product_type, base_price),
            )
            product_id = cur.lastrowid
            for size_id, size_price in pizza_price_values.items():
                cur.execute("INSERT INTO pizza_prices (product_id, size_id, price) VALUES (%s,%s,%s)",
                            (product_id, size_id, size_price))
            cur.close()
        flash("Produto cadastrado.", "success")
    except (ValueError, InvalidOperation):
        flash("Revise os dados e os preços informados.", "error")
    return redirect(url_for("admin.products"))


@admin_bp.post("/produtos/<int:product_id>/disponibilidade")
@roles_required("ADMIN")
def toggle_product(product_id):
    product = query_one("SELECT id, is_available FROM products WHERE id = %s", (product_id,))
    if product:
        with transaction() as conn:
            cur = conn.cursor()
            cur.execute("UPDATE products SET is_available = %s WHERE id = %s", (not product["is_available"], product_id))
            cur.close()
        flash("Disponibilidade atualizada.", "success")
    return redirect(url_for("admin.products"))


@admin_bp.post("/produtos/<int:product_id>/editar")
@roles_required("ADMIN")
def edit_product(product_id):
    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()
    try:
        price = Decimal(request.form.get("base_price", "0")).quantize(Decimal("0.01"))
        if not name or price < 0:
            raise ValueError
        product = query_one("SELECT product_type FROM products WHERE id = %s", (product_id,))
        if not product:
            raise ValueError
        with transaction() as conn:
            cur = conn.cursor()
            cur.execute("UPDATE products SET name = %s, description = %s, base_price = %s WHERE id = %s",
                        (name, description, price, product_id))
            if product["product_type"] == "PIZZA":
                cur.execute("SELECT id FROM pizza_sizes WHERE active = 1")
                for (size_id,) in cur.fetchall():
                    raw = request.form.get(f"price_{size_id}", "").strip()
                    if raw:
                        size_price = Decimal(raw).quantize(Decimal("0.01"))
                        if size_price < 0:
                            raise ValueError
                        cur.execute("INSERT INTO pizza_prices (product_id, size_id, price) VALUES (%s,%s,%s) ON DUPLICATE KEY UPDATE price = VALUES(price)",
                                    (product_id, size_id, size_price))
            cur.close()
        flash("Produto atualizado.", "success")
    except (ValueError, InvalidOperation):
        flash("Dados inválidos.", "error")
    return redirect(url_for("admin.products"))


@admin_bp.get("/cupons")
@roles_required("ADMIN")
def coupons():
    rows = query_all("SELECT * FROM coupons ORDER BY created_at DESC")
    return render_template("admin_coupons.html", coupons=rows)


@admin_bp.post("/cupons")
@roles_required("ADMIN")
def create_coupon():
    code = request.form.get("code", "").strip().upper()
    kind = request.form.get("discount_type", "")
    try:
        value = Decimal(request.form.get("discount_value", "0")).quantize(Decimal("0.01"))
        minimum = Decimal(request.form.get("min_order_total", "0")).quantize(Decimal("0.01"))
        max_uses_raw = request.form.get("max_uses", "").strip()
        max_uses = int(max_uses_raw) if max_uses_raw else None
        starts_raw = request.form.get("starts_at", "").strip()
        expires_raw = request.form.get("expires_at", "").strip()
        starts_at = datetime.fromisoformat(starts_raw) if starts_raw else None
        expires_at = datetime.fromisoformat(expires_raw) if expires_raw else None
        if not code or kind not in ("PERCENT", "FIXED") or value <= 0 or minimum < 0:
            raise ValueError
        if kind == "PERCENT" and value > 100:
            raise ValueError
        if max_uses is not None and max_uses < 1:
            raise ValueError
        if starts_at and expires_at and starts_at > expires_at:
            raise ValueError
        with transaction() as conn:
            cur = conn.cursor()
            cur.execute(
                """INSERT INTO coupons (code, discount_type, discount_value, min_order_total, max_uses, starts_at, expires_at)
                   VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                (code, kind, value, minimum, max_uses, starts_at, expires_at),
            )
            cur.close()
        flash("Cupom criado.", "success")
    except Exception:
        flash("Não foi possível criar o cupom. Confira o código, os valores e a validade; o código deve ser único.", "error")
    return redirect(url_for("admin.coupons"))


@admin_bp.post("/cupons/<int:coupon_id>/ativar")
@roles_required("ADMIN")
def toggle_coupon(coupon_id):
    coupon = query_one("SELECT active FROM coupons WHERE id = %s", (coupon_id,))
    if coupon:
        with transaction() as conn:
            cur = conn.cursor()
            cur.execute("UPDATE coupons SET active = %s WHERE id = %s", (not coupon["active"], coupon_id))
            cur.close()
    return redirect(url_for("admin.coupons"))
