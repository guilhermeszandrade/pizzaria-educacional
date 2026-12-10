from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from app.db import query_all, query_one, transaction
from app.utils import digits

public_bp = Blueprint("public", __name__)


@public_bp.get("/")
def index():
    return redirect(url_for("public.menu"))


@public_bp.get("/cardapio")
def menu():
    categories = query_all("SELECT id, name, slug FROM categories WHERE active = 1 ORDER BY sort_order, name")
    products = query_all(
        """SELECT p.id, p.name, p.description, p.base_price, p.product_type,
                  p.image_url, c.name AS category_name, c.slug AS category_slug
           FROM products p JOIN categories c ON c.id = p.category_id
           WHERE p.active = 1 AND p.is_available = 1
           ORDER BY c.sort_order, p.name"""
    )
    sizes = query_all("SELECT id, name, diameter_cm, slices FROM pizza_sizes WHERE active = 1 ORDER BY sort_order")
    crusts = query_all("SELECT id, name, additional_price FROM crusts WHERE active = 1 ORDER BY name")
    pizza_prices = query_all(
        """SELECT pp.product_id, pp.size_id, pp.price
           FROM pizza_prices pp JOIN products p ON p.id = pp.product_id
           WHERE p.active = 1 AND p.is_available = 1"""
    )
    return render_template(
        "menu.html", categories=categories, products=products, sizes=sizes,
        crusts=crusts, pizza_prices=pizza_prices,
    )


@public_bp.get("/sobre")
def about():
    return render_template("about.html")


@public_bp.post("/contato")
def contact():
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    message = request.form.get("message", "").strip()
    if len(name) < 3 or "@" not in email or len(message) < 10:
        flash("Preencha nome, e-mail e uma mensagem com pelo menos 10 caracteres.", "error")
    else:
        with transaction() as conn:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO contact_messages (name, email, message) VALUES (%s, %s, %s)",
                (name, email, message),
            )
            cur.close()
        flash("Mensagem enviada. Obrigado pelo contato!", "success")
    return redirect(url_for("public.about") + "#contato")


@public_bp.get("/api/frete")
def shipping_quote():
    neighborhood = request.args.get("bairro", "").strip()
    city = request.args.get("cidade", "").strip()
    if not neighborhood or not city:
        return jsonify({"available": False, "message": "Informe bairro e cidade."}), 400
    zone = query_one(
        """SELECT neighborhood, city, fee FROM delivery_fees
           WHERE LOWER(neighborhood) = LOWER(%s) AND LOWER(city) = LOWER(%s) AND active = 1""",
        (neighborhood, city),
    )
    if not zone:
        return jsonify({"available": False, "message": "Ainda não entregamos neste bairro."}), 404
    return jsonify({"available": True, "neighborhood": zone["neighborhood"], "fee": float(zone["fee"])})


@public_bp.get("/api/precos-pizza")
def pizza_prices():
    """Retorna preço calculado por tamanho e sabores; não aceita preço informado pelo browser."""
    flavor_ids = request.args.getlist("sabor")[:2]
    size_id = request.args.get("tamanho", type=int)
    if not flavor_ids or not size_id:
        return jsonify({"error": "Selecione tamanho e ao menos um sabor."}), 400
    try:
        ids = [int(value) for value in flavor_ids]
    except ValueError:
        return jsonify({"error": "Sabor inválido."}), 400
    if len(set(ids)) != len(ids):
        return jsonify({"error": "Escolha sabores diferentes para a pizza meio a meio."}), 400
    placeholders = ",".join(["%s"] * len(ids))
    rows = query_all(
        f"""SELECT p.id, p.name, pp.price FROM products p
            JOIN pizza_prices pp ON pp.product_id = p.id
            WHERE p.id IN ({placeholders}) AND pp.size_id = %s
              AND p.product_type = 'PIZZA' AND p.active = 1 AND p.is_available = 1""",
        tuple(ids) + (size_id,),
    )
    if len(rows) != len(set(ids)):
        return jsonify({"error": "Um dos sabores não está disponível neste tamanho."}), 400
    crust_id = request.args.get("borda", type=int)
    crust = query_one("SELECT additional_price FROM crusts WHERE id = %s AND active = 1", (crust_id,)) if crust_id else None
    if crust_id and not crust:
        return jsonify({"error": "Borda inválida."}), 400
    price = max(row["price"] for row in rows) + (crust["additional_price"] if crust else 0)
    return jsonify({"flavors": [row["name"] for row in rows], "price": float(price)})
