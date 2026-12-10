import re
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from app.db import query_one, transaction
from app.utils import digits, valid_cpf

auth_bp = Blueprint("auth", __name__)


def _password_is_strong(password):
    return (
        len(password) >= 10
        and re.search(r"[a-z]", password)
        and re.search(r"[A-Z]", password)
        and re.search(r"\d", password)
        and re.search(r"[^A-Za-z0-9]", password)
    )


def _destination(role):
    if role == "ADMIN":
        return url_for("admin.dashboard")
    if role == "STAFF":
        return url_for("staff.queue")
    return url_for("public.menu")


@auth_bp.route("/entrar", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = query_one(
            """SELECT u.id, u.name, u.password_hash, u.active, r.name AS role
               FROM users u JOIN roles r ON r.id = u.role_id
               WHERE u.email = %s LIMIT 1""",
            (email,),
        )
        if not user or not user["active"] or not check_password_hash(user["password_hash"], password):
            flash("E-mail ou senha inválidos.", "error")
        else:
            session.clear()
            session["user_id"] = user["id"]
            session.permanent = True
            return redirect(_destination(user["role"]))
    return render_template("auth.html", mode="login")


@auth_bp.route("/cadastro", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        cpf = digits(request.form.get("cpf", ""))
        phone = digits(request.form.get("phone", ""))
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        errors = []
        if len(name) < 3:
            errors.append("Informe seu nome completo.")
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            errors.append("Informe um e-mail válido.")
        if not valid_cpf(cpf):
            errors.append("CPF inválido.")
        if len(phone) not in (10, 11):
            errors.append("Informe um telefone com DDD.")
        if not _password_is_strong(password):
            errors.append("A senha deve ter 10 caracteres, maiúscula, minúscula, número e símbolo.")
        if password != confirm:
            errors.append("As senhas não conferem.")
        if query_one("SELECT id FROM users WHERE email = %s OR cpf = %s", (email, cpf)):
            errors.append("Já existe uma conta com este e-mail ou CPF.")

        if errors:
            for error in errors:
                flash(error, "error")
        else:
            try:
                client_role = query_one("SELECT id FROM roles WHERE name = %s", ("CLIENT",))
                with transaction() as conn:
                    cur = conn.cursor()
                    cur.execute(
                        """INSERT INTO users (role_id, name, email, cpf, phone, password_hash)
                           VALUES (%s, %s, %s, %s, %s, %s)""",
                        (client_role["id"], name, email, cpf, phone, generate_password_hash(password)),
                    )
                    new_id = cur.lastrowid
                    cur.close()
                session.clear()
                session["user_id"] = new_id
                session.permanent = True
                flash("Conta criada com sucesso. Bem-vindo(a)!", "success")
                return redirect(url_for("public.menu"))
            except Exception:
                flash("Não foi possível concluir o cadastro. Verifique se e-mail e CPF já estão em uso.", "error")
    return render_template("auth.html", mode="register")


@auth_bp.post("/sair")
def logout():
    session.clear()
    flash("Você saiu da sua conta.", "success")
    return redirect(url_for("public.menu"))
