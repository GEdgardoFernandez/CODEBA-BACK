# ──────────────────────────────────────────────
# routes/disciplinas.py
# ──────────────────────────────────────────────
from flask import Blueprint, jsonify
from config.database import db
from models.disciplina import Disciplina
from middlewares.auth_middleware import token_required
from flask_cors import cross_origin 

disciplinas_bp = Blueprint('disciplinas', __name__, url_prefix='/disciplinas')

@disciplinas_bp.route('/', methods=['GET'])
@cross_origin()
@token_required  # Protegido con tu token de sesión
def obtener_todas_las_disciplinas():
    try:
        # Traemos todas las disciplinas de la base de datos
        lista_disciplinas = Disciplina.query.all()
        
        # Las convertimos a diccionario usando el método to_dict() que creamos antes
        return jsonify([d.to_dict() for d in lista_disciplinas]), 200
        
    except Exception as e:
        print(f"❌ Error al obtener disciplinas: {str(e)}")
        return jsonify({"error": f"Error en el servidor: {str(e)}"}), 500