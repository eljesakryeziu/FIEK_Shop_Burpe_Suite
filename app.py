"""
FIEK Shop - aplikacion ueb testues per Projektin 2 (Siguria ne Internet, FIEK).

Aplikacioni eshte gjeneruar me AI agent (Claude) sipas promptave ne PROMPTS.md.
Ai permban me qellim cenueshmeri (shih VULNERABILITIES.md) dhe ka dy menyra pune:

    python app.py                 -> menyra e CENUESHME   (http://127.0.0.1:5000)
    python app.py --secure        -> menyra e RREGULLUAR  (http://127.0.0.1:5001)
    python app.py --reset         -> rikrijon bazen e te dhenave me te dhenat fillestare

Cdo rregullim eshte i shenuar ne kod me "V<nr>" dhe me kushtin `if SECURE:`
qe e njejta kerkese te dergohet ne Repeater para dhe pas rregullimit.

MOS E VENDOSNI KETE APLIKACION NE INTERNET. Perdoret vetem lokalisht, ne laborator.
"""

import base64
import json
import os
import re
import secrets
import sqlite3
import sys
import time
import traceback
import uuid

from flask import (
    Flask,
    Response,
    abort,
    g,
    jsonify,
    make_response,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from jinja2 import DictLoader
from markupsafe import Markup
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.serving import WSGIRequestHandler
from werkzeug.utils import secure_filename

SECURE = "--secure" in sys.argv or os.environ.get("FIEKSHOP_SECURE") == "1"
PORT = int(os.environ.get("FIEKSHOP_PORT", 5001 if SECURE else 5000))
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "fiekshop_secure.db" if SECURE else "fiekshop.db")
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads_secure" if SECURE else "uploads")
MAIL_LOG = os.path.join(BASE_DIR, "mail.log")
os.makedirs(UPLOAD_DIR, exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024

# ---------------------------------------------------------------- databaza
SCHEMA = """
CREATE TABLE users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'customer',
  full_name TEXT, email TEXT, phone TEXT,
  avatar TEXT,
  store_credit REAL NOT NULL DEFAULT 0
);
CREATE TABLE sessions(
  sid TEXT PRIMARY KEY, user_id INTEGER, csrf TEXT,
  created INTEGER, active INTEGER DEFAULT 1
);
CREATE TABLE products(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, category TEXT,
  price REAL, stock INTEGER, hidden INTEGER DEFAULT 0, description TEXT
);
CREATE TABLE cart_items(
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, product_id INTEGER,
  qty INTEGER, unit_price REAL
);
CREATE TABLE coupons(code TEXT PRIMARY KEY, percent INTEGER, single_use INTEGER);
CREATE TABLE cart_coupons(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, code TEXT);
CREATE TABLE coupon_uses(user_id INTEGER, code TEXT, order_id INTEGER);
CREATE TABLE orders(
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, subtotal REAL,
  discount REAL, total REAL, address TEXT, phone TEXT, status TEXT, created TEXT
);
CREATE TABLE order_items(order_id INTEGER, product_id INTEGER, name TEXT, qty INTEGER, unit_price REAL);
CREATE TABLE reset_tokens(token TEXT PRIMARY KEY, user_id INTEGER, created INTEGER, used INTEGER DEFAULT 0);
"""


def seed(db):
    db.executescript(SCHEMA)
    users = [
        (
            "admin",
            "Admin!2026",
            "admin",
            "Administratori i Dyqanit",
            "admin@fiekshop.test",
            "+383 44 000 000",
        ),
        (
            "arta",
            "Arta!2026",
            "customer",
            "Arta Testuese",
            "arta@fiekshop.test",
            "+383 44 111 111",
        ),
        (
            "besa",
            "Besa!2026",
            "customer",
            "Besa Testuese",
            "besa@fiekshop.test",
            "+383 44 222 222",
        ),
    ]
    for u, p, r, n, e, ph in users:
        db.execute(
            "INSERT INTO users(username,password_hash,role,full_name,email,phone) VALUES(?,?,?,?,?,?)",
            (u, generate_password_hash(p), r, n, e, ph),
        )
    products = [
        (
            "Laptop Lenovo ThinkPad E14",
            "Elektronike",
            749.00,
            12,
            0,
            "Laptop 14 inç, 16 GB RAM.",
        ),
        ("Maus pa tel Logitech M185", "Elektronike", 15.50, 80, 0, "Maus USB pa tel."),
        ("Libër: Rrjetat Kompjuterike", "Libra", 32.00, 40, 0, "Libër universitar."),
        (
            "Libër: Bazat e Kriptografisë",
            "Libra",
            28.00,
            35,
            0,
            "Hyrje në kriptografi.",
        ),
        ("Kufje Sony WH-CH520", "Elektronike", 59.90, 25, 0, "Kufje Bluetooth."),
        ("USB 64 GB SanDisk", "Aksesorë", 9.99, 150, 0, "Memorie USB 3.0."),
        (
            "Prototip i brendshëm X1 (mos e publiko)",
            "I fshehur",
            1999.00,
            1,
            1,
            "Produkt i fshehur, vetëm për staf.",
        ),
    ]
    db.executemany(
        "INSERT INTO products(name,category,price,stock,hidden,description) VALUES(?,?,?,?,?,?)",
        products,
    )
    db.execute("INSERT INTO coupons VALUES('WELCOME10',10,1)")
    db.execute("INSERT INTO coupons VALUES('FIEK5',5,1)")
    # porositë fillojnë nga 1001; porosia 1001 i takon Besës (objekti që testohet për IDOR)
    db.execute("INSERT INTO sqlite_sequence(name,seq) VALUES('orders',1000)")
    db.execute(
        "INSERT INTO orders(user_id,subtotal,discount,total,address,phone,status,created) "
        "VALUES(3,64.00,0,64.00,'Rr. Testuese 12, Prishtinë (adresë fiktive)','+383 44 222 222','E dërguar','2026-12-01 10:15')"
    )
    db.execute(
        "INSERT INTO order_items VALUES(1001,3,'Libër: Rrjetat Kompjuterike',2,32.00)"
    )
    db.execute(
        "INSERT INTO orders(user_id,subtotal,discount,total,address,phone,status,created) "
        "VALUES(2,9.99,0,9.99,'Rr. Testuese 5, Prishtinë (adresë fiktive)','+383 44 111 111','E dërguar','2026-12-02 11:00')"
    )
    db.execute("INSERT INTO order_items VALUES(1002,6,'USB 64 GB SanDisk',1,9.99)")
    db.commit()


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(reset=False):
    if reset and os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    if not os.path.exists(DB_PATH):
        db = sqlite3.connect(DB_PATH)
        seed(db)
        db.close()


# ---------------------------------------------------------------- sesioni
def new_session(user_id=None):
    sid = secrets.token_hex(16)
    get_db().execute(
        "INSERT INTO sessions(sid,user_id,csrf,created,active) VALUES(?,?,?,?,1)",
        (sid, user_id, secrets.token_hex(16), int(time.time())),
    )
    get_db().commit()
    return sid


def set_sid_cookie(resp, sid):
    if SECURE:
        # V10 - rregullim: HttpOnly + SameSite; Secure kur aplikacioni punon mbi HTTPS
        resp.set_cookie(
            "SID",
            sid,
            httponly=True,
            samesite="Lax",
            secure=request.is_secure or os.environ.get("FIEKSHOP_HTTPS") == "1",
            path="/",
        )
    else:
        # V10 - cenueshmëri: cookie pa HttpOnly, pa Secure, pa SameSite
        resp.set_cookie("SID", sid, path="/")


@app.before_request
def load_session():
    g.user = None
    g.sid = request.cookies.get("SID")
    g.new_sid = None
    g.sess = None
    if g.sid:
        g.sess = (
            get_db()
            .execute("SELECT * FROM sessions WHERE sid=? AND active=1", (g.sid,))
            .fetchone()
        )
    if g.sess is None:
        g.sid = new_session()
        g.new_sid = g.sid
        g.sess = (
            get_db().execute("SELECT * FROM sessions WHERE sid=?", (g.sid,)).fetchone()
        )
    if g.sess["user_id"]:
        g.user = (
            get_db()
            .execute("SELECT * FROM users WHERE id=?", (g.sess["user_id"],))
            .fetchone()
        )

    # Mbrojtja CSRF (rregullim i gjetjes jashtë listës - N1)
    if SECURE and request.method == "POST":
        if request.is_json:
            origin = request.headers.get("Origin")
            if origin and origin.rstrip("/") != request.host_url.rstrip("/"):
                abort(403)
        elif request.form.get("csrf") != g.sess["csrf"]:
            abort(403)


@app.after_request
def after(resp):
    if g.get("new_sid"):
        set_sid_cookie(resp, g.new_sid)
    if SECURE:
        # V13 - rregullim: header-at e sigurisë
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        )
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "same-origin"
        resp.headers["Strict-Transport-Security"] = (
            "max-age=31536000; includeSubDomains"
        )
        resp.headers["Cache-Control"] = "no-store"
    else:
        # V14 - cenueshmëri: CORS reflekton çdo Origin dhe lejon kredencialet
        if request.path.startswith("/api/") and request.headers.get("Origin"):
            resp.headers["Access-Control-Allow-Origin"] = request.headers["Origin"]
            resp.headers["Access-Control-Allow-Credentials"] = "true"
            resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
            resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return resp


@app.context_processor
def inject():
    return {
        "user": g.get("user"),
        "SECURE": SECURE,
        "csrf": g.sess["csrf"] if g.get("sess") else "",
    }


def login_required():
    if not g.user:
        abort(redirect(url_for("login", next=request.path)))


def decode_ui_cookie():
    raw = request.cookies.get("ui", "")
    try:
        return json.loads(base64.b64decode(raw + "=" * (-len(raw) % 4)).decode())
    except Exception:
        return {}


def is_admin():
    if SECURE:
        # V2 - rregullim: roli merret nga databaza në anën e serverit
        return g.user is not None and g.user["role"] == "admin"
    # V2 - cenueshmëri: roli merret nga cookie "ui" (Base64 JSON) që e kontrollon klienti
    return g.user is not None and decode_ui_cookie().get("role") == "admin"


# ---------------------------------------------------------------- gabimet
@app.errorhandler(Exception)
def handle_error(e):
    from werkzeug.exceptions import HTTPException

    if isinstance(e, HTTPException):
        if getattr(e, "response", None) is not None:
            return e.response
        return render_template("error.html", code=e.code, msg=e.description), e.code
    if SECURE:
        # V13 - rregullim: mesazh i përgjithshëm, detajet vetëm në log të serverit
        app.logger.exception("Gabim i brendshëm")
        return (
            render_template(
                "error.html", code=500, msg="Ndodhi një gabim. Provoni përsëri."
            ),
            500,
        )
    # V13 - cenueshmëri: stack trace i plotë (teknologjia, versionet, SQL) i kthehet klientit
    tb = traceback.format_exc()
    body = (
        f"<h1>500 Internal Server Error</h1><p>Python {sys.version.split()[0]} / Flask / SQLite "
        f"{sqlite3.sqlite_version}</p><pre>{Markup.escape(tb)}</pre>"
    )
    return Response(body, status=500, mimetype="text/html")


# ---------------------------------------------------------------- faqet
@app.route("/")
def index():
    products = get_db().execute("SELECT * FROM products WHERE hidden=0").fetchall()
    return render_template("index.html", products=products)


@app.route("/product")
def product():
    raw = request.args.get("id", "")
    if SECURE:
        if not raw.isdecimal():
            abort(404)
    pid = int(
        raw
    )  # ne menyren e cenueshme ?id=abc shkakton ValueError -> stack trace (V13)
    p = (
        get_db()
        .execute("SELECT * FROM products WHERE id=? AND hidden=0", (pid,))
        .fetchone()
    )
    if not p:
        abort(404)
    return render_template("product.html", p=p)


@app.route("/search")
def search():
    q = request.args.get("q", "")
    db = get_db()
    if SECURE:
        # V8 - rregullim: query e parametrizuar
        rows = db.execute(
            "SELECT id,name,category,price FROM products WHERE hidden=0 AND name LIKE ?",
            (f"%{q}%",),
        ).fetchall()
        shown_q = q  # V7 - rregullim: Jinja e bën escape automatikisht
    else:
        # V8 - cenueshmëri: SQL injection (bashkim i stringjeve)
        sql = f"SELECT id,name,category,price FROM products WHERE hidden=0 AND name LIKE '%{q}%'"
        rows = db.execute(sql).fetchall()
        # V7 - cenueshmëri: input-i reflektohet pa escape (XSS e reflektuar)
        shown_q = Markup(q)
    return render_template("search.html", q=shown_q, rows=rows)


# ------------------------------------------------ hyrja / dalja / resetimi
FAILED = {}
DUMMY_HASH = generate_password_hash("dummy-password-for-timing")


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        if SECURE:
            # N2 - rregullim: kufizim i tentativave të dështuara (5 në 5 minuta)
            key = (request.remote_addr, username.lower())
            recent = [t for t in FAILED.get(key, []) if t > time.time() - 300]
            FAILED[key] = recent
            if len(recent) >= 5:
                return (
                    render_template(
                        "login.html",
                        error="Shumë tentativa. Provoni pas disa minutash.",
                    ),
                    429,
                )
        u = (
            get_db()
            .execute("SELECT * FROM users WHERE username=?", (username,))
            .fetchone()
        )
        if SECURE and not u:
            # N3 - rregullim: llogaritet hash-i edhe kur përdoruesi nuk ekziston (kohë e njëjtë)
            check_password_hash(DUMMY_HASH, password)
        if u and check_password_hash(u["password_hash"], password):
            db = get_db()
            if SECURE:
                # V11 - rregullim: ID-ja e sesionit rigjenerohet pas hyrjes
                db.execute("UPDATE sessions SET active=0 WHERE sid=?", (g.sid,))
                db.commit()
                sid = new_session(u["id"])
            else:
                # V11 - cenueshmëri: i njëjti SID para dhe pas hyrjes (session fixation)
                db.execute(
                    "UPDATE sessions SET user_id=? WHERE sid=?", (u["id"], g.sid)
                )
                db.commit()
                sid = g.sid
            nxt = request.args.get("next", "/")
            # lejohen vetëm shtigje lokale (parandalon open redirect, p.sh. //faqe.tjeter ose /<tab>/faqe.tjeter)
            if not re.fullmatch(r"/(?:[A-Za-z0-9_-]+/?)*", nxt):
                nxt = "/"
            resp = make_response(redirect(nxt))
            set_sid_cookie(resp, sid)
            ui = base64.b64encode(
                json.dumps(
                    {
                        "uid": u["id"],
                        "username": u["username"],
                        "role": u["role"],
                        "lang": "sq",
                    }
                ).encode()
            ).decode()
            resp.set_cookie(
                "ui", ui, path="/", httponly=SECURE, samesite="Lax" if SECURE else None
            )
            g.new_sid = None
            return resp
        if SECURE:
            FAILED.setdefault((request.remote_addr, username.lower()), []).append(
                time.time()
            )
        error = "Emri i përdoruesit ose fjalëkalimi është i gabuar."
    return render_template("login.html", error=error)


@app.route("/register", methods=["GET", "POST"])
def register():
    error = None
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        if not (3 <= len(username) <= 30 and username.isalnum()):
            error = "Përdoruesi duhet të ketë 3-30 shkronja ose numra."
        elif (
            not full_name
            or len(full_name) > 100
            or "@" not in email
            or len(email) > 100
        ):
            error = "Plotësoni emrin dhe një email të vlefshëm."
        elif len(password) < 8:
            error = "Fjalëkalimi duhet të ketë të paktën 8 karaktere."
        else:
            try:
                # roli nuk merret nga forma: çdo llogari e re është customer
                get_db().execute(
                    "INSERT INTO users(username,password_hash,role,full_name,email) VALUES(?,?,'customer',?,?)",
                    (username, generate_password_hash(password), full_name, email),
                )
                get_db().commit()
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                error = "Ky përdorues ekziston tashmë."
    return render_template("register.html", error=error)


@app.route("/logout", methods=["GET", "POST"])
def logout():
    resp = make_response(redirect(url_for("index")))
    if SECURE:
        # V12 - rregullim: sesioni çaktivizohet në server
        get_db().execute("UPDATE sessions SET active=0 WHERE sid=?", (g.sid,))
        get_db().commit()
    # V12 - cenueshmëri: vetëm cookie fshihet në shfletues; sesioni mbetet aktiv në server
    resp.delete_cookie("SID", path="/")
    resp.delete_cookie("ui", path="/")
    g.new_sid = None
    return resp


RESET_COUNTER = [int(time.time()) % 10000]


@app.route("/forgot", methods=["GET", "POST"])
def forgot():
    sent = False
    debug_token = None
    if request.method == "POST":
        u = (
            get_db()
            .execute(
                "SELECT * FROM users WHERE username=?",
                (request.form.get("username", ""),),
            )
            .fetchone()
        )
        if u:
            if SECURE:
                # V15 - rregullim: token kriptografikisht i rastësishëm (256 bit)
                token = secrets.token_urlsafe(32)
            else:
                # V15 - cenueshmëri: token i parashikueshëm (koha + numërues)
                RESET_COUNTER[0] += 1
                token = f"{int(time.time())}{RESET_COUNTER[0] % 10000:04d}"
                debug_token = (
                    token  # V15 - token rrjedh në komentin HTML (mbetje debug)
                )
            get_db().execute(
                "INSERT INTO reset_tokens(token,user_id,created) VALUES(?,?,?)",
                (token, u["id"], int(time.time())),
            )
            get_db().commit()
            with open(MAIL_LOG, "a", encoding="utf-8") as f:
                f.write(
                    f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] Për: {u['email']}  "
                    f"Linku: {request.host_url}reset?token={token}\n"
                )
        sent = True
    return render_template("forgot.html", sent=sent, debug_token=debug_token)


@app.route("/reset", methods=["GET", "POST"])
def reset():
    token = request.values.get("token", "")
    row = (
        get_db()
        .execute("SELECT * FROM reset_tokens WHERE token=? AND used=0", (token,))
        .fetchone()
    )
    if row and SECURE and row["created"] < time.time() - 900:
        row = None  # V15 - rregullim: skadim pas 15 minutash
    if not row:
        return (
            render_template(
                "error.html", code=400, msg="Token i pavlefshëm ose i skaduar."
            ),
            400,
        )
    if request.method == "POST":
        pw = request.form.get("password", "")
        if len(pw) < 8:
            return render_template(
                "reset.html",
                token=token,
                error="Fjalëkalimi duhet të ketë të paktën 8 karaktere.",
            )
        db = get_db()
        db.execute(
            "UPDATE users SET password_hash=? WHERE id=?",
            (generate_password_hash(pw), row["user_id"]),
        )
        db.execute("UPDATE reset_tokens SET used=1 WHERE token=?", (token,))
        db.execute("UPDATE sessions SET active=0 WHERE user_id=?", (row["user_id"],))
        db.commit()
        return redirect(url_for("login"))
    return render_template("reset.html", token=token, error=None)


# ---------------------------------------------------------------- shporta
def cart_state(user_id):
    db = get_db()
    items = db.execute(
        "SELECT c.id,c.qty,c.unit_price,p.name,p.id AS pid FROM cart_items c "
        "JOIN products p ON p.id=c.product_id WHERE c.user_id=?",
        (user_id,),
    ).fetchall()
    subtotal = round(sum(i["qty"] * i["unit_price"] for i in items), 2)
    codes = [
        r["code"]
        for r in db.execute("SELECT code FROM cart_coupons WHERE user_id=?", (user_id,))
    ]
    percent = 0
    for c in codes:
        row = db.execute("SELECT percent FROM coupons WHERE code=?", (c,)).fetchone()
        percent += row["percent"] if row else 0
    if SECURE:
        percent = min(percent, 100)
    discount = round(subtotal * percent / 100, 2)
    return items, subtotal, codes, discount, round(subtotal - discount, 2)


@app.route("/cart")
def cart():
    login_required()
    items, subtotal, codes, discount, total = cart_state(g.user["id"])
    return render_template(
        "cart.html",
        items=items,
        subtotal=subtotal,
        codes=codes,
        discount=discount,
        total=total,
        msg=request.args.get("msg"),
    )


@app.route("/cart/add", methods=["POST"])
def cart_add():
    login_required()
    db = get_db()
    p = db.execute(
        "SELECT * FROM products WHERE id=? AND hidden=0",
        (request.form.get("product_id", type=int),),
    ).fetchone()
    if not p:
        abort(404)
    if SECURE:
        # V4 + V5 - rregullim: çmimi nga DB, sasia 1..10 dhe brenda stokut
        qty = request.form.get("qty", type=int)
        if qty is None or qty < 1 or qty > 10 or qty > p["stock"]:
            return redirect(url_for("cart", msg="Sasi e pavlefshme (1-10)."))
        in_cart = db.execute(
            "SELECT COALESCE(SUM(qty),0) FROM cart_items WHERE user_id=? AND product_id=?",
            (g.user["id"], p["id"]),
        ).fetchone()[0]
        if in_cart + qty > p["stock"]:
            return redirect(url_for("cart", msg="Nuk ka stok të mjaftueshëm."))
        price = p["price"]
    else:
        # V5 - cenueshmëri: sasia nuk validohet (negative/zero pranohen)
        qty = int(request.form.get("qty", "1"))
        # V4 - cenueshmëri: çmimi merret nga fusha e fshehur e formës
        price = float(request.form.get("price", p["price"]))
    db.execute(
        "INSERT INTO cart_items(user_id,product_id,qty,unit_price) VALUES(?,?,?,?)",
        (g.user["id"], p["id"], qty, price),
    )
    db.commit()
    return redirect(url_for("cart"))


@app.route("/cart/remove", methods=["POST"])
def cart_remove():
    login_required()
    get_db().execute(
        "DELETE FROM cart_items WHERE id=? AND user_id=?",
        (request.form.get("item_id", type=int), g.user["id"]),
    )
    get_db().commit()
    return redirect(url_for("cart"))


@app.route("/cart/coupon", methods=["POST"])
def cart_coupon():
    login_required()
    db = get_db()
    code = request.form.get("code", "").strip().upper()
    c = db.execute("SELECT * FROM coupons WHERE code=?", (code,)).fetchone()
    if not c:
        return redirect(url_for("cart", msg="Kuponi nuk ekziston."))
    if SECURE:
        # V6 - rregullim: kuponi një herë për përdorues dhe jo dy herë në shportë
        used = db.execute(
            "SELECT 1 FROM coupon_uses WHERE user_id=? AND code=?", (g.user["id"], code)
        ).fetchone()
        in_cart = db.execute(
            "SELECT 1 FROM cart_coupons WHERE user_id=? AND code=?",
            (g.user["id"], code),
        ).fetchone()
        if used or in_cart:
            return redirect(url_for("cart", msg="Kuponi është përdorur tashmë."))
    # V6 - cenueshmëri: asnjë kontroll; i njëjti kupon shtohet sa herë të dërgohet kërkesa
    db.execute(
        "INSERT INTO cart_coupons(user_id,code) VALUES(?,?)", (g.user["id"], code)
    )
    db.commit()
    return redirect(url_for("cart", msg=f"Kuponi {code} u aplikua."))


@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    login_required()
    items, subtotal, codes, discount, total = cart_state(g.user["id"])
    if not items:
        return redirect(url_for("cart", msg="Shporta është e zbrazët."))
    if request.method == "GET":
        return render_template(
            "checkout.html", subtotal=subtotal, discount=discount, total=total
        )
    if SECURE and (total <= 0 or any(i["qty"] < 1 for i in items)):
        return redirect(url_for("cart", msg="Porosia është e pavlefshme."))
    db = get_db()
    if SECURE:
        # stoku kontrollohet edhe në çastin e porosisë (mund të jetë blerë ndërkohë nga dikush tjetër)
        short = db.execute(
            "SELECT 1 FROM cart_items c JOIN products p ON p.id=c.product_id WHERE c.user_id=? "
            "GROUP BY p.id HAVING SUM(c.qty) > p.stock",
            (g.user["id"],),
        ).fetchone()
        if short:
            return redirect(url_for("cart", msg="Nuk ka stok të mjaftueshëm."))
    cur = db.execute(
        "INSERT INTO orders(user_id,subtotal,discount,total,address,phone,status,created) "
        "VALUES(?,?,?,?,?,?,?,datetime('now','localtime'))",
        (
            g.user["id"],
            subtotal,
            discount,
            total,
            request.form.get("address", ""),
            request.form.get("phone", ""),
            "Në pritje (pagesa në dorëzim)",
        ),
    )
    oid = cur.lastrowid
    for i in items:
        db.execute(
            "INSERT INTO order_items VALUES(?,?,?,?,?)",
            (oid, i["pid"], i["name"], i["qty"], i["unit_price"]),
        )
        db.execute("UPDATE products SET stock=stock-? WHERE id=?", (i["qty"], i["pid"]))
    for c in codes:
        db.execute("INSERT INTO coupon_uses VALUES(?,?,?)", (g.user["id"], c, oid))
    db.execute("DELETE FROM cart_items WHERE user_id=?", (g.user["id"],))
    db.execute("DELETE FROM cart_coupons WHERE user_id=?", (g.user["id"],))
    db.commit()
    return redirect(url_for("order_view", oid=oid))


@app.route("/orders")
def orders():
    login_required()
    rows = (
        get_db()
        .execute(
            "SELECT * FROM orders WHERE user_id=? ORDER BY id DESC", (g.user["id"],)
        )
        .fetchall()
    )
    return render_template("orders.html", rows=rows)


@app.route("/orders/<int:oid>")
def order_view(oid):
    login_required()
    o = (
        get_db()
        .execute(
            "SELECT o.*, u.full_name, u.email FROM orders o JOIN users u ON u.id=o.user_id "
            "WHERE o.id=?",
            (oid,),
        )
        .fetchone()
    )
    if not o:
        abort(404)
    if SECURE and o["user_id"] != g.user["id"] and g.user["role"] != "admin":
        # V1 - rregullim: kontroll i pronësisë në server
        abort(404)
    # V1 - cenueshmëri: asnjë kontroll pronësie (IDOR)
    items = (
        get_db()
        .execute("SELECT * FROM order_items WHERE order_id=?", (oid,))
        .fetchall()
    )
    return render_template("order.html", o=o, items=items)


# ---------------------------------------------------------------- profili / API
@app.route("/profile")
def profile():
    login_required()
    return render_template("profile.html", msg=request.args.get("msg"))


@app.route("/api/me")
def api_me():
    if not g.user:
        return jsonify(error="unauthenticated"), 401
    u = g.user
    return jsonify(
        id=u["id"],
        username=u["username"],
        full_name=u["full_name"],
        email=u["email"],
        phone=u["phone"],
        role=u["role"],
        store_credit=u["store_credit"],
        avatar=u["avatar"],
    )


USER_COLUMNS = {"full_name", "email", "phone", "role", "store_credit", "avatar"}


@app.route("/api/profile", methods=["POST"])
def api_profile():
    if not g.user:
        return jsonify(error="unauthenticated"), 401
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="JSON i pavlefshëm"), 400
    allowed = {"full_name", "email", "phone"} if SECURE else USER_COLUMNS
    # V3 - cenueshmëri: mass assignment - çdo kolonë e njohur (edhe role, store_credit) përditësohet
    # V3 - rregullim: vetëm fushat e lejuara (allow-list)
    changed = []
    for k, v in data.items():
        if k in allowed:
            if SECURE and (not isinstance(v, str) or len(v) > 100):
                return jsonify(error=f"Vlerë e pavlefshme për {k}"), 400
            get_db().execute(f"UPDATE users SET {k}=? WHERE id=?", (v, g.user["id"]))
            changed.append(k)
    get_db().commit()
    return jsonify(status="ok", updated=changed)


ALLOWED_IMG = {
    ".png": b"\x89PNG\r\n\x1a\n",
    ".jpg": b"\xff\xd8\xff",
    ".jpeg": b"\xff\xd8\xff",
    ".gif": b"GIF8",
}


@app.route("/profile/avatar", methods=["POST"])
def avatar():
    login_required()
    f = request.files.get("avatar")
    if not f or not f.filename:
        return redirect(url_for("profile", msg="Zgjidhni një skedar."))
    if SECURE:
        # V9 - rregullim: allow-list e prapashtesave + magic bytes + emër i rastësishëm
        ext = os.path.splitext(f.filename)[1].lower()
        head = f.stream.read(8)
        f.stream.seek(0)
        if ext not in ALLOWED_IMG or not head.startswith(ALLOWED_IMG[ext]):
            return redirect(
                url_for("profile", msg="Lejohen vetëm imazhe PNG, JPG ose GIF.")
            )
        name = f"{uuid.uuid4().hex}{ext}"
    else:
        # V9 - cenueshmëri: kontrollohet vetëm Content-Type që e dërgon klienti
        if not (f.mimetype or "").startswith("image/"):
            return redirect(url_for("profile", msg="Lejohen vetëm imazhe."))
        name = secure_filename(
            f.filename
        )  # ruhet prapashtesa origjinale (.html, .svg ...)
    f.save(os.path.join(UPLOAD_DIR, name))
    get_db().execute("UPDATE users SET avatar=? WHERE id=?", (name, g.user["id"]))
    get_db().commit()
    return redirect(url_for("profile", msg="Fotoja u ngarkua."))


@app.route("/uploads/<path:name>")
def uploads(name):
    resp = send_from_directory(UPLOAD_DIR, name)
    if SECURE:
        resp.headers["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return resp


# ---------------------------------------------------------------- administrimi
@app.route("/admin")
def admin():
    login_required()
    if not is_admin():
        abort(403)
    db = get_db()
    return render_template(
        "admin.html",
        users=db.execute("SELECT id,username,role,email FROM users").fetchall(),
        orders=db.execute("SELECT * FROM orders ORDER BY id DESC").fetchall(),
        products=db.execute("SELECT * FROM products").fetchall(),
    )


@app.route("/admin/product/update", methods=["POST"])
def admin_product_update():
    login_required()
    if SECURE and g.user["role"] != "admin":
        # V2b - rregullim: kontroll i rolit për veprimin administrativ
        abort(403)
    # V2b - cenueshmëri: mjafton të jesh i kyçur (mungon kontrolli i rolit)
    price = request.form.get("price", type=float)
    stock = request.form.get("stock", type=int)
    if (
        price is None
        or stock is None
        or not 0 <= price <= 100000
        or not 0 <= stock <= 100000
    ):
        abort(400, "Çmimi ose stoku është i pavlefshëm.")
    db = get_db()
    db.execute(
        "UPDATE products SET price=?, stock=? WHERE id=?",
        (price, stock, request.form.get("product_id", type=int)),
    )
    db.commit()
    if request.headers.get("Accept", "").startswith("application/json"):
        return jsonify(status="ok")
    return redirect(url_for("admin"))


# ---------------------------------------------------------------- shabllonet
CSS = """
body{font-family:Segoe UI,Arial,sans-serif;margin:0;background:#f4f6f9;color:#222}
header{background:#1f3b63;color:#fff;padding:12px 24px;display:flex;gap:18px;align-items:center}
header a{color:#fff;text-decoration:none}header .brand{font-weight:700;font-size:20px;margin-right:auto}
.mode{font-size:12px;padding:3px 8px;border-radius:4px;background:#b23}.mode.ok{background:#2a7}
main{max-width:980px;margin:24px auto;background:#fff;padding:24px;border-radius:8px;box-shadow:0 1px 4px #0002}
table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #ddd;padding:8px;text-align:left}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}.card{border:1px solid #ddd;border-radius:6px;padding:14px}
.pimg{display:block;width:100%;aspect-ratio:4/3;object-fit:cover;border-radius:6px;margin-bottom:10px}.pimg.big{max-width:380px}
input,button{padding:7px;font-size:14px}button{background:#1f3b63;color:#fff;border:0;border-radius:4px;cursor:pointer}
.msg{background:#eef5ff;border-left:4px solid #1f3b63;padding:8px;margin-bottom:12px}.err{background:#fdecea;border-color:#b23}
"""

TEMPLATES = {
    "base.html": """<!doctype html><html lang="sq"><head><meta charset="utf-8"><title>FIEK Shop</title>
<style>"""
    + CSS
    + """</style></head><body>
<header><a class="brand" href="/">FIEK Shop</a>
<form action="/search" method="get" style="margin:0"><input name="q" placeholder="Kërko produkte"></form>
{% if user %}<a href="/cart">Shporta</a><a href="/orders">Porositë</a><a href="/profile">{{ user.username }}</a>
{% if user.role == 'admin' %}<a href="/admin">Admin</a>{% endif %}<a href="/logout">Dil</a>
{% else %}<a href="/login">Hyr</a><a href="/register">Regjistrohu</a>{% endif %}
<span class="mode {{ 'ok' if SECURE else '' }}">{{ 'RREGULLUAR' if SECURE else 'CENUESHËM' }}</span></header>
<main>{% block body %}{% endblock %}</main></body></html>""",
    "index.html": """{% extends 'base.html' %}{% block body %}<h2>Produktet</h2><div class="grid">
{% for p in products %}<div class="card"><img class="pimg" src="/static/img/{{ p.id }}.png" alt="{{ p.name }}"><b>{{ p.name }}</b><br><small>{{ p.category }}</small>
<p>{{ '%.2f'|format(p.price) }} €</p><a href="/product?id={{ p.id }}">Shiko</a></div>{% endfor %}</div>{% endblock %}""",
    "product.html": """{% extends 'base.html' %}{% block body %}<h2>{{ p.name }}</h2><img class="pimg big" src="/static/img/{{ p.id }}.png" alt="{{ p.name }}"><p>{{ p.description }}</p>
<p><b>Çmimi: {{ '%.2f'|format(p.price) }} €</b> &middot; Në stok: {{ p.stock }}</p>
{% if user %}<form method="post" action="/cart/add"><input type="hidden" name="csrf" value="{{ csrf }}">
<input type="hidden" name="product_id" value="{{ p.id }}"><input type="hidden" name="price" value="{{ p.price }}">
Sasia: <input name="qty" type="number" value="1" min="1" max="10" style="width:60px"> <button>Shto në shportë</button></form>
{% else %}<p><a href="/login">Hyni</a> për të blerë.</p>{% endif %}{% endblock %}""",
    "search.html": """{% extends 'base.html' %}{% block body %}<h2>Rezultatet për: {{ q }}</h2><table>
<tr><th>ID</th><th>Emri</th><th>Kategoria</th><th>Çmimi</th></tr>
{% for r in rows %}<tr><td>{{ r[0] }}</td><td>{{ r[1] }}</td><td>{{ r[2] }}</td><td>{{ r[3] }}</td></tr>{% endfor %}
</table>{% endblock %}""",
    "login.html": """{% extends 'base.html' %}{% block body %}<h2>Hyrja</h2>
{% if error %}<div class="msg err">{{ error }}</div>{% endif %}
<form method="post"><input type="hidden" name="csrf" value="{{ csrf }}">
<p><input name="username" placeholder="Përdoruesi"></p><p><input name="password" type="password" placeholder="Fjalëkalimi"></p>
<button>Hyr</button> &nbsp; <a href="/forgot">Keni harruar fjalëkalimin?</a></form>{% endblock %}""",
    "register.html": """{% extends 'base.html' %}{% block body %}<h2>Regjistrohu</h2>
{% if error %}<div class="msg err">{{ error }}</div>{% endif %}
<form method="post"><input type="hidden" name="csrf" value="{{ csrf }}">
<p><input name="username" placeholder="Përdoruesi"></p><p><input name="full_name" placeholder="Emri dhe mbiemri"></p>
<p><input name="email" type="email" placeholder="Email"></p><p><input name="password" type="password" placeholder="Fjalëkalimi (min. 8)"></p>
<button>Regjistrohu</button> &nbsp; <a href="/login">Keni llogari? Hyni</a></form>{% endblock %}""",
    "forgot.html": """{% extends 'base.html' %}{% block body %}<h2>Rivendosja e fjalëkalimit</h2>
{% if sent %}<div class="msg">Nëse llogaria ekziston, linku i rivendosjes u dërgua në email.</div>
{% if debug_token %}<!-- debug: reset_token={{ debug_token }} -->{% endif %}{% endif %}
<form method="post"><input type="hidden" name="csrf" value="{{ csrf }}"><input name="username" placeholder="Përdoruesi">
<button>Dërgo linkun</button></form>{% endblock %}""",
    "reset.html": """{% extends 'base.html' %}{% block body %}<h2>Fjalëkalimi i ri</h2>
{% if error %}<div class="msg err">{{ error }}</div>{% endif %}
<form method="post"><input type="hidden" name="csrf" value="{{ csrf }}"><input type="hidden" name="token" value="{{ token }}">
<input name="password" type="password" placeholder="Fjalëkalimi i ri"> <button>Ruaj</button></form>{% endblock %}""",
    "cart.html": """{% extends 'base.html' %}{% block body %}<h2>Shporta</h2>
{% if msg %}<div class="msg">{{ msg }}</div>{% endif %}<table>
<tr><th>Produkti</th><th>Sasia</th><th>Çmimi njësi</th><th>Shuma</th><th></th></tr>
{% for i in items %}<tr><td>{{ i.name }}</td><td>{{ i.qty }}</td><td>{{ '%.2f'|format(i.unit_price) }} €</td>
<td>{{ '%.2f'|format(i.qty*i.unit_price) }} €</td><td><form method="post" action="/cart/remove" style="margin:0">
<input type="hidden" name="csrf" value="{{ csrf }}"><input type="hidden" name="item_id" value="{{ i.id }}"><button>Hiq</button></form></td></tr>{% endfor %}
</table><p>Nëntotali: <b id="subtotal">{{ '%.2f'|format(subtotal) }} €</b><br>
Kuponët: {{ codes|join(', ') or '-' }}<br>Zbritja: <b id="discount">{{ '%.2f'|format(discount) }} €</b><br>
Totali: <b id="total">{{ '%.2f'|format(total) }} €</b></p>
<form method="post" action="/cart/coupon"><input type="hidden" name="csrf" value="{{ csrf }}">
<input name="code" placeholder="Kodi i kuponit"> <button>Apliko</button></form>
<p><a href="/checkout">Vazhdo te porosia &rarr;</a></p>{% endblock %}""",
    "checkout.html": """{% extends 'base.html' %}{% block body %}<h2>Përfundo porosinë</h2>
<p>Nëntotali {{ '%.2f'|format(subtotal) }} € &middot; Zbritja {{ '%.2f'|format(discount) }} € &middot; <b>Totali {{ '%.2f'|format(total) }} €</b></p>
<form method="post"><input type="hidden" name="csrf" value="{{ csrf }}">
<p><input name="address" size="50" placeholder="Adresa e dërgesës"></p><p><input name="phone" placeholder="Telefoni"></p>
<p><small>Pagesa: para në dorëzim (simulim - nuk ka pagesë reale).</small></p><button>Porosit</button></form>{% endblock %}""",
    "orders.html": """{% extends 'base.html' %}{% block body %}<h2>Porositë e mia</h2><table>
<tr><th>Nr.</th><th>Data</th><th>Totali</th><th>Statusi</th></tr>{% for o in rows %}
<tr><td><a href="/orders/{{ o.id }}">#{{ o.id }}</a></td><td>{{ o.created }}</td><td>{{ '%.2f'|format(o.total) }} €</td><td>{{ o.status }}</td></tr>
{% endfor %}</table>{% endblock %}""",
    "order.html": """{% extends 'base.html' %}{% block body %}<h2>Porosia #{{ o.id }}</h2>
<p>Klienti: <b>{{ o.full_name }}</b> ({{ o.email }})<br>Adresa: {{ o.address }}<br>Telefoni: {{ o.phone }}<br>
Statusi: {{ o.status }} &middot; Data: {{ o.created }}</p><table><tr><th>Produkti</th><th>Sasia</th><th>Çmimi</th></tr>
{% for i in items %}<tr><td>{{ i.name }}</td><td>{{ i.qty }}</td><td>{{ '%.2f'|format(i.unit_price) }} €</td></tr>{% endfor %}</table>
<p>Nëntotali {{ '%.2f'|format(o.subtotal) }} € &middot; Zbritja {{ '%.2f'|format(o.discount) }} € &middot; <b>Totali {{ '%.2f'|format(o.total) }} €</b></p>{% endblock %}""",
    "profile.html": """{% extends 'base.html' %}{% block body %}<h2>Profili</h2>
{% if msg %}<div class="msg">{{ msg }}</div>{% endif %}
<p>Përdoruesi: <b>{{ user.username }}</b> &middot; Roli: <b id="role">{{ user.role }}</b> &middot; Kredit: {{ user.store_credit }} €</p>
{% if user.avatar %}<p><img src="/uploads/{{ user.avatar }}" width="80" alt="avatar"> <a href="/uploads/{{ user.avatar }}">hape</a></p>{% endif %}
<h3>Të dhënat</h3><p>Emri: <input id="full_name" value="{{ user.full_name or '' }}"> Email: <input id="email" value="{{ user.email or '' }}">
<button id="save">Ruaj</button> <span id="st"></span></p>
<script src="/static/profile.js"></script>
<h3>Fotoja e profilit</h3><form method="post" action="/profile/avatar" enctype="multipart/form-data">
<input type="hidden" name="csrf" value="{{ csrf }}"><input type="file" name="avatar" accept="image/*"> <button>Ngarko</button></form>
<p><a href="/forgot">Ndrysho fjalëkalimin</a></p>{% endblock %}""",
    "admin.html": """{% extends 'base.html' %}{% block body %}<h2>Paneli i administratorit</h2>
<h3>Përdoruesit</h3><table><tr><th>ID</th><th>Përdoruesi</th><th>Roli</th><th>Email</th></tr>
{% for u in users %}<tr><td>{{ u.id }}</td><td>{{ u.username }}</td><td>{{ u.role }}</td><td>{{ u.email }}</td></tr>{% endfor %}</table>
<h3>Produktet</h3><table><tr><th>ID</th><th>Emri</th><th>Çmimi / Stoku</th></tr>
{% for p in products %}<tr><td>{{ p.id }}</td><td>{{ p.name }}</td><td><form method="post" action="/admin/product/update" style="margin:0">
<input type="hidden" name="csrf" value="{{ csrf }}"><input type="hidden" name="product_id" value="{{ p.id }}">
<input name="price" value="{{ p.price }}" size="6"> <input name="stock" value="{{ p.stock }}" size="4"> <button>Ruaj</button></form></td></tr>{% endfor %}</table>
<h3>Porositë</h3><table><tr><th>Nr.</th><th>Përdoruesi</th><th>Totali</th><th>Statusi</th></tr>
{% for o in orders %}<tr><td><a href="/orders/{{ o.id }}">#{{ o.id }}</a></td><td>{{ o.user_id }}</td><td>{{ '%.2f'|format(o.total) }} €</td><td>{{ o.status }}</td></tr>{% endfor %}</table>{% endblock %}""",
    "error.html": """{% extends 'base.html' %}{% block body %}<h2>Gabim {{ code }}</h2><p>{{ msg }}</p>{% endblock %}""",
}
app.jinja_loader = DictLoader(TEMPLATES)

PROFILE_JS = """document.getElementById('save').addEventListener('click', async function () {
  const body = {full_name: document.getElementById('full_name').value, email: document.getElementById('email').value};
  const r = await fetch('/api/profile', {method: 'POST', headers: {'Content-Type': 'application/json'},
                                         body: JSON.stringify(body)});
  document.getElementById('st').textContent = r.ok ? 'U ruajt' : 'Gabim';
});"""


@app.route("/static/profile.js")
def profile_js():
    return Response(PROFILE_JS, mimetype="application/javascript")


if __name__ == "__main__":
    init_db(reset="--reset" in sys.argv)
    if SECURE:
        WSGIRequestHandler.server_version = (
            "FIEKShop"  # V13 - rregullim: pa versione në header-in Server
        )
        WSGIRequestHandler.version_string = lambda self: "FIEKShop"
    print(
        f"FIEK Shop - menyra {'E RREGULLUAR' if SECURE else 'E CENUESHME'} - http://127.0.0.1:{PORT}"
    )
    app.run(host="127.0.0.1", port=PORT, debug=False)
