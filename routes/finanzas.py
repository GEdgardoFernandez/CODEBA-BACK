# ──────────────────────────────────────────────
# routes/finanzas.py — Conectado a la tabla Cuotas
# ──────────────────────────────────────────────
from flask import Blueprint, request, jsonify, g
from config.database import db
from middlewares.auth_middleware import token_required, roles_allowed
from models.cuota import Cuota
from models.socio import Socio
from sqlalchemy import func
from datetime import date
from models.socio import EstadoSocio

finanzas_bp = Blueprint('finanzas', __name__, url_prefix='/finanzas')


# 📊 RUTA RAÍZ (Evolucionada para detectar morosos reales desde la tabla Socios)
@finanzas_bp.route('', methods=['GET'])
@token_required
@roles_allowed(['admin'])
def obtener_finanzas_raiz():
    try:
        # 1. Caja Mensual: Suma total de lo recaudado
        total_recaudado = db.session.query(func.sum(Cuota.monto))\
            .filter(Cuota.estado == 'pagado').scalar() or 0
        
        # 2. Cuotas Pagadas: Cantidad de registros exitosos en la tabla cuotas
        cuotas_pagadas = db.session.query(func.count(Cuota.id))\
            .filter(Cuota.estado == 'pagado').scalar() or 0
        
        # 3. 🚀 CUOTAS PENDIENTES: Contamos directamente los socios vencidos/bloqueados
        # (Usamos 'DENEGADO' basándonos en el estado que maneja tu Modal al restringir accesos)
        cuotas_pendientes = db.session.query(func.count(Socio.id))\
            .filter(Socio.estado_dinamico == EstadoSocio.DENEGADO).scalar() or 0
        
        # 💡 NOTA: Si en tu base de datos el estado de la tabla socios se guarda 
        # con la palabra exacta 'vencido' o 'Vencida', simplemente cambiá 'DENEGADO' por ese string.

        # 4. Cálculo de totales y tasas métricas
        total_cuotas = cuotas_pagadas + cuotas_pendientes
        
        tasa_morosidad = 0
        if total_cuotas > 0:
            tasa_morosidad = round((cuotas_pendientes / total_cuotas) * 100, 1)
        
        distribucion_dinamica = f"Pagadas: {cuotas_pagadas} | Pendientes: {cuotas_pendientes}"

        return jsonify({
            "caja_mensual": float(total_recaudado),
            "distribucion": distribucion_dinamica,
            "tasa_morosidad": f"{tasa_morosidad}%"
        }), 200

    except Exception as e:
        print(f"❌ Error en GET /finanzas (raiz): {str(e)}")
        return jsonify({"error": f"Error al calcular finanzas: {str(e)}"}), 500


# ➕ REGISTRAR PAGO (Evolucionado para soportar múltiples tipos de pago)
@finanzas_bp.route('/pagos/registrar', methods=['POST'])
@token_required
@roles_allowed(['admin', 'recepcionista'])
def registrar_pago():
    pago_data = request.get_json()
    cuota_id = pago_data.get("cuota_id")
    socio_id = pago_data.get("socio_id")
    monto_pagado = pago_data.get("monto", 14000)
    
    # 🚀 CORRECCIÓN: .strip() en lugar de .trim() para limpiar espacios vacíos en Python
    tipo_pago = pago_data.get("tipo_pago", "efectivo").lower().strip()
    
    try:
        cuota = None
        
        # Buscamos la cuota
        if cuota_id:
            cuota = Cuota.query.get(cuota_id)
        elif socio_id:
            cuota = Cuota.query.filter_by(socio_id=socio_id, estado='pendiente').first()
            if not cuota:
                cuota = Cuota.query.filter_by(socio_id=socio_id).order_by(Cuota.id.desc()).first()
        
        # Si el socio no tenía historial de cuotas, la creamos desde cero
        if not cuota:
            if socio_id:
                print(f"ℹ️ Creando primera cuota histórica para socio {socio_id} con tipo: {tipo_pago}")
                cuota = Cuota(
                    socio_id=socio_id,
                    monto=monto_pagado,
                    estado='pagado',
                    tipo_pago=tipo_pago, # Guardamos el tipo de pago dinámico
                    fecha_pago=date.today(),
                    registrado_por=g.current_user.get("username", "Admin")
                )
                db.session.add(cuota)
            else:
                return jsonify({"error": "No se proporcionó un socio_id o cuota_id válido."}), 400
        else:
            # Si la cuota ya existía, actualizamos sus valores de pago
            cuota.estado = 'pagado' 
            cuota.monto = monto_pagado
            cuota.tipo_pago = tipo_pago # Actualizamos el tipo de pago dinámico
            cuota.fecha_pago = date.today()
            cuota.registrado_por = g.current_user.get("username", "Admin")

        db.session.commit()
        return jsonify({"status": "Pago registrar con éxito", "cuota_id": cuota.id}), 201

    except Exception as e:
        db.session.rollback()
        print(f"❌ Error en POST /pagos/registrar: {str(e)}")
        return jsonify({"error": f"Error al procesar el pago: {str(e)}"}), 500


# 📈 RECAUDACIÓN GLOBAL (Agrupado por mes)
@finanzas_bp.route('/recaudacion-global', methods=['GET'])
@token_required
@roles_allowed(['admin'])
def obtener_recaudacion_global():
    try:
        # 🚀 CORRECCIÓN: Cambiado 'Pagado' a 'pagado' en minúscula para sincronizar con Supabase
        recaudacion_por_mes = db.session.query(
            Cuota.mes, 
            func.sum(Cuota.monto)
        ).filter(Cuota.estado == 'pagado').group_by(Cuota.mes).all()
        
        # Formateamos el resultado como un diccionario limpio: {"Enero": 15000.00, "Febrero": 18500.00}
        datos_formateados = {mes: float(total) for mes, total in recaudacion_por_mes if mes}
        
        return jsonify({
            "modulo": "Reporte Financiero Centralizado", 
            "datos": datos_formateados
        }), 200

    except Exception as e:
        print(f"❌ Error en recaudación global: {str(e)}")
        # 🚀 CORRECCIÓN: Código de estado corregido de 5004 a 500
        return jsonify({"error": f"Error en recaudación global: {str(e)}"}), 500