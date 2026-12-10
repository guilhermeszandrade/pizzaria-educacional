from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime
from app.db import transaction

MONEY = Decimal("0.01")


class OrderError(ValueError):
    pass


def _cursor_one(cur, sql, params=()):
    cur.execute(sql, params)
    return cur.fetchone()


def _price_item(cur, item):
    product_id = int(item.get("product_id", 0))
    quantity = int(item.get("quantity", 1))
    if quantity < 1 or quantity > 30:
        raise OrderError("Quantidade fora do limite permitido.")
    product = _cursor_one(
        cur,
        """SELECT id, name, product_type, base_price FROM products
           WHERE id = %s AND active = 1 AND is_available = 1""",
        (product_id,),
    )
    if not product:
        raise OrderError("Um produto do carrinho não está mais disponível.")

    second_id = item.get("second_product_id")
    size_id = item.get("size_id")
    crust_id = item.get("crust_id")
    flavor_names = [product["name"]]
    unit_price = Decimal(str(product["base_price"]))

    if product["product_type"] == "PIZZA":
        if not size_id:
            raise OrderError("Selecione o tamanho da pizza.")
        size = _cursor_one(cur, "SELECT id FROM pizza_sizes WHERE id = %s AND active = 1", (int(size_id),))
        if not size:
            raise OrderError("Tamanho de pizza inválido.")
        cur.execute(
            "SELECT price FROM pizza_prices WHERE product_id = %s AND size_id = %s",
            (product_id, int(size_id)),
        )
        first_price_row = cur.fetchone()
        if not first_price_row:
            raise OrderError("Este sabor não possui preço para o tamanho escolhido.")
        prices = [Decimal(str(first_price_row["price"]))]
        if second_id:
            second = _cursor_one(
                cur,
                """SELECT p.id, p.name, pp.price FROM products p
                   JOIN pizza_prices pp ON pp.product_id = p.id
                   WHERE p.id = %s AND pp.size_id = %s AND p.product_type = 'PIZZA'
                     AND p.active = 1 AND p.is_available = 1""",
                (int(second_id), int(size_id)),
            )
            if not second or int(second_id) == product_id:
                raise OrderError("Escolha um segundo sabor válido e diferente do primeiro.")
            flavor_names.append(second["name"])
            prices.append(Decimal(str(second["price"])))
        unit_price = max(prices)
        if crust_id:
            crust = _cursor_one(cur, "SELECT name, additional_price FROM crusts WHERE id = %s AND active = 1", (int(crust_id),))
            if not crust:
                raise OrderError("Borda inválida.")
            unit_price += Decimal(str(crust["additional_price"]))
            crust_name = crust["name"]
        else:
            crust_name = "Tradicional"
        size_name = _cursor_one(cur, "SELECT name FROM pizza_sizes WHERE id = %s", (int(size_id),))["name"]
        item_name = f"Pizza {size_name} — " + " / ".join(flavor_names) + f" — borda {crust_name}"
    else:
        if second_id or size_id or crust_id:
            raise OrderError("Itens que não são pizza não aceitam tamanho, sabores ou borda.")
        item_name = product["name"]

    unit_price = unit_price.quantize(MONEY, rounding=ROUND_HALF_UP)
    return {
        "product_id": product_id,
        "second_product_id": int(second_id) if second_id else None,
        "size_id": int(size_id) if size_id else None,
        "crust_id": int(crust_id) if crust_id else None,
        "item_name": item_name,
        "unit_price": unit_price,
        "quantity": quantity,
        "line_total": (unit_price * quantity).quantize(MONEY),
    }


def summarize_cart(cart):
    """Recalcula o carrinho no banco; valores enviados pelo cliente são ignorados."""
    from app.db import _pool
    from flask import current_app
    conn = _pool().get_connection()
    cur = conn.cursor(dictionary=True)
    try:
        lines = [_price_item(cur, item) for item in cart]
        subtotal = sum((line["line_total"] for line in lines), Decimal("0.00"))
        return lines, subtotal
    finally:
        cur.close()
        conn.close()


def create_order(*, cart, user_id=None, employee_id=None, order_source="SITE", order_type="DELIVERY",
                 customer_name, customer_phone, address=None, coupon_code=None, payment_method="PIX", notes=None):
    if not cart:
        raise OrderError("O carrinho está vazio.")
    if order_source not in ("SITE", "POS"):
        raise OrderError("Origem de pedido inválida.")
    if order_type not in ("DELIVERY", "PICKUP"):
        raise OrderError("Tipo de pedido inválido.")
    if payment_method not in ("PIX", "CARD", "CASH"):
        raise OrderError("Forma de pagamento inválida.")

    with transaction() as conn:
        cur = conn.cursor(dictionary=True)
        lines = [_price_item(cur, item) for item in cart]
        subtotal = sum((line["line_total"] for line in lines), Decimal("0.00"))
        delivery_fee = Decimal("0.00")
        normalized_address = None

        if order_type == "DELIVERY":
            if not address:
                raise OrderError("Informe o endereço de entrega.")
            neighborhood = address.get("neighborhood", "").strip()
            city = address.get("city", "").strip()
            zone = _cursor_one(
                cur,
                """SELECT fee FROM delivery_fees WHERE LOWER(neighborhood) = LOWER(%s)
                   AND LOWER(city) = LOWER(%s) AND active = 1 FOR UPDATE""",
                (neighborhood, city),
            )
            if not zone:
                raise OrderError("Não há entrega cadastrada para este bairro e cidade.")
            delivery_fee = Decimal(str(zone["fee"]))
            normalized_address = {
                "cep": address.get("cep", ""), "street": address.get("street", "").strip(),
                "number": (address.get("number") or address.get("address_number") or "").strip(), "complement": address.get("complement", "").strip(),
                "neighborhood": neighborhood, "city": city, "state": address.get("state", "").strip(),
            }
            if not all(normalized_address[key] for key in ("cep", "street", "number", "neighborhood", "city", "state")):
                raise OrderError("Complete os campos obrigatórios do endereço.")

        discount = Decimal("0.00")
        coupon = None
        code = (coupon_code or "").strip().upper()
        if code:
            coupon = _cursor_one(cur, "SELECT * FROM coupons WHERE code = %s AND active = 1 FOR UPDATE", (code,))
            now = datetime.now()
            if not coupon:
                raise OrderError("Cupom inválido ou inativo.")
            if coupon["starts_at"] and coupon["starts_at"] > now:
                raise OrderError("Este cupom ainda não começou.")
            if coupon["expires_at"] and coupon["expires_at"] < now:
                raise OrderError("Este cupom expirou.")
            if coupon["max_uses"] is not None and coupon["used_count"] >= coupon["max_uses"]:
                raise OrderError("Este cupom atingiu o limite de usos.")
            if subtotal < Decimal(str(coupon["min_order_total"])):
                raise OrderError("O pedido não atingiu o valor mínimo do cupom.")
            discount_value = Decimal(str(coupon["discount_value"]))
            discount = subtotal * discount_value / Decimal("100") if coupon["discount_type"] == "PERCENT" else discount_value
            discount = min(discount, subtotal).quantize(MONEY, rounding=ROUND_HALF_UP)

        total = (subtotal + delivery_fee - discount).quantize(MONEY, rounding=ROUND_HALF_UP)
        cur.execute(
            """INSERT INTO orders
               (customer_id, employee_id, order_source, order_type, customer_name, customer_phone,
                cep, street, address_number, complement, neighborhood, city, state,
                subtotal, delivery_fee, discount, total, coupon_id, payment_method, payment_status,
                status, notes)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'DEMO','RECEIVED',%s)""",
            (
                user_id, employee_id, order_source, order_type, customer_name.strip(), customer_phone,
                normalized_address["cep"] if normalized_address else None,
                normalized_address["street"] if normalized_address else None,
                normalized_address["number"] if normalized_address else None,
                normalized_address["complement"] if normalized_address else None,
                normalized_address["neighborhood"] if normalized_address else None,
                normalized_address["city"] if normalized_address else None,
                normalized_address["state"] if normalized_address else None,
                subtotal, delivery_fee, discount, total, coupon["id"] if coupon else None,
                payment_method, (notes or "").strip() or None,
            ),
        )
        order_id = cur.lastrowid
        for line in lines:
            cur.execute(
                """INSERT INTO order_items
                   (order_id, product_id, second_product_id, size_id, crust_id, item_name_snapshot,
                    unit_price, quantity, line_total)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (order_id, line["product_id"], line["second_product_id"], line["size_id"], line["crust_id"],
                 line["item_name"], line["unit_price"], line["quantity"], line["line_total"]),
            )
        cur.execute(
            "INSERT INTO order_status_history (order_id, status, changed_by, note) VALUES (%s,'RECEIVED',%s,'Pedido criado')",
            (order_id, employee_id or user_id),
        )
        if coupon:
            cur.execute("UPDATE coupons SET used_count = used_count + 1 WHERE id = %s", (coupon["id"],))
            cur.execute("INSERT INTO coupon_redemptions (coupon_id, order_id, user_id) VALUES (%s,%s,%s)",
                        (coupon["id"], order_id, user_id))
        cur.close()
    return {"order_id": order_id, "subtotal": subtotal, "delivery_fee": delivery_fee, "discount": discount, "total": total}
