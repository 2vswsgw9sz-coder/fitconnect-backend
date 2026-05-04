# ============================================================
#  FITCONNECT — Backend Python / Flask
# ============================================================
#  Instalación:
#    pip install flask flask-cors mysql-connector-python bcrypt
#
#  Ejecutar:
#    python app.py
# ============================================================

from flask import Flask, request, jsonify
from flask_cors import CORS
import mysql.connector
import bcrypt
import re

app = Flask(__name__)
CORS(app)

# ── CONEXIÓN ─────────────────────────────────────────────────
def get_db():
    return mysql.connector.connect(
        host     = "localhost",
        user     = "root",
        password = "jhonny",           # <- tu contraseña aquí
        database = "fitconnect"
    )

def query(sql, params=(), fetchone=False, commit=False):
    db     = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute(sql, params)
    if commit:
        db.commit()
        result = cursor.lastrowid
    elif fetchone:
        result = cursor.fetchone()
    else:
        result = cursor.fetchall()
    cursor.close()
    db.close()
    return result

def err(msg, code=400):
    return jsonify({"error": msg}), code

def ok(data=None, msg="ok"):
    return jsonify(data) if data is not None else jsonify({"message": msg})

def valid_email(e):
    return re.match(r"[^@]+@[^@]+\.[^@]+", e)


# ============================================================
#  AUTENTICACION
# ============================================================

@app.route("/register", methods=["POST"])
def register():
    d        = request.json or {}
    nombre   = d.get("nombre","").strip()
    email    = d.get("email","").strip().lower()
    password = d.get("password","")
    rol      = d.get("rol","cliente")

    if not nombre or not email or not password:
        return err("Nombre, email y contraseña son requeridos.")
    if not valid_email(email):
        return err("Email inválido.")
    if rol not in ("cliente","gimnasio","admin"):
        return err("Rol inválido.")
    if query("SELECT id FROM usuarios WHERE email=%s", (email,), fetchone=True):
        return err("El email ya está registrado.", 409)

    hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    uid    = query(
        "INSERT INTO usuarios (nombre,email,password,rol) VALUES (%s,%s,%s,%s)",
        (nombre, email, hashed, rol), commit=True
    )
    return ok({"id": uid, "nombre": nombre, "email": email, "rol": rol}), 201


@app.route("/login", methods=["POST"])
def login():
    d        = request.json or {}
    email    = d.get("email","").strip().lower()
    password = d.get("password","")

    if not email or not password:
        return err("Email y contraseña requeridos.")

    user = query(
        "SELECT * FROM usuarios WHERE email=%s AND estado='Activo'",
        (email,), fetchone=True
    )
    if not user or not bcrypt.checkpw(password.encode(), user["password"].encode()):
        return err("Credenciales incorrectas.", 401)

    user.pop("password", None)
    return ok(user)


# ============================================================
#  USUARIOS
# ============================================================

@app.route("/usuarios", methods=["GET"])
def listar_usuarios():
    return ok(query(
        "SELECT id,nombre,email,rol,estado,creado_en FROM usuarios ORDER BY id"
    ))


@app.route("/usuarios/<int:uid>", methods=["PUT"])
def actualizar_usuario(uid):
    d      = request.json or {}
    estado = d.get("estado")
    rol    = d.get("rol")

    if estado and estado not in ("Activo","Inactivo"):
        return err("Estado inválido.")
    if rol and rol not in ("cliente","gimnasio","admin"):
        return err("Rol inválido.")
    if estado:
        query("UPDATE usuarios SET estado=%s WHERE id=%s", (estado, uid), commit=True)
    if rol:
        query("UPDATE usuarios SET rol=%s WHERE id=%s", (rol, uid), commit=True)

    return ok(query(
        "SELECT id,nombre,email,rol,estado FROM usuarios WHERE id=%s",
        (uid,), fetchone=True
    ))


@app.route("/usuarios/<int:uid>", methods=["DELETE"])
def eliminar_usuario(uid):
    query("DELETE FROM usuarios WHERE id=%s", (uid,), commit=True)
    return ok(msg="Usuario eliminado")


# ============================================================
#  GIMNASIOS
# ============================================================

@app.route("/gimnasios", methods=["GET"])
def listar_gimnasios():
    ciudad     = request.args.get("ciudad")
    objetivo   = request.args.get("objetivo")
    precio_max = request.args.get("precio_max")

    sql    = "SELECT * FROM gimnasios WHERE 1=1"
    params = []
    if ciudad:
        sql += " AND ciudad LIKE %s";    params.append(f"%{ciudad}%")
    if objetivo:
        sql += " AND objetivo=%s";       params.append(objetivo)
    if precio_max:
        sql += " AND precio_base<=%s";   params.append(int(precio_max))
    sql += " ORDER BY rating DESC"
    return ok(query(sql, params))


@app.route("/gimnasios/<int:gid>", methods=["GET"])
def detalle_gimnasio(gid):
    gym = query("SELECT * FROM gimnasios WHERE id=%s", (gid,), fetchone=True)
    if not gym:
        return err("Gimnasio no encontrado.", 404)
    gym["planes"]  = query("SELECT * FROM planes  WHERE gimnasio_id=%s", (gid,))
    gym["rutinas"] = query("SELECT * FROM rutinas WHERE gimnasio_id=%s", (gid,))
    return ok(gym)


@app.route("/gimnasios", methods=["POST"])
def crear_gimnasio():
    d = request.json or {}
    for f in ("nombre","ciudad","precio_base","objetivo"):
        if not d.get(f):
            return err(f"Campo requerido: {f}")
    if d["objetivo"] not in ("musculo","cardio","flexibilidad","fuerza","funcional"):
        return err("Objetivo inválido.")

    gid = query(
        "INSERT INTO gimnasios (nombre,ciudad,precio_base,objetivo,rating,descripcion,cover_url) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s)",
        (d["nombre"], d["ciudad"], d["precio_base"], d["objetivo"],
         d.get("rating",0.0), d.get("descripcion",""), d.get("cover_url","")),
        commit=True
    )
    return ok({"id": gid}), 201


@app.route("/gimnasios/<int:gid>", methods=["PUT"])
def actualizar_gimnasio(gid):
    d      = request.json or {}
    campos = ("nombre","ciudad","precio_base","objetivo","rating","descripcion","cover_url")
    upd    = {k: v for k, v in d.items() if k in campos}
    if not upd:
        return err("Nada que actualizar.")
    sql = "UPDATE gimnasios SET " + ", ".join(f"{k}=%s" for k in upd) + " WHERE id=%s"
    query(sql, (*upd.values(), gid), commit=True)
    return ok(msg="Gimnasio actualizado")


# ============================================================
#  PLANES
# ============================================================

@app.route("/planes", methods=["GET"])
def listar_planes():
    gid = request.args.get("gimnasio_id")
    if gid:
        return ok(query(
            "SELECT * FROM planes WHERE gimnasio_id=%s ORDER BY precio", (gid,)
        ))
    return ok(query(
        "SELECT p.*, g.nombre AS gimnasio_nombre, g.ciudad "
        "FROM planes p JOIN gimnasios g ON p.gimnasio_id=g.id ORDER BY p.precio"
    ))


@app.route("/planes", methods=["POST"])
def crear_plan():
    d = request.json or {}
    if not d.get("gimnasio_id") or not d.get("nombre") or not d.get("precio"):
        return err("gimnasio_id, nombre y precio son requeridos.")
    pid = query(
        "INSERT INTO planes (gimnasio_id,nombre,precio,duracion_meses,descripcion,destacado) "
        "VALUES (%s,%s,%s,%s,%s,%s)",
        (d["gimnasio_id"], d["nombre"], d["precio"],
         d.get("duracion_meses",1), d.get("descripcion",""), int(d.get("destacado",0))),
        commit=True
    )
    return ok({"id": pid}), 201


@app.route("/planes/<int:pid>", methods=["DELETE"])
def eliminar_plan(pid):
    query("DELETE FROM planes WHERE id=%s", (pid,), commit=True)
    return ok(msg="Plan eliminado")


# ============================================================
#  RUTINAS
# ============================================================

@app.route("/rutinas", methods=["GET"])
def listar_rutinas():
    nivel = request.args.get("nivel")
    gid   = request.args.get("gimnasio_id")
    sql   = ("SELECT r.*, g.nombre AS gimnasio_nombre, g.ciudad "
             "FROM rutinas r JOIN gimnasios g ON r.gimnasio_id=g.id WHERE 1=1")
    params = []
    if nivel: sql += " AND r.nivel=%s";        params.append(nivel)
    if gid:   sql += " AND r.gimnasio_id=%s";  params.append(gid)

    rutinas = query(sql, params)
    for r in rutinas:
        r["ejercicios"] = query(
            "SELECT * FROM ejercicios WHERE rutina_id=%s", (r["id"],)
        )
    return ok(rutinas)


@app.route("/rutinas", methods=["POST"])
def crear_rutina():
    d = request.json or {}
    if not d.get("gimnasio_id") or not d.get("nombre") or not d.get("nivel"):
        return err("gimnasio_id, nombre y nivel son requeridos.")
    if d["nivel"] not in ("Principiante","Intermedio","Avanzado"):
        return err("Nivel inválido.")

    rid = query(
        "INSERT INTO rutinas (gimnasio_id,nombre,nivel,dias,grupos_musculares,cover_url) "
        "VALUES (%s,%s,%s,%s,%s,%s)",
        (d["gimnasio_id"], d["nombre"], d["nivel"],
         d.get("dias",3), d.get("grupos_musculares",""), d.get("cover_url","")),
        commit=True
    )
    for ej in d.get("ejercicios", []):
        query(
            "INSERT INTO ejercicios (rutina_id,nombre,series,descanso) VALUES (%s,%s,%s,%s)",
            (rid, ej.get("nombre",""), ej.get("series",""), ej.get("descanso","")),
            commit=True
        )
    return ok({"id": rid}), 201


# ============================================================
#  SOLICITUDES
# ============================================================

@app.route("/solicitudes", methods=["GET"])
def listar_solicitudes():
    gid  = request.args.get("gimnasio_id")
    base = ("SELECT s.*, u.nombre AS cliente, p.nombre AS plan, g.nombre AS gimnasio "
            "FROM solicitudes s "
            "JOIN usuarios u  ON s.usuario_id =u.id "
            "JOIN planes   p  ON s.plan_id    =p.id "
            "JOIN gimnasios g ON s.gimnasio_id=g.id")
    if gid:
        return ok(query(base + " WHERE s.gimnasio_id=%s ORDER BY s.fecha DESC", (gid,)))
    return ok(query(base + " ORDER BY s.fecha DESC"))


@app.route("/solicitudes", methods=["POST"])
def crear_solicitud():
    d = request.json or {}
    if not d.get("usuario_id") or not d.get("plan_id") or not d.get("gimnasio_id"):
        return err("usuario_id, plan_id y gimnasio_id son requeridos.")

    dup = query(
        "SELECT id FROM solicitudes WHERE usuario_id=%s AND plan_id=%s AND estado='Pendiente'",
        (d["usuario_id"], d["plan_id"]), fetchone=True
    )
    if dup:
        return err("Ya tienes una solicitud pendiente para este plan.", 409)

    sid = query(
        "INSERT INTO solicitudes (usuario_id,plan_id,gimnasio_id,estado) "
        "VALUES (%s,%s,%s,'Pendiente')",
        (d["usuario_id"], d["plan_id"], d["gimnasio_id"]), commit=True
    )
    return ok({"id": sid}), 201


@app.route("/solicitudes/<int:sid>", methods=["PUT"])
def resolver_solicitud(sid):
    estado = (request.json or {}).get("estado")
    if estado not in ("Aprobado","Rechazado"):
        return err("Estado debe ser 'Aprobado' o 'Rechazado'.")
    query("UPDATE solicitudes SET estado=%s WHERE id=%s", (estado, sid), commit=True)
    return ok(msg=f"Solicitud {estado.lower()}")


# ============================================================
#  SERVIDOR
# ============================================================

if __name__ == "__main__":
    app.run(debug=True, port=5000)
