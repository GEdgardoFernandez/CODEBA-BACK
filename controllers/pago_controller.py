# ──────────────────────────────────────────────
# controllers/pago_controller.py
# Controlador de pagos y finanzas
# Maneja todas las operaciones de pagos:
# - Registrar un pago nuevo
# - Ver historial de pagos de un socio
# - Resumen financiero por club y total
# ──────────────────────────────────────────────

from flask import Blueprint, jsonify, request
from config.database import db
from models.cuota import Cuota
from models.socio import Socio
from datetime import date

# ─────── blueprint ───────
pago_bp = Blueprint('pagos', __name__)

# ── GET /pagos/socio/<id> ────────────────────
# Devuelve el historial de pagos de un socio
@pago_bp.route('/pagos/socio/<int:socio_id>', methods=['GET'])
def get_pagos_socio(socio_id):
    try:
        socio = Socio.query.get(socio_id)
        if not socio:
            return jsonify({"error": "Socio no encontrado"}), 404
        pagos = Cuota.query.filter_by(socio_id=socio_id).all()
        return jsonify([p.to_dict() for p in pagos]), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ── POST /pagos ──────────────────────────────
# Registra un pago nuevo
# Actualiza el estado del socio automáticamente
@pago_bp.route('/pagos', methods=['POST'])
def registrar_pago():
    try:
        datos = request.json

        # Verificamos que el socio existe
        socio = Socio.query.get(datos['socio_id'])
        if not socio:
            return jsonify({"error": "Socio no encontrado"}), 404

        # Creamos el registro del pago
        nuevo_pago = Cuota(
            socio_id=datos['socio_id'],
            monto=datos['monto'],
            fecha_pago=date.today(),
            mes=datos.get('mes'),
            estado='pagado',
            registrado_por=datos.get('registrado_por')
        )

        # Actualizamos la fecha de vencimiento del socio
        # y recalculamos su estado automáticamente
        # Actualizamos la fecha de vencimiento y el estado
        if datos.get('fecha_vencimiento'):
            from datetime import datetime
            fecha = datos['fecha_vencimiento']
            # Convertimos el texto a fecha si viene como string
            if isinstance(fecha, str):
                fecha = datetime.strptime(fecha, "%Y-%m-%d").date()
            socio.fecha_vencimiento = fecha
            socio.actualizar_estado()

        db.session.add(nuevo_pago)
        db.session.commit()

        return jsonify({
            "mensaje": "Pago registrado correctamente",
            "pago": nuevo_pago.to_dict(),
            "socio": socio.to_dict()
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500

# ── Función interna de resumen ───────────────
# Calcula el resumen financiero de un club
# Se reutiliza en las tres rutas de finanzas
def calcular_resumen(club=None):
    hoy = date.today()

    # Filtramos socios según el club
    if club:
        socios_activos = Socio.query.filter_by(club=club).all()
    else:
        socios_activos = Socio.query.all()

    total_socios = len(socios_activos)

    # Contamos por estado usando estado_dinamico
    habilitados = len([s for s in socios_activos if str(s.estado_dinamico).upper() in ['HABILITADO', 'ESTADOSOCIO.HABILITADO']])
    suspendidos = len([s for s in socios_activos if str(s.estado_dinamico).upper() in ['SUSPENDIDO', 'ESTADOSOCIO.SUSPENDIDO']])
    denegados = len([s for s in socios_activos if str(s.estado_dinamico).upper() in ['DENEGADO', 'ESTADOSOCIO.DENEGADO']])

    # Socios deudores
    deudores = [s for s in socios_activos if str(s.estado_dinamico).upper() not in ['HABILITADO', 'ESTADOSOCIO.HABILITADO']]

    # Total cobrado este mes
    ids_socios = [s.id for s in socios_activos]
    pagos_mes = Cuota.query.filter(
        Cuota.socio_id.in_(ids_socios),
        db.extract('month', Cuota.fecha_vencimiento) == hoy.month,
        db.extract('year', Cuota.fecha_vencimiento) == hoy.year
    ).all()

    total_cobrado = sum(float(p.monto) for p in pagos_mes if p.monto)

    return {
        "total_socios": total_socios,
        "habilitados": habilitados,
        "suspendidos": suspendidos,
        "denegados": denegados,
        "total_cobrado_mes": total_cobrado,
        "deudores": [s.to_dict() for s in deudores]
    }

# ── GET /finanzas/codeva ─────────────────────
# Resumen financiero solo de Codeva
@pago_bp.route('/finanzas/codeva', methods=['GET'])
def finanzas_codeva():
    try:
        resumen = calcular_resumen(club='codeva')
        resumen['club'] = 'Codeva'
        return jsonify(resumen), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ── GET /finanzas/unap ───────────────────────
# Resumen financiero solo de UNAP
@pago_bp.route('/finanzas/unap', methods=['GET'])
def finanzas_unap():
    try:
        resumen = calcular_resumen(club='unap')
        resumen['club'] = 'UNAP'
        return jsonify(resumen), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ── GET /finanzas/total ──────────────────────
# Resumen financiero total — Codeva + UNAP juntos
@pago_bp.route('/finanzas/total', methods=['GET'])
def finanzas_total():
    try:
        resumen = calcular_resumen(club=None)
        resumen['club'] = 'Total'
        return jsonify(resumen), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500