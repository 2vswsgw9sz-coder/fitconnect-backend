from flask import Flask, request, jsonify
from flask_cors import CORS
import mysql.connector
import os

app = Flask(__name__)
CORS(app)

def get_db():
    return mysql.connector.connect(
        host=os.environ.get("DB_HOST", "localhost"),
        port=int(os.environ.get("DB_PORT", 3306)),
        user=os.environ.get("DB_USER", "root"),
        password=os.environ.get("DB_PASSWORD", ""),
        database=os.environ.get("DB_NAME", "railway")
    )

# ── AUTH ──────────────────────────────────────────────────────────────────
@app.route('/login', methods=['POST'])
def login():
    data = request.json
    db = get_db(); cur = db.cursor(dictionary=True)
    cur.execute("SELECT * FROM usuarios WHERE email=%s AND estado='Activo'", (data['email'],))
    user = cur.fetchone(); db.close()
    if not user or user['password'] != data['password']:
        return jsonify({'error': 'Correo o contraseña incorrectos'}), 401
    user.pop('password', None)
    return jsonify({'usuario': user})

@app.route('/register', methods=['POST'])
def register():
    data = request.json
    db = get_db(); cur = db.cursor()
    try:
        cur.execute("INSERT INTO usuarios (nombre,email,password,rol) VALUES (%s,%s,%s,%s)",
            (data['nombre'], data['email'], data['password'], data.get('rol','cliente')))
        db.commit(); db.close()
        return jsonify({'ok': True})
    except Exception as e:
        db.close()
        return jsonify({'error': 'El correo ya está registrado'}), 400

# ── GIMNASIOS ─────────────────────────────────────────────────────────────
@app.route('/gimnasios', methods=['GET'])
def gimnasios():
    db = get_db(); cur = db.cursor(dictionary=True)
    cur.execute("SELECT * FROM gimnasios")
    rows = cur.fetchall(); db.close()
    return jsonify(rows)

# ── PLANES ────────────────────────────────────────────────────────────────
@app.route('/planes', methods=['GET'])
def planes():
    db = get_db(); cur = db.cursor(dictionary=True)
    cur.execute("SELECT * FROM planes")
    rows = cur.fetchall(); db.close()
    return jsonify(rows)

# ── RUTINAS ───────────────────────────────────────────────────────────────
@app.route('/rutinas', methods=['GET'])
def rutinas():
    db = get_db(); cur = db.cursor(dictionary=True)
    cur.execute("""SELECT r.*, g.nombre as gimnasio_nombre, g.ciudad
                   FROM rutinas r JOIN gimnasios g ON r.gimnasio_id=g.id""")
    rows = cur.fetchall(); db.close()
    return jsonify(rows)

@app.route('/rutinas/<int:rid>', methods=['GET'])
def rutina_detalle(rid):
    db = get_db(); cur = db.cursor(dictionary=True)
    cur.execute("""SELECT r.*, g.nombre as gimnasio_nombre FROM rutinas r
                   JOIN gimnasios g ON r.gimnasio_id=g.id WHERE r.id=%s""", (rid,))
    rutina = cur.fetchone()
    cur.execute("SELECT * FROM ejercicios WHERE rutina_id=%s", (rid,))
    ejercicios = cur.fetchall(); db.close()
    return jsonify({'rutina': rutina, 'ejercicios': ejercicios})

# ── SOLICITUDES ───────────────────────────────────────────────────────────
@app.route('/solicitudes', methods=['GET'])
def get_solicitudes():
    usuario_id = request.args.get('usuario_id')
    gimnasio_id = request.args.get('gimnasio_id')
    db = get_db(); cur = db.cursor(dictionary=True)
    if usuario_id:
        cur.execute("""SELECT s.*, p.nombre as plan, g.nombre as gimnasio
                       FROM solicitudes s JOIN planes p ON s.plan_id=p.id
                       JOIN gimnasios g ON s.gimnasio_id=g.id
                       WHERE s.usuario_id=%s ORDER BY s.fecha DESC""", (usuario_id,))
    elif gimnasio_id:
        cur.execute("""SELECT s.*, p.nombre as plan, u.nombre as cliente
                       FROM solicitudes s JOIN planes p ON s.plan_id=p.id
                       JOIN usuarios u ON s.usuario_id=u.id
                       WHERE s.gimnasio_id=%s ORDER BY s.fecha DESC""", (gimnasio_id,))
    else:
        cur.execute("SELECT * FROM solicitudes ORDER BY fecha DESC")
    rows = cur.fetchall(); db.close()
    for r in rows:
        if r.get('fecha'): r['fecha'] = str(r['fecha'])
    return jsonify(rows)

@app.route('/solicitudes', methods=['POST'])
def crear_solicitud():
    data = request.json
    db = get_db(); cur = db.cursor()
    try:
        cur.execute("INSERT INTO solicitudes (usuario_id,plan_id,gimnasio_id) VALUES (%s,%s,%s)",
            (data['usuario_id'], data['plan_id'], data['gimnasio_id']))
        db.commit(); db.close()
        return jsonify({'ok': True})
    except Exception as e:
        db.close()
        return jsonify({'error': str(e)}), 400

# ── ADMIN ─────────────────────────────────────────────────────────────────
@app.route('/admin/solicitudes', methods=['GET'])
def admin_solicitudes():
    db = get_db(); cur = db.cursor(dictionary=True)
    cur.execute("""SELECT s.*, u.nombre as cliente, p.nombre as plan, g.nombre as gimnasio, g.ciudad
                   FROM solicitudes s JOIN usuarios u ON s.usuario_id=u.id
                   JOIN planes p ON s.plan_id=p.id JOIN gimnasios g ON s.gimnasio_id=g.id
                   ORDER BY s.fecha DESC""")
    rows = cur.fetchall(); db.close()
    for r in rows:
        if r.get('fecha'): r['fecha'] = str(r['fecha'])
    return jsonify(rows)

@app.route('/admin/solicitudes/<int:sid>', methods=['PUT'])
def update_solicitud(sid):
    data = request.json
    db = get_db(); cur = db.cursor()
    cur.execute("UPDATE solicitudes SET estado=%s WHERE id=%s", (data['estado'], sid))
    db.commit(); db.close()
    return jsonify({'ok': True})

@app.route('/admin/usuarios', methods=['GET'])
def admin_usuarios():
    db = get_db(); cur = db.cursor(dictionary=True)
    cur.execute("SELECT id, nombre, email, rol, estado, creado_en FROM usuarios ORDER BY id")
    rows = cur.fetchall(); db.close()
    for r in rows:
        if r.get('creado_en'): r['creado_en'] = str(r['creado_en'])
    return jsonify(rows)

@app.route('/admin/usuarios/<int:uid>', methods=['PUT'])
def update_usuario(uid):
    data = request.json
    db = get_db(); cur = db.cursor()
    cur.execute("UPDATE usuarios SET estado=%s WHERE id=%s", (data['estado'], uid))
    db.commit(); db.close()
    return jsonify({'ok': True})

@app.route('/admin/usuarios/<int:uid>', methods=['DELETE'])
def delete_usuario(uid):
    db = get_db(); cur = db.cursor()
    cur.execute("DELETE FROM usuarios WHERE id=%s", (uid,))
    db.commit(); db.close()
    return jsonify({'ok': True})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
