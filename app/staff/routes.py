import json
from flask import Blueprint, flash, g, jsonify, redirect, render_template, request, url_for
from app.db import query_all, query_one, transaction
from app.security import roles_required
from app.services.orders import OrderError, create_order
from app.utils import digits

staff_bp = Blueprint("staff", __name__)

ALLOWED_TRANSITIONS = {
    "RECEIVED": {"PREPARING", "CANCELLED"},
    "PREPARING": {"OUT_FOR_DELIVERY", "COMPLETED", "CANCELLED"},
    "OUT_FOR_DELIVERY": {"COMPLETED", "CANCELLED"},
    "COMPLETED": set(),
    "CANCELLED": set(),
}


@staff_bp.get("/")
@roles_required("STAFF", "ADMIN")
def queue():
    orders = query_all(
        """SELECT o.id, o.customer_name, o.customer_phone, o.order_type, o.order_source,
                  o.status, o.total, o.created_at, o.neighborhood,
                  GROUP_CONCAT(CONCAT(oi.quantity, 'x ', oi.item_name_snapshot) SEPARATOR '; ') AS items
           FROM orders o LEFT JOIN order_items oi ON oi.order_id = o.id
           WHERE o.status NOT IN ('COMPLETED', 'CANCELLED')
           GROUP BY o.id ORDER BY o.created_at ASC"""
    )
    return render_template("staff_queue.html", orders=orders)


@staff_bp.get("/api/fila")
@roles_required("STAFF", "ADMIN")
def queue_api():
    orders = query_all(
        """SELECT o.id, o.customer_name, o.order_type, o.order_source, o.status, o.total,
                  o.created_at, GROUP_CONCAT(CONCAT(oi.quantity, 'x ', oi.item_name_snapshot) SEPARATOR '; ') AS items
           FROM orders o LEFT JOIN order_items oi ON oi.order_id = o.id
           WHERE o.status NOT IN ('COMPLETED', 'CANCELLED') GROUP BY o.id ORDER BY o.created_at ASC"""
    )
    for order in orders:
        order["total"] = float(order["total"])
        order["created_at"] = order["created_at"].isoformat(timespec="minutes")
    return jsonify({"orders": orders})


@staff_bp.post("/pedidos/<int:order_id>/status")
@roles_required("STAFF", "ADMIN")
def update_status(order_id):
    new_status = request.form.get("status", "")
    allowed = False
    with transaction() as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT id, status, order_type FROM orders WHERE id = %s FOR UPDATE", (order_id,))
        order = cur.fetchone()
        allowed = ALLOWED_TRANSITIONS.get(order["status"], set()) if order else set()
        if order and order["status"] == "PREPARING":
            allowed = {"OUT_FOR_DELIVERY", "CANCELLED"} if order["order_type"] == "DELIVERY" else {"COMPLETED", "CANCELLED"}
        if order and new_status in allowed:
            cur.execute("UPDATE orders SET status = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s", (new_status, order_id))
            cur.execute(
                "INSERT INTO order_status_history (order_id, status, changed_by, note) VALUES (%s,%s,%s,%s)",
                (order_id, new_status, g.user["id"], "Atualizado pela equipe"),
            )
            allowed = True
        cur.close()
    if not allowed:
        flash("Transição de status não permitida.", "error")
        return redirect(url_for("staff.queue"))
    flash("Status do pedido atualizado.", "success")
    return redirect(url_for("staff.queue"))


@staff_bp.route("/pdv", methods=["GET", "POST"])
@roles_required("STAFF", "ADMIN")
def pos():
    products = query_all(
        "SELECT id, name, product_type, base_price FROM products WHERE active = 1 AND is_available = 1 ORDER BY name"
    )
    sizes = query_all("SELECT id, name FROM pizza_sizes WHERE active = 1 ORDER BY sort_order")
    crusts = query_all("SELECT id, name FROM crusts WHERE active = 1 ORDER BY name")
    if request.method == "POST":
        try:
            raw_items = json.loads(request.form.get("items_json", "[]"))
            if not isinstance(raw_items, list) or not raw_items or len(raw_items) > 30:
                raise OrderError("Adicione de 1 a 30 itens ao pedido.")
            cart = []
            for raw in raw_items:
                if not isinstance(raw, dict):
                    raise OrderError("Um item do pedido está inválido.")
                product_id = int(raw.get("product_id", 0))
                product = query_one("SELECT product_type FROM products WHERE id = %s", (product_id,))
                if not product:
                    raise OrderError("Produto não encontrado.")
                is_pizza = product["product_type"] == "PIZZA"
                cart.append({
                    "product_id": product_id,
                    "quantity": int(raw.get("quantity", 1)),
                    "size_id": int(raw["size_id"]) if is_pizza and raw.get("size_id") else None,
                    "second_product_id": int(raw["second_product_id"]) if is_pizza and raw.get("second_product_id") else None,
                    "crust_id": int(raw["crust_id"]) if is_pizza and raw.get("crust_id") else None,
                })
            order_type = request.form.get("order_type", "PICKUP")
            address = None
            if order_type == "DELIVERY":
                address = {
                    "cep": digits(request.form.get("cep", "")), "street": request.form.get("street", ""),
                    "number": request.form.get("number", ""), "complement": request.form.get("complement", ""),
                    "neighborhood": request.form.get("neighborhood", ""), "city": request.form.get("city", ""),
                    "state": request.form.get("state", ""),
                }
            result = create_order(
                cart=cart, user_id=None, employee_id=g.user["id"], order_source="POS", order_type=order_type,
                customer_name=request.form.get("customer_name", "Cliente balcão").strip() or "Cliente balcão",
                customer_phone=digits(request.form.get("customer_phone", "")), address=address,
                payment_method=request.form.get("payment_method", "CASH"), notes=request.form.get("notes"),
            )
            flash(f"Pedido #{result['order_id']} registrado. Total: R$ {result['total']:.2f}", "success")
            return redirect(url_for("staff.queue"))
        except (OrderError, ValueError, TypeError, json.JSONDecodeError) as error:
            flash(str(error) or "Revise os itens do pedido.", "error")
    return render_template("pos.html", products=products, sizes=sizes, crusts=crusts)
