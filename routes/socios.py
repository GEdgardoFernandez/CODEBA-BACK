import uuid
import base64
from flask import Blueprint, request, jsonify
from config.database import db
from models.socio import Socio, EstadoSocio
from models.disciplina import Disciplina
from models.cuota import Cuota, TipoCuota, EstadoCuota
from models.ingreso import Ingreso
from datetime import datetime, timedelta
from config.supabase import supabase_client

# 🌟 IMPORTANTE: Importa tu cliente de Supabase inicializado aquí
# Ejemplo: from config.supabase import supabase_client

socios_bp = Blueprint('socios', __name__, url_prefix='/socios')

# 👁️ Ruta para listar todos los socios
@socios_bp.route('/', methods=['GET'])
def obtener_todos_los_socios():
    try:
        lista_socios = Socio.query.all()
        return jsonify([socio.to_dict() for socio in lista_socios]), 200
    except Exception as e:
        import traceback
        print("\n❌ ─── ERROR REAL EN GET /SOCIOS/ ───")
        traceback.print_exc()
        print("────────────────────────────────────────\n")
        return jsonify({"error": f"Error al obtener el listado de socios: {str(e)}"}), 500


# 🌟 Ruta para registrar un nuevo socio (Con soporte para Fotos de Webcam + Supabase)
@socios_bp.route('/', methods=['POST'])
def registrar_socio():
    datos = request.json
    if not datos:
        return jsonify({"error": "No se recibieron datos"}), 400
    
    id_disciplina = datos.get('disciplina_id')
    disciplina_db = Disciplina.query.get(id_disciplina)
    
    if not disciplina_db:
        return jsonify({"error": "La categoría o plan seleccionado no es válido"}), 400

    # 🛡️ Validación segura de la fecha de nacimiento
    fecha_nacimiento_str = datos.get('fecha_nacimiento')
    if not fecha_nacimiento_str:
        return jsonify({"error": "La fecha de nacimiento es obligatoria"}), 400
        
    try:
        fecha_nacimiento_valida = datetime.strptime(fecha_nacimiento_str, '%Y-%m-%d').date()
    except ValueError:
        return jsonify({"error": "El formato de fecha de nacimiento debe ser YYYY-MM-DD"}), 400

    # 📷 PROCESAMIENTO DE IMAGEN (WEBCAM BASE64 -> SUPABASE STORAGE)
    foto_base64 = datos.get('foto_url')
    url_final_foto = "https://tu-dominio.com/default-avatar.png"  # Fallback por defecto

    if foto_base64 and foto_base64.startswith('data:image'):
        try:
            # Desestructuramos el string base64
            encabezado, datos_imagen = foto_base64.split(',', 1)
            archivo_binario = base64.b64decode(datos_imagen)
            
            # Generamos un path único en el bucket usando el DNI y un UUID
            dni_socio = datos.get('dni', 'sin_dni')
            nombre_archivo = f"socios/{dni_socio}_{uuid.uuid4().hex}.jpg"
            
            # Subimos el binario al bucket 'fotos-carnet' (Debe ser público en Supabase)
            bucket_name = "fotos-carnet"
            supabase_client.storage.from_(bucket_name).upload(
                path=nombre_archivo,
                file=archivo_binario,
                file_options={"content-type": "image/jpeg"}
            )
            
            # Obtenemos la URL pública final
            url_final_foto = supabase_client.storage.from_(bucket_name).get_public_url(nombre_archivo)
            
        except Exception as img_err:
            print(f"\n⚠️ Error procesando la imagen de la webcam: {str(img_err)}")
            # Decidimos continuar para no romper el registro si falla la foto, o puedes retornar un 500 si es obligatoria.

    elif foto_base64:
        # Si ya viene una URL limpia en lugar de un Base64, la respetamos
        url_final_foto = foto_base64

    try:
        nuevo_socio = Socio(
            numero_socio=datos.get('numero_socio'),
            nombre_apellido=datos.get('nombre'), 
            dni=datos.get('dni'),
            fecha_nacimiento=fecha_nacimiento_valida,
            fecha_vencimiento=datos.get('fecha_vencimiento'),
            foto_url=url_final_foto,  # 🌟 GUARDAMOS LA URL GENERADA
            email=datos.get('email'),
            telefono=datos.get('telefono'),
            club=datos.get('club'),
            rama=datos.get('rama'),
            tipo_socio=datos.get('tipo_socio', 'REGULAR'),
            apto_medico=datos.get('apto_medico', False),
            apto_comportamiento=datos.get('apto_comportamiento', False),
            disciplina_id=disciplina_db.id, 
            disciplina=disciplina_db, 
            estado_dinamico=EstadoSocio.HABILITADO
        )
        
        db.session.add(nuevo_socio)
        db.session.flush() 

        hoy = datetime.now()
        cuota_inicial = Cuota(
            socio_id=nuevo_socio.id,
            tipo_cuota=TipoCuota.MENSUAL_SOCIO,
            monto=disciplina_db.monto, 
            estado=EstadoCuota.ADEUDADO,
            fecha_vencimiento=(hoy + timedelta(days=10)).date(), 
            mes=hoy.strftime("%B %Y") 
        )
        
        db.session.add(cuota_inicial)
        db.session.commit() 

        return jsonify({"mensaje": "Socio inscrito y cuota inicial generada con éxito", "socio": nuevo_socio.to_dict()}), 201

    except Exception as e:
        db.session.rollback()
        import traceback
        print("\n❌ ─── ERROR REAL EN POST /SOCIOS/ ───")
        traceback.print_exc()
        print("────────────────────────────────────────\n")
        return jsonify({"error": f"Error al procesar la inscripción: {str(e)}"}), 500


@socios_bp.route('/verificar/<dni>', methods=['GET'])
def verificar_socio(dni):
    try:
        socio = Socio.query.filter_by(dni=dni).first()
        if not socio:
            return jsonify({"habilitado": False, "mensaje": "Socio no registrado en el sistema."}), 404
        
        estado_str = socio.estado_dinamico.name if hasattr(socio.estado_dinamico, 'name') else str(socio.estado_dinamico)
        estado_normalizado = estado_str.upper().strip()

        cuota_al_dia = estado_normalizado in ['HABILITADO', 'AL DIA', 'AL DÍA']
        tiene_apto_medico = bool(socio.apto_medico)
        tiene_apto_comportamiento = bool(socio.apto_comportamiento)

        todo_en_regla = cuota_al_dia and tiene_apto_medico and tiene_apto_comportamiento

        # 🌟 LOGICA AUTOMÁTICA DE REGISTRO DE INGRESO
        # Determinamos el resultado y el motivo
        resultado_ingreso = 'permitido' if todo_en_regla else 'denegado'
        motivos = []
        
        if not todo_en_regla:
            if not cuota_al_dia:
                motivos.append("Posee deuda en su cuota")
            if not tiene_apto_medico:
                motivos.append("Falta presentar Apto Médico")
            if not tiene_apto_comportamiento:
                motivos.append("Falta firmar Apto de Comportamiento")
            
            mensaje_error = f"Ingreso Denegado a {socio.nombre_apellido}. Motivo: {', '.join(motivos)}."
        else:
            mensaje_error = None

        try:
            # 🚀 Insertamos el registro directo en la tabla ingresos
            nuevo_ingreso = Ingreso(
                socio_id=socio.id,
                disciplina=socio.disciplina.nombre if socio.disciplina else "Sin Disciplina", # Extrae el texto de la relación
                metodo_acceso='dni',
                resultado=resultado_ingreso,
                motivo=mensaje_error,
                fecha_hora=datetime.now() # O datetime.utcnow() según manejes el huso horario
            )
            db.session.add(nuevo_ingreso)
            db.session.commit() # Consolidamos el ingreso en la base de datos
            print(f"✅ Ingreso ({resultado_ingreso}) registrado automáticamente para el socio ID {socio.id}")
        except Exception as db_err:
            db.session.rollback()
            print(f"⚠️ Alerta: No se pudo asentar el log de ingreso en la DB: {str(db_err)}")
            # No cortamos el flujo con un return 500 aquí para que la pantalla del club igual le diga al recepcionista si está habilitado o no.

        # Retornos de respuesta originales para el Frontend
        if not todo_en_regla:
            return jsonify({
                "habilitado": False, 
                "mensaje": mensaje_error,
                "socio": socio.to_dict()
            }), 200

        return jsonify({
            "habilitado": True, 
            "mensaje": f"¡Acceso Permitido! Bienvenido, {socio.nombre_apellido}.",
            "socio": socio.to_dict()
        }), 200

    except Exception as e:
        import traceback
        print("\n❌ ─── ERROR EN VERIFICAR SOCIO ───")
        traceback.print_exc()
        return jsonify({"error": f"Error interno al verificar: {str(e)}"}), 500


# 🌟 Ruta para modificar Estado de Cuota y Aptos de un Socio Individual
@socios_bp.route('/<int:socio_id>', methods=['PUT', 'OPTIONS'])
@socios_bp.route('/<int:socio_id>/', methods=['PUT', 'OPTIONS'])
def modificar_socio(socio_id):
    if request.method == 'OPTIONS':
        return '', 200

    try:
        socio = Socio.query.get(socio_id)
        if not socio:
            return jsonify({"error": "Socio no encontrado"}), 404

        datos = request.json
        if not datos:
            return jsonify({"error": "No se proporcionaron datos para actualizar"}), 400

        if 'apto_medico' in datos:
            socio.apto_medico = datos.get('apto_medico')
            
        if 'apto_comportamiento' in datos:
            socio.apto_comportamiento = datos.get('apto_comportamiento')

        if 'estado' in datos:
            nuevo_estado_str = datos.get('estado')
            try:
                if hasattr(EstadoSocio, nuevo_estado_str):
                    socio.estado_dinamico = EstadoSocio[nuevo_estado_str]
                else:
                    socio.estado_dinamico = nuevo_estado_str
            except Exception:
                socio.estado_dinamico = nuevo_estado_str

        db.session.commit()
        return jsonify({
            "mensaje": "Socio actualizado correctamente", 
            "socio": socio.to_dict()
        }), 200
    except Exception as e:
        db.session.rollback()
        import traceback
        print("\n❌ ─── ERROR REAL EN PUT /SOCIOS/<ID> ───")
        traceback.print_exc()
        print("────────────────────────────────────────\n")
        return jsonify({"error": f"Error al actualizar el socio: {str(e)}"}), 500
    

@socios_bp.route('/buscar/<dni>', methods=['GET'])
def verificar_por_dni(dni):
    try:
        socio = Socio.query.filter_by(dni=dni).first()
        if not socio:
            return jsonify({"error": "Socio no encontrado"}), 404
        return jsonify(socio.to_dict()), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500