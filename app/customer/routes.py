from decimal import Decimal
from flask import Blueprint, abort, current_app, flash, g, jsonify, redirect, render_template, request, session, url_for
from app.db import query_all, query_one, transaction
from app.security import login_required
from app.services.orders import OrderError, create_order, summarize_cart
from app.utils import digits

customer_bp = Blueprint("customer", __name__)


def _cart():
    return session.get("cart", [])


@customer_bp.get("/api/carrinho")
def cart_summary_api():
    try:
        lines, subtotal = summarize_cart(_cart())
        return jsonify({
            "items": [{"name": line["item_name"], "quantity": line["quantity"], "total": float(line["line_total"])} for line in lines],
            "subtotal": float(subtotal),
            "cart_count": sum(int(item.get("quantity", 1)) for item in _cart()),
        })
    except (ValueError, TypeError, KeyError) as error:
        return jsonify({"items": [], "subtotal": 0, "cart_count": 0, "message": str(error) or "Revise os itens do carrinho."}), 400
    except Exception:
        current_app.logger.exception("Falha ao consultar o carrinho")
        return jsonify({"items": [], "subtotal": 0, "cart_count": 0, "message": "Não foi possível consultar o carrinho agora."}), 500


@customer_bp.post("/api/carrinho/adicionar")
def cart_add():
    payload = request.get_json(silent=True) or {}
    item = {
        "product_id": payload.get("product_id"),
        "second_product_id": payload.get("second_product_id"),
        "size_id": payload.get("size_id"),
        "crust_id": payload.get("crust_id"),
        "quantity": payload.get("quantity", 1),
    }
    candidate = _cart() + [item]
    try:
        lines, _subtotal = summarize_cart(candidate)
        session["cart"] = candidate
        session.modified = True
        return jsonify({"ok": True, "cart_count": sum(int(i["quantity"]) for i in candidate),
                        "message": f"{lines[-1]['item_name']} adicionado ao carrinho."})
    except (ValueError, TypeError, KeyError) as error:
        return jsonify({"ok": False, "message": str(error) or "Não foi possível adicionar o item."}), 400


@customer_bp.post("/api/carrinho/remover")
def cart_remove():
    payload = request.get_json(silent=True) or {}
    index = payload.get("index")
    cart = _cart()
    if not isinstance(index, int) or index < 0 or index >= len(cart):
        return jsonify({"ok": False, "message": "Item não encontrado."}), 400
    cart.pop(index)
    session["cart"] = cart
    session.modified = True
    return jsonify({"ok": True, "cart_count": sum(int(i["quantity"]) for i in cart)})


@customer_bp.get("/carrinho")
def cart_page():
    try:
        lines, subtotal = summarize_cart(_cart())
    except Exception:
        lines, subtotal = [], Decimal("0.00")
        flash("O cardápio mudou. Revise os itens do carrinho.", "error")
    return render_template("cart.html", lines=lines, subtotal=subtotal)


@customer_bp.post("/api/cupons/validar")
def validate_coupon():
    payload = request.get_json(silent=True) or {}
    code = (payload.get("code") or "").strip().upper()
    try:
        _lines, subtotal = summarize_cart(_cart())
    except (ValueError, TypeError, KeyError) as error:
        return jsonify({"ok": False, "message": str(error) or "Revise os itens do carrinho."}), 400
    except Exception:
        current_app.logger.exception("Falha ao calcular cupom")
        return jsonify({"ok": False, "message": "Não foi possível validar o cupom agora."}), 500
    coupon = query_one("SELECT * FROM coupons WHERE code = %s AND active = 1", (code,)) if code else None
    from datetime import datetime
    if not coupon:
        return jsonify({"ok": False, "message": "Cupom não encontrado ou inativo."}), 404
    now = datetime.now()
    if (coupon["starts_at"] and coupon["starts_at"] > now) or (coupon["expires_at"] and coupon["expires_at"] < now):
        return jsonify({"ok": False, "message": "Cupom fora do período de validade."}), 400
    if coupon["max_uses"] is not None and coupon["used_count"] >= coupon["max_uses"]:
        return jsonify({"ok": False, "message": "Limite de usos do cupom atingido."}), 400
    if subtotal < Decimal(str(coupon["min_order_total"])):
        return jsonify({"ok": False, "message": "O carrinho não atingiu o valor mínimo."}), 400
    value = Decimal(str(coupon["discount_value"]))
    discount = subtotal * value / Decimal("100") if coupon["discount_type"] == "PERCENT" else value
    discount = min(subtotal, discount)
    return jsonify({"ok": True, "message": "Cupom aplicado!", "discount": float(discount), "type": coupon["discount_type"]})


@customer_bp.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    cart = _cart()
    if not cart:
        flash("Adicione produtos antes de finalizar o pedido.", "error")
        return redirect(url_for("public.menu"))
    if request.method == "GET":
        lines, subtotal = summarize_cart(cart)
        addresses = query_all("SELECT * FROM addresses WHERE user_id = %s ORDER BY is_default DESC, id DESC", (g.user["id"],))
        user = query_one("SELECT name, phone FROM users WHERE id = %s", (g.user["id"],))
        return render_template("checkout.html", lines=lines, subtotal=subtotal, addresses=addresses, user=user)

    order_type = request.form.get("order_type", "DELIVERY")
    address = None
    if order_type == "DELIVERY":
        address_id = request.form.get("address_id", type=int)
        if address_id:
            address = query_one("SELECT * FROM addresses WHERE id = %s AND user_id = %s", (address_id, g.user["id"]))
        if not address:
            address = {
                "cep": digits(request.form.get("cep", "")), "street": request.form.get("street", ""),
                "number": request.form.get("number", ""), "complement": request.form.get("complement", ""),
                "neighborhood": request.form.get("neighborhood", ""), "city": request.form.get("city", ""),
                "state": request.form.get("state", ""),
            }
    user = query_one("SELECT name, phone FROM users WHERE id = %s", (g.user["id"],))
    try:
        result = create_order(
            cart=cart, user_id=g.user["id"], order_source="SITE", order_type=order_type,
            customer_name=request.form.get("customer_name") or user["name"],
            customer_phone=digits(request.form.get("customer_phone") or user["phone"]),
            address=address, coupon_code=request.form.get("coupon_code"),
            payment_method=request.form.get("payment_method", "PIX"), notes=request.form.get("notes"),
        )
        session["cart"] = []
        session.modified = True
        return redirect(url_for("customer.order_success", order_id=result["order_id"]))
    except (OrderError, ValueError, TypeError) as error:
        flash(str(error), "error")
        return redirect(url_for("customer.checkout"))


@customer_bp.get("/pedido/<int:order_id>")
@login_required
def order_success(order_id):
    order = query_one(
        "SELECT id, total, payment_method, status, order_type FROM orders WHERE id = %s AND customer_id = %s",
        (order_id, g.user["id"]),
    )
    if not order:
        abort(404)
    result = {"order_id": order["id"], "total": order["total"]}
    return render_template("order_success.html", result=result, payment_method=order["payment_method"], status=order["status"], order_type=order["order_type"])


@customer_bp.get("/perfil")
@login_required
def profile():
    user = query_one("SELECT id, name, email, cpf, phone FROM users WHERE id = %s", (g.user["id"],))
    addresses = query_all("SELECT * FROM addresses WHERE user_id = %s ORDER BY is_default DESC, id DESC", (g.user["id"],))
    orders = query_all(
        """SELECT id, order_type, status, total, created_at FROM orders
           WHERE customer_id = %s ORDER BY created_at DESC LIMIT 30""",
        (g.user["id"],),
    )
    return render_template("profile.html", user=user, addresses=addresses, orders=orders)


@customer_bp.post("/perfil/dados")
@login_required
def update_profile():
    name = request.form.get("name", "").strip()
    phone = digits(request.form.get("phone", ""))
    if len(name) < 3 or len(phone) not in (10, 11):
        flash("Revise nome e telefone.", "error")
    else:
        with transaction() as conn:
            cur = conn.cursor()
            cur.execute("UPDATE users SET name = %s, phone = %s WHERE id = %s", (name, phone, g.user["id"]))
            cur.close()
        flash("Dados atualizados.", "success")
    return redirect(url_for("customer.profile"))


@customer_bp.post("/perfil/enderecos")
@login_required
def add_address():
    data = (
        digits(request.form.get("cep", "")), request.form.get("street", "").strip(),
        request.form.get("number", "").strip(), request.form.get("complement", "").strip(),
        request.form.get("neighborhood", "").strip(), request.form.get("city", "").strip(),
        request.form.get("state", "").strip(), g.user["id"],
    )
    if len(data[0]) != 8 or not all(data[i] for i in (1, 2, 4, 5, 6)):
        flash("Preencha corretamente o endereço.", "error")
    else:
        with transaction() as conn:
            cur = conn.cursor()
            cur.execute(
                """INSERT INTO addresses (cep, street, address_number, complement, neighborhood, city, state, user_id)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""", data,
            )
            cur.close()
        flash("Endereço salvo.", "success")
    return redirect(url_for("customer.profile"))


@customer_bp.post("/perfil/enderecos/<int:address_id>/editar")
@login_required
def edit_address(address_id):
    data = (
        digits(request.form.get("cep", "")), request.form.get("street", "").strip(),
        request.form.get("number", "").strip(), request.form.get("complement", "").strip(),
        request.form.get("neighborhood", "").strip(), request.form.get("city", "").strip(),
        request.form.get("state", "").strip(), address_id, g.user["id"],
    )
    if len(data[0]) != 8 or not all(data[i] for i in (1, 2, 4, 5, 6)):
        flash("Preencha corretamente o endereço.", "error")
    else:
        with transaction() as conn:
            cur = conn.cursor()
            cur.execute(
                """UPDATE addresses SET cep=%s, street=%s, address_number=%s, complement=%s,
                   neighborhood=%s, city=%s, state=%s WHERE id=%s AND user_id=%s""", data,
            )
            updated = cur.rowcount
            cur.close()
        flash("Endereço atualizado." if updated else "Endereço não encontrado.", "success" if updated else "error")
    return redirect(url_for("customer.profile"))
