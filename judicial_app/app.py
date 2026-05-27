from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
import psycopg2
import psycopg2.extras
import json
from datetime import datetime, date
import traceback

app = Flask(__name__)
app.secret_key = 'judicial_system_secret_2025'

# =====================================================
# CONFIGURACIÓN DE BASE DE DATOS
# =====================================================
DB_CONFIG = {
    'host': 'localhost',
    'port': 5432,
    'database': 'bd_expediente_casos',
    'user': 'postgres',
    'password': 'adri5'
}

def get_db():
    """Obtiene conexión a la base de datos"""
    conn = psycopg2.connect(**DB_CONFIG)
    conn.autocommit = False
    return conn

def query_db(sql, params=None, fetchall=True):
    """Ejecuta una consulta y retorna resultados como lista de dicts"""
    conn = get_db()
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(sql, params)
        if fetchall:
            result = cur.fetchall()
        else:
            result = cur.fetchone()
        conn.commit()
        return [dict(r) for r in result] if fetchall else (dict(result) if result else None)
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def execute_db(sql, params=None):
    """Ejecuta INSERT/UPDATE/DELETE"""
    conn = get_db()
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(sql, params)
        conn.commit()
        try:
            return cur.fetchone()
        except:
            return None
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def execute_plpgsql(sql, params=None):
    """Ejecuta bloques PL/pgSQL y captura NOTICES"""
    conn = get_db()
    notices = []
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        conn.commit()
        notices = conn.notices[:]
        return {'success': True, 'notices': notices}
    except Exception as e:
        conn.rollback()
        return {'success': False, 'error': str(e), 'notices': notices}
    finally:
        conn.close()

def serialize_dates(obj):
    if isinstance(obj, (date, datetime)):
        return obj.isoformat()
    return obj

def serialize_row(row):
    if row is None:
        return None
    return {k: serialize_dates(v) for k, v in row.items()}

def serialize_rows(rows):
    return [serialize_row(r) for r in rows]

# =====================================================
# RUTA PRINCIPAL - DASHBOARD
# =====================================================
@app.route('/')
def dashboard():
    return render_template('dashboard.html')

@app.route('/api/dashboard/stats')
def dashboard_stats():
    try:
        stats = {}
        # Total casos
        r = query_db("SELECT COUNT(*) as total FROM caso", fetchall=False)
        stats['total_casos'] = r['total']
        # Casos por estado
        estados = query_db("""
            SELECT ce.descripcion as estado, COUNT(*) as cantidad 
            FROM caso c JOIN cat_estado_caso ce ON c.id_estado_caso = ce.id_estado_caso
            GROUP BY ce.descripcion
        """)
        stats['casos_por_estado'] = serialize_rows(estados)
        # Total personas
        r = query_db("SELECT COUNT(*) as total FROM persona", fetchall=False)
        stats['total_personas'] = r['total']
        # Total expedientes
        r = query_db("SELECT COUNT(*) as total FROM expediente", fetchall=False)
        stats['total_expedientes'] = r['total']
        # Total audiencias
        r = query_db("SELECT COUNT(*) as total FROM audiencia", fetchall=False)
        stats['total_audiencias'] = r['total']
        # Casos por tipo
        tipos = query_db("""
            SELECT ct.descripcion as tipo, COUNT(*) as cantidad 
            FROM caso c JOIN cat_tipo_caso ct ON c.id_tipo_caso = ct.id_tipo_caso
            GROUP BY ct.descripcion ORDER BY cantidad DESC LIMIT 8
        """)
        stats['casos_por_tipo'] = serialize_rows(tipos)
        # Jueces con más casos
        jueces = query_db("""
            SELECT p.primer_nombre || ' ' || p.paterno as nombre, COUNT(*) as casos
            FROM caso c JOIN juez j ON c.id_juez = j.id_persona
            JOIN persona p ON j.id_persona = p.id_persona
            GROUP BY p.primer_nombre, p.paterno ORDER BY casos DESC LIMIT 5
        """)
        stats['top_jueces'] = serialize_rows(jueces)
        return jsonify(stats)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# =====================================================
# MÓDULO: PERSONAS
# =====================================================
@app.route('/personas')
def personas():
    return render_template('personas.html')

@app.route('/api/personas', methods=['GET'])
def get_personas():
    try:
        buscar = request.args.get('q', '')
        sql = """
            SELECT p.id_persona, p.ci, p.primer_nombre, p.segundo_nombre, 
                   p.paterno, p.materno, p.telefono, p.calle, p.ciudad,
                   CASE 
                     WHEN j.id_persona IS NOT NULL THEN 'Juez'
                     WHEN a.id_persona IS NOT NULL THEN 'Abogado'
                     WHEN pa.id_persona IS NOT NULL THEN 'Parte'
                     ELSE 'Sin rol'
                   END as tipo_persona
            FROM persona p
            LEFT JOIN juez j ON p.id_persona = j.id_persona
            LEFT JOIN abogado a ON p.id_persona = a.id_persona
            LEFT JOIN parte pa ON p.id_persona = pa.id_persona
            WHERE p.ci ILIKE %s OR p.primer_nombre ILIKE %s OR p.paterno ILIKE %s
            ORDER BY p.paterno, p.primer_nombre
        """
        q = f'%{buscar}%'
        rows = query_db(sql, (q, q, q))
        return jsonify(serialize_rows(rows))
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/personas/<int:id>', methods=['GET'])
def get_persona(id):
    try:
        sql = """
            SELECT p.*, 
                   j.id_grado, cg.descripcion as grado,
                   j.id_especialidad as j_especialidad,
                   a.nro_matricula, a.id_especialidad as a_especialidad,
                   pa.id_rol, cr.descripcion as rol,
                   CASE 
                     WHEN j.id_persona IS NOT NULL THEN 'juez'
                     WHEN a.id_persona IS NOT NULL THEN 'abogado'
                     WHEN pa.id_persona IS NOT NULL THEN 'parte'
                     ELSE 'ninguno'
                   END as tipo
            FROM persona p
            LEFT JOIN juez j ON p.id_persona = j.id_persona
            LEFT JOIN cat_grado_juez cg ON j.id_grado = cg.id_grado
            LEFT JOIN abogado a ON p.id_persona = a.id_persona
            LEFT JOIN parte pa ON p.id_persona = pa.id_persona
            LEFT JOIN cat_rol_parte cr ON pa.id_rol = cr.id_rol
            WHERE p.id_persona = %s
        """
        row = query_db(sql, (id,), fetchall=False)
        return jsonify(serialize_row(row))
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/personas', methods=['POST'])
def create_persona():
    conn = get_db()
    try:
        data = request.json
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        # Insertar persona base
        cur.execute("""
            INSERT INTO persona (ci, primer_nombre, segundo_nombre, paterno, materno, telefono, calle, ciudad)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id_persona
        """, (data['ci'], data['primer_nombre'], data.get('segundo_nombre'),
              data['paterno'], data.get('materno'), data.get('telefono'),
              data.get('calle'), data.get('ciudad')))
        new_id = cur.fetchone()['id_persona']
        # Insertar subtipo
        tipo = data.get('tipo', 'ninguno')
        if tipo == 'juez':
            cur.execute("INSERT INTO juez (id_persona, id_especialidad, id_grado) VALUES (%s,%s,%s)",
                       (new_id, data.get('id_especialidad'), data.get('id_grado')))
        elif tipo == 'abogado':
            cur.execute("INSERT INTO abogado (id_persona, nro_matricula, id_especialidad) VALUES (%s,%s,%s)",
                       (new_id, data.get('nro_matricula'), data.get('id_especialidad')))
        elif tipo == 'parte':
            cur.execute("INSERT INTO parte (id_persona, id_rol) VALUES (%s,%s)",
                       (new_id, data.get('id_rol')))
        conn.commit()
        return jsonify({'success': True, 'id': new_id, 'message': 'Persona creada exitosamente'})
    except Exception as e:
        conn.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400
    finally:
        conn.close()

@app.route('/api/personas/<int:id>', methods=['PUT'])
def update_persona(id):
    conn = get_db()
    try:
        data = request.json
        cur = conn.cursor()
        cur.execute("""
            UPDATE persona SET ci=%s, primer_nombre=%s, segundo_nombre=%s,
            paterno=%s, materno=%s, telefono=%s, calle=%s, ciudad=%s
            WHERE id_persona=%s
        """, (data['ci'], data['primer_nombre'], data.get('segundo_nombre'),
              data['paterno'], data.get('materno'), data.get('telefono'),
              data.get('calle'), data.get('ciudad'), id))
        conn.commit()
        return jsonify({'success': True, 'message': 'Persona actualizada'})
    except Exception as e:
        conn.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400
    finally:
        conn.close()

@app.route('/api/personas/<int:id>', methods=['DELETE'])
def delete_persona(id):
    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM juez WHERE id_persona=%s", (id,))
        cur.execute("DELETE FROM abogado WHERE id_persona=%s", (id,))
        cur.execute("DELETE FROM parte WHERE id_persona=%s", (id,))
        cur.execute("DELETE FROM persona WHERE id_persona=%s", (id,))
        conn.commit()
        return jsonify({'success': True, 'message': 'Persona eliminada'})
    except Exception as e:
        conn.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400
    finally:
        conn.close()

# =====================================================
# MÓDULO: CASOS
# =====================================================
@app.route('/casos')
def casos():
    return render_template('casos.html')

@app.route('/api/casos', methods=['GET'])
def get_casos():
    try:
        buscar = request.args.get('q', '')
        estado = request.args.get('estado', '')
        sql = """
            SELECT c.id_caso, c.nro_caso, c.fecha_inic,
                   ct.descripcion as tipo_caso,
                   ce.descripcion as estado,
                   p.primer_nombre || ' ' || p.paterno as nombre_juez,
                   (SELECT COUNT(*) FROM audiencia a WHERE a.id_caso=c.id_caso) as total_audiencias,
                   (SELECT COUNT(*) FROM resolucion r WHERE r.id_caso=c.id_caso) as total_resoluciones
            FROM caso c
            JOIN cat_tipo_caso ct ON c.id_tipo_caso = ct.id_tipo_caso
            JOIN cat_estado_caso ce ON c.id_estado_caso = ce.id_estado_caso
            LEFT JOIN juez j ON c.id_juez = j.id_persona
            LEFT JOIN persona p ON j.id_persona = p.id_persona
            WHERE (c.nro_caso ILIKE %s OR ct.descripcion ILIKE %s)
            AND (%s = '' OR ce.descripcion = %s)
            ORDER BY c.fecha_inic DESC
        """
        q = f'%{buscar}%'
        rows = query_db(sql, (q, q, estado, estado))
        return jsonify(serialize_rows(rows))
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/casos/<int:id>', methods=['GET'])
def get_caso(id):
    try:
        sql = """
            SELECT c.*, ct.descripcion as tipo_caso, ce.descripcion as estado,
                   p.primer_nombre || ' ' || p.paterno as nombre_juez
            FROM caso c
            JOIN cat_tipo_caso ct ON c.id_tipo_caso = ct.id_tipo_caso
            JOIN cat_estado_caso ce ON c.id_estado_caso = ce.id_estado_caso
            LEFT JOIN juez j ON c.id_juez = j.id_persona
            LEFT JOIN persona p ON j.id_persona = p.id_persona
            WHERE c.id_caso = %s
        """
        caso = query_db(sql, (id,), fetchall=False)
        # Resoluciones
        resoluciones = query_db("""
            SELECT r.*, tr.descripcion as tipo_res,
                   p.primer_nombre || ' ' || p.paterno as nombre_juez
            FROM resolucion r
            JOIN cat_tipo_resolucion tr ON r.id_tipo_resolucion = tr.id_tipo_resolucion
            LEFT JOIN juez j ON r.id_juez = j.id_persona
            LEFT JOIN persona p ON j.id_persona = p.id_persona
            WHERE r.id_caso = %s ORDER BY r.fecha_emision
        """, (id,))
        # Audiencias
        audiencias = query_db("""
            SELECT a.*, ta.descripcion as tipo_audiencia, s.nombre_sala
            FROM audiencia a
            JOIN cat_tipo_audiencia ta ON a.id_tipo_audiencia = ta.id_tipo_audiencia
            JOIN sala s ON a.id_sala = s.id_sala
            WHERE a.id_caso = %s ORDER BY a.fecha_hora
        """, (id,))
        # Abogados
        abogados = query_db("""
            SELECT p.primer_nombre || ' ' || p.paterno as nombre, ab.nro_matricula,
                   ce.descripcion as especialidad
            FROM defiende d
            JOIN abogado ab ON d.id_persona = ab.id_persona
            JOIN persona p ON ab.id_persona = p.id_persona
            LEFT JOIN cat_especialidad ce ON ab.id_especialidad = ce.id_especialidad
            WHERE d.id_caso = %s
        """, (id,))
        # Partes
        partes = query_db("""
            SELECT p.primer_nombre || ' ' || p.paterno as nombre,
                   cr.descripcion as rol
            FROM interviene i
            JOIN parte pa ON i.id_persona = pa.id_persona
            JOIN persona p ON pa.id_persona = p.id_persona
            LEFT JOIN cat_rol_parte cr ON pa.id_rol = cr.id_rol
            WHERE i.id_caso = %s
        """, (id,))
        return jsonify({
            'caso': serialize_row(caso),
            'resoluciones': serialize_rows(resoluciones),
            'audiencias': serialize_rows(audiencias),
            'abogados': serialize_rows(abogados),
            'partes': serialize_rows(partes)
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/casos', methods=['POST'])
def create_caso():
    conn = get_db()
    try:
        data = request.json
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        # El trigger tr_auto_codigo generará NRO_CASO si es NULL
        nro = data.get('nro_caso') or None
        cur.execute("""
            INSERT INTO caso (nro_caso, id_tipo_caso, id_estado_caso, fecha_inic, id_juez)
            VALUES (%s, %s, %s, %s, %s) RETURNING id_caso, nro_caso
        """, (nro, data['id_tipo_caso'], data['id_estado_caso'],
              data['fecha_inic'], data.get('id_juez')))
        row = cur.fetchone()
        # Crear expediente automáticamente
        cur.execute("""
            INSERT INTO expediente (nro_expediente, fecha_apertura, id_caso)
            VALUES (%s, CURRENT_DATE, %s)
        """, ('EXP-' + row['nro_caso'].replace('CASO-', ''), row['id_caso']))
        notices = conn.notices[:]
        conn.commit()
        return jsonify({'success': True, 'id': row['id_caso'], 'nro_caso': row['nro_caso'],
                       'notices': notices, 'message': f"Caso {row['nro_caso']} creado con expediente"})
    except Exception as e:
        conn.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400
    finally:
        conn.close()

@app.route('/api/casos/<int:id>', methods=['PUT'])
def update_caso(id):
    conn = get_db()
    try:
        data = request.json
        cur = conn.cursor()
        cur.execute("""
            UPDATE caso SET id_tipo_caso=%s, id_estado_caso=%s, fecha_inic=%s, id_juez=%s
            WHERE id_caso=%s
        """, (data['id_tipo_caso'], data['id_estado_caso'], data['fecha_inic'],
              data.get('id_juez'), id))
        conn.commit()
        return jsonify({'success': True, 'message': 'Caso actualizado'})
    except Exception as e:
        conn.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400
    finally:
        conn.close()

@app.route('/api/casos/<int:id>', methods=['DELETE'])
def delete_caso(id):
    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM documento WHERE id_resolucion IN (SELECT id_resolucion FROM resolucion WHERE id_caso=%s)", (id,))
        cur.execute("DELETE FROM resolucion WHERE id_caso=%s", (id,))
        cur.execute("DELETE FROM audiencia WHERE id_caso=%s", (id,))
        cur.execute("DELETE FROM defiende WHERE id_caso=%s", (id,))
        cur.execute("DELETE FROM interviene WHERE id_caso=%s", (id,))
        cur.execute("DELETE FROM expediente WHERE id_caso=%s", (id,))
        cur.execute("DELETE FROM caso WHERE id_caso=%s", (id,))
        conn.commit()
        return jsonify({'success': True, 'message': 'Caso eliminado'})
    except Exception as e:
        conn.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400
    finally:
        conn.close()

# =====================================================
# MÓDULO: RESOLUCIONES (con TRIGGER cierre automático)
# =====================================================
@app.route('/api/resoluciones', methods=['POST'])
def create_resolucion():
    conn = get_db()
    try:
        data = request.json
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        # Este INSERT activa:
        # 1) tr_bloqueo_res -> verifica que el caso no esté cerrado
        # 2) tr_cierre_automatico -> si es Sentencia/Archivo, cierra el caso
        cur.execute("""
            INSERT INTO resolucion (id_tipo_resolucion, fecha_emision, descripcion, id_caso, id_juez)
            VALUES (%s, %s, %s, %s, %s) RETURNING id_resolucion
        """, (data['id_tipo_resolucion'], data['fecha_emision'],
              data.get('descripcion'), data['id_caso'], data.get('id_juez')))
        row = cur.fetchone()
        notices = conn.notices[:]
        conn.commit()
        return jsonify({'success': True, 'id': row['id_resolucion'],
                       'notices': notices,
                       'message': 'Resolución creada. Triggers ejecutados.'})
    except Exception as e:
        conn.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400
    finally:
        conn.close()

@app.route('/api/resoluciones/<int:caso_id>', methods=['GET'])
def get_resoluciones(caso_id):
    try:
        rows = query_db("""
            SELECT r.*, tr.descripcion as tipo_res,
                   p.primer_nombre || ' ' || p.paterno as nombre_juez
            FROM resolucion r
            JOIN cat_tipo_resolucion tr ON r.id_tipo_resolucion = tr.id_tipo_resolucion
            LEFT JOIN juez j ON r.id_juez = j.id_persona
            LEFT JOIN persona p ON j.id_persona = p.id_persona
            WHERE r.id_caso = %s ORDER BY r.fecha_emision DESC
        """, (caso_id,))
        return jsonify(serialize_rows(rows))
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# =====================================================
# MÓDULO: AUDIENCIAS (con TRIGGER validación fecha)
# =====================================================
@app.route('/api/audiencias', methods=['POST'])
def create_audiencia():
    conn = get_db()
    try:
        data = request.json
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        # tr_validar_fecha_aud -> valida que no sea en el pasado
        cur.execute("""
            INSERT INTO audiencia (fecha_hora, id_tipo_audiencia, resultado, id_caso, id_sala)
            VALUES (%s, %s, %s, %s, %s) RETURNING id_audiencia
        """, (data['fecha_hora'], data['id_tipo_audiencia'],
              data.get('resultado'), data['id_caso'], data['id_sala']))
        row = cur.fetchone()
        notices = conn.notices[:]
        conn.commit()
        return jsonify({'success': True, 'id': row['id_audiencia'],
                       'notices': notices, 'message': 'Audiencia programada exitosamente'})
    except Exception as e:
        conn.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400
    finally:
        conn.close()

@app.route('/api/audiencias/<int:id>', methods=['DELETE'])
def delete_audiencia(id):
    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM audiencia WHERE id_audiencia=%s", (id,))
        conn.commit()
        return jsonify({'success': True, 'message': 'Audiencia eliminada'})
    except Exception as e:
        conn.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400
    finally:
        conn.close()

@app.route('/api/audiencias', methods=['GET'])
def get_audiencias():
    try:
        rows = query_db("""
            SELECT a.id_audiencia, a.fecha_hora, a.resultado,
                   ta.descripcion as tipo_audiencia,
                   s.nombre_sala,
                   c.nro_caso,
                   p.primer_nombre || ' ' || p.paterno as nombre_juez
            FROM audiencia a
            JOIN cat_tipo_audiencia ta ON a.id_tipo_audiencia = ta.id_tipo_audiencia
            JOIN sala s ON a.id_sala = s.id_sala
            JOIN caso c ON a.id_caso = c.id_caso
            LEFT JOIN juez j ON c.id_juez = j.id_persona
            LEFT JOIN persona p ON j.id_persona = p.id_persona
            ORDER BY a.fecha_hora DESC
        """)
        return jsonify(serialize_rows(rows))
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# =====================================================
# MÓDULO: DOCUMENTOS (con TRIGGER bloqueo caso cerrado)
# =====================================================
@app.route('/api/documentos', methods=['POST'])
def create_documento():
    conn = get_db()
    try:
        data = request.json
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        # tr_bloqueo_doc -> verifica que el caso no esté cerrado
        cur.execute("""
            INSERT INTO documento (id_tipo_documento, descripcion, fecha_registro, ruta_archivo, id_resolucion)
            VALUES (%s, %s, %s, %s, %s) RETURNING id_documento
        """, (data['id_tipo_documento'], data.get('descripcion'),
              data['fecha_registro'], data.get('ruta_archivo'), data['id_resolucion']))
        row = cur.fetchone()
        notices = conn.notices[:]
        conn.commit()
        return jsonify({'success': True, 'id': row['id_documento'],
                       'notices': notices, 'message': 'Documento registrado'})
    except Exception as e:
        conn.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400
    finally:
        conn.close()

# =====================================================
# MÓDULO: CATÁLOGOS
# =====================================================
@app.route('/api/catalogos/<tabla>', methods=['GET'])
def get_catalogo(tabla):
    tablas_validas = {
        'estados': 'SELECT id_estado_caso as id, descripcion FROM cat_estado_caso ORDER BY descripcion',
        'tipos_caso': 'SELECT id_tipo_caso as id, descripcion FROM cat_tipo_caso ORDER BY descripcion',
        'tipos_resolucion': 'SELECT id_tipo_resolucion as id, descripcion FROM cat_tipo_resolucion ORDER BY descripcion',
        'tipos_audiencia': 'SELECT id_tipo_audiencia as id, descripcion FROM cat_tipo_audiencia ORDER BY descripcion',
        'tipos_documento': 'SELECT id_tipo_documento as id, descripcion FROM cat_tipo_documento ORDER BY descripcion',
        'especialidades': 'SELECT id_especialidad as id, descripcion FROM cat_especialidad ORDER BY descripcion',
        'grados': 'SELECT id_grado as id, descripcion FROM cat_grado_juez ORDER BY descripcion',
        'roles': 'SELECT id_rol as id, descripcion FROM cat_rol_parte ORDER BY descripcion',
        'pisos': 'SELECT id_piso as id, descripcion FROM cat_piso ORDER BY descripcion',
        'salas': 'SELECT id_sala as id, nombre_sala as descripcion FROM sala ORDER BY nombre_sala',
        'jueces': """SELECT j.id_persona as id, p.primer_nombre || ' ' || p.paterno as descripcion 
                     FROM juez j JOIN persona p ON j.id_persona=p.id_persona ORDER BY p.paterno""",
        'abogados': """SELECT a.id_persona as id, p.primer_nombre || ' ' || p.paterno as descripcion,
                       a.nro_matricula
                       FROM abogado a JOIN persona p ON a.id_persona=p.id_persona ORDER BY p.paterno""",
    }
    if tabla not in tablas_validas:
        return jsonify({'error': 'Catálogo no válido'}), 400
    try:
        rows = query_db(tablas_validas[tabla])
        return jsonify(rows)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# =====================================================
# MÓDULO: CURSORES / REPORTES AVANZADOS
# =====================================================
@app.route('/reportes')
def reportes():
    return render_template('reportes.html')

@app.route('/api/reportes/casos_por_juez/<int:juez_id>')
def reporte_casos_juez(juez_id):
    """Cursor 1: Casos por juez con estadísticas"""
    try:
        rows = query_db("""
            SELECT c.nro_caso, ce.descripcion as estado, c.fecha_inic,
                   ct.descripcion as tipo_caso,
                   p.primer_nombre || ' ' || p.paterno as nombre_juez
            FROM caso c
            JOIN cat_estado_caso ce ON c.id_estado_caso = ce.id_estado_caso
            JOIN cat_tipo_caso ct ON c.id_tipo_caso = ct.id_tipo_caso
            JOIN juez j ON c.id_juez = j.id_persona
            JOIN persona p ON j.id_persona = p.id_persona
            WHERE c.id_juez = %s
            ORDER BY c.fecha_inic
        """, (juez_id,))
        stats = {'resueltos': 0, 'en_proceso': 0, 'archivados': 0, 'total': 0}
        for r in rows:
            stats['total'] += 1
            if r['estado'] == 'Resuelto': stats['resueltos'] += 1
            elif r['estado'] == 'En proceso': stats['en_proceso'] += 1
            elif r['estado'] == 'Archivado': stats['archivados'] += 1
        nombre_juez = rows[0]['nombre_juez'] if rows else 'N/A'
        return jsonify({'rows': serialize_rows(rows), 'stats': stats, 'nombre_juez': nombre_juez})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/reportes/conflictos_salas')
def reporte_conflictos_salas():
    """Cursor 2: Conflictos de horario en salas"""
    try:
        rows = query_db("""
            SELECT a1.fecha_hora, s.nombre_sala, 
                   a1.id_caso as caso1, c1.nro_caso as nro_caso1,
                   a2.id_caso as caso2, c2.nro_caso as nro_caso2
            FROM audiencia a1
            JOIN audiencia a2 ON a1.id_sala = a2.id_sala 
                              AND a1.fecha_hora = a2.fecha_hora 
                              AND a1.id_caso < a2.id_caso
            JOIN sala s ON a1.id_sala = s.id_sala
            JOIN caso c1 ON a1.id_caso = c1.id_caso
            JOIN caso c2 ON a2.id_caso = c2.id_caso
            ORDER BY a1.fecha_hora
        """)
        return jsonify({'conflictos': serialize_rows(rows), 'total': len(rows)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/reportes/abogados_casos_proceso')
def reporte_abogados_proceso():
    """Cursor 3: Abogados con casos en proceso"""
    try:
        rows = query_db("""
            SELECT p.primer_nombre || ' ' || p.paterno AS nombre_abogado,
                   a.nro_matricula, c.nro_caso, ce.descripcion AS estado_caso,
                   ct.descripcion as tipo_caso
            FROM abogado a
            JOIN persona p ON a.id_persona = p.id_persona
            JOIN defiende d ON a.id_persona = d.id_persona
            JOIN caso c ON d.id_caso = c.id_caso
            JOIN cat_estado_caso ce ON c.id_estado_caso = ce.id_estado_caso
            JOIN cat_tipo_caso ct ON c.id_tipo_caso = ct.id_tipo_caso
            WHERE ce.descripcion = 'En proceso'
            ORDER BY p.paterno, c.nro_caso
        """)
        # Agrupar por abogado
        abogados = {}
        for r in rows:
            nombre = r['nombre_abogado']
            if nombre not in abogados:
                abogados[nombre] = {'nombre': nombre, 'matricula': r['nro_matricula'], 'casos': [], 'total': 0}
            abogados[nombre]['casos'].append(serialize_row(r))
            abogados[nombre]['total'] += 1
        return jsonify({'abogados': list(abogados.values()), 'total_registros': len(rows)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/reportes/casos_estancados')
def reporte_casos_estancados():
    """Cursor 4: Casos sin movimiento en 60 días"""
    try:
        rows = query_db("""
            SELECT c.nro_caso, p.primer_nombre || ' ' || p.paterno AS nombre_juez,
                   c.fecha_inic, ct.descripcion as tipo_caso,
                   MAX(a.fecha_hora) AS ultima_audiencia,
                   CASE WHEN MAX(a.fecha_hora) IS NULL THEN 'NUNCA tuvo audiencia'
                        ELSE EXTRACT(DAY FROM CURRENT_DATE - MAX(a.fecha_hora)::date)::text || ' días sin movimiento'
                   END as situacion
            FROM caso c
            JOIN juez j ON c.id_juez = j.id_persona
            JOIN persona p ON j.id_persona = p.id_persona
            LEFT JOIN audiencia a ON c.id_caso = a.id_caso
            JOIN cat_estado_caso ce ON c.id_estado_caso = ce.id_estado_caso
            JOIN cat_tipo_caso ct ON c.id_tipo_caso = ct.id_tipo_caso
            WHERE ce.descripcion = 'En proceso'
            GROUP BY c.nro_caso, p.primer_nombre, p.paterno, c.fecha_inic, ct.descripcion
            HAVING MAX(a.fecha_hora) IS NULL 
               OR MAX(a.fecha_hora) < (CURRENT_DATE - INTERVAL '60 days')
            ORDER BY ultima_audiencia ASC NULLS FIRST
        """)
        return jsonify({'casos': serialize_rows(rows), 'total': len(rows)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/reportes/documentos_por_resolucion')
def reporte_docs_resolucion():
    """Cursor 5: Documentos por tipo de resolución"""
    try:
        rows = query_db("""
            SELECT tr.descripcion as tipo_res, COUNT(d.id_documento) as cantidad
            FROM cat_tipo_resolucion tr
            LEFT JOIN resolucion r ON tr.id_tipo_resolucion = r.id_tipo_resolucion
            LEFT JOIN documento d ON r.id_resolucion = d.id_resolucion
            GROUP BY tr.descripcion
            ORDER BY cantidad DESC
        """)
        return jsonify({'rows': rows, 'total': sum(r['cantidad'] for r in rows)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/reportes/expedientes')
def reporte_expedientes():
    """Reporte completo de expedientes"""
    try:
        rows = query_db("""
            SELECT e.nro_expediente, e.fecha_apertura,
                   c.nro_caso, ct.descripcion as tipo_caso,
                   ce.descripcion as estado,
                   p.primer_nombre || ' ' || p.paterno as nombre_juez,
                   (SELECT COUNT(*) FROM resolucion r WHERE r.id_caso=c.id_caso) as resoluciones,
                   (SELECT COUNT(*) FROM audiencia a WHERE a.id_caso=c.id_caso) as audiencias,
                   (SELECT COUNT(*) FROM documento d JOIN resolucion r ON d.id_resolucion=r.id_resolucion WHERE r.id_caso=c.id_caso) as documentos
            FROM expediente e
            JOIN caso c ON e.id_caso = c.id_caso
            JOIN cat_tipo_caso ct ON c.id_tipo_caso = ct.id_tipo_caso
            JOIN cat_estado_caso ce ON c.id_estado_caso = ce.id_estado_caso
            LEFT JOIN juez j ON c.id_juez = j.id_persona
            LEFT JOIN persona p ON j.id_persona = p.id_persona
            ORDER BY e.fecha_apertura DESC
        """)
        return jsonify(serialize_rows(rows))
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# =====================================================
# MÓDULO: EXPEDIENTES
# =====================================================
@app.route('/expedientes')
def expedientes():
    return render_template('expedientes.html')

# =====================================================
# MÓDULO: AUDIENCIAS PAGE
# =====================================================
@app.route('/audiencias')
def audiencias_page():
    return render_template('audiencias.html')

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
