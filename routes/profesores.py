from flask import Blueprint, request, jsonify
from config.database import db
from models.profesor import Profesor
from models.registro_horas import RegistroHoras
from datetime import datetime

# El Blueprint tiene url_prefix='/profesores'
# La ruta base '/' será: http://localhost:5000/profesores/
profesores_bp = Blueprint('profesores_routes', __name__, url_prefix='/profesores')

@profesores_bp.route('/', methods=['POST'])
def crear_profesor():
    # Depuración en consola
    print("--- RECIBIDA PETICIÓN POST EN PROFESORES ---")
    datos = request.json
    print("Datos recibidos:", datos)
    
    if not datos:
        return jsonify({"error": "No se enviaron datos"}), 400

    try:
        nuevo_profesor = Profesor(
            nombre_apellido=datos.get('nombre_apellido'),
            numero_personal=datos.get('numero_personal'),
            dni=datos.get('dni'),
            disciplina_id=datos.get('disciplina_id')
        )
        db.session.add(nuevo_profesor)
        db.session.commit()
        return jsonify({"mensaje": "Profesor creado con éxito"}), 201
    except Exception as e:
        db.session.rollback()
        # Log del error en el servidor
        print("Error en backend:", str(e))
        return jsonify({"error": str(e)}), 400

@profesores_bp.route('/marcar', methods=['POST'])
def marcar_asistencia():
    # ... (Tu lógica de asistencia se mantiene igual, está correcta)
    datos = request.json
    numero_personal = datos.get('numero_personal')
    accion = datos.get('accion')

    profesor = Profesor.query.filter_by(numero_personal=numero_personal).first()
    if not profesor:
        return jsonify({"error": "Número de personal no encontrado"}), 404

    try:
        if accion == 'ingreso':
            ingreso_pendiente = RegistroHoras.query.filter_by(
                profesor_id=profesor.id, hora_salida=None
            ).first()
            
            if ingreso_pendiente:
                return jsonify({"error": "Ya tiene un ingreso pendiente"}), 400

            nuevo_registro = RegistroHoras(profesor_id=profesor.id, hora_ingreso=datetime.utcnow())
            db.session.add(nuevo_registro)
            db.session.commit()
            return jsonify({"mensaje": f"Bienvenido {profesor.nombre_apellido}", "tipo": "success"}), 201

        elif accion == 'salida':
            registro = RegistroHoras.query.filter_by(
                profesor_id=profesor.id, hora_salida=None
            ).order_by(RegistroHoras.hora_ingreso.desc()).first()

            if not registro:
                return jsonify({"error": "No se encontró un ingreso activo"}), 400

            registro.hora_salida = datetime.utcnow()
            delta = registro.hora_salida - registro.hora_ingreso
            registro.horas_totales = round(delta.total_seconds() / 3600, 2)
            
            db.session.commit()
            return jsonify({"mensaje": f"Hasta luego {profesor.nombre_apellido}", "tipo": "success"}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500