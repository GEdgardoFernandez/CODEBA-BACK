from config.database import db
import enum

class EstadoSocio(enum.Enum):
    HABILITADO = "HABILITADO"
    SUSPENDIDO = "SUSPENDIDO"
    DENEGADO = "DENEGADO"

class Socio(db.Model):
    __tablename__ = 'socios'
    
    id = db.Column(db.Integer, primary_key=True)
    numero_socio = db.Column(db.String(50), unique=True, nullable=False)
    
    # 🌟 CORREGIDO: Quitamos 'nombre' para que busque directamente 'nombre_apellido' en Supabase
    nombre_apellido = db.Column(db.String(150), nullable=False) 
    
    dni = db.Column(db.String(20), unique=True, nullable=False)
    fecha_nacimiento = db.Column(db.Date, nullable=False)
    fecha_vencimiento = db.Column(db.Date, nullable=False)
    foto_url = db.Column(db.String(255), nullable=True)
    codigo_qr = db.Column(db.String(100), unique=True, nullable=True) 
    email = db.Column(db.String(100), nullable=True)
    telefono = db.Column(db.String(50), nullable=True)
    estado_dinamico = db.Column(db.Enum(EstadoSocio, native_enum=False), default=EstadoSocio.HABILITADO, nullable=True)
    
    # 🌟 CORREGIDO: Se unificó en una sola declaración obligatoria (codeba / unap)
    club = db.Column(db.String(50), default="CODEBA", nullable=False) 
    rama = db.Column(db.String(50), nullable=True)
    tipo_socio = db.Column(db.String(50), default="REGULAR", nullable=False) # REGULAR, STAFF, CORTESIA
    apto_medico = db.Column(db.Boolean, default=False)
    apto_comportamiento = db.Column(db.Boolean, default=False)
    
    # 🔗 RELACIÓN CLAVE: ID de la variante/categoría de la tabla disciplinas
    disciplina_id = db.Column(db.Integer, db.ForeignKey('disciplinas.id'), nullable=True)
    
    # Relación bidireccional limpia para hacer consultas cruzadas fácilmente
    disciplina = db.relationship('Disciplina', backref='socios')

    def to_dict(self):
        # 🛡️ CONTROL SEGURO: Evita que el backend explote si el campo es NULL o un texto plano en registros viejos
        estado = "HABILITADO"
        if self.estado_dinamico:
            estado = self.estado_dinamico.value if hasattr(self.estado_dinamico, 'value') else str(self.estado_dinamico)

        return {
            "id": self.id,
            "numero_socio": self.numero_socio,
            "nombre_apellido": self.nombre_apellido,
            "dni": self.dni,
            "fecha_nacimiento": str(self.fecha_nacimiento) if self.fecha_nacimiento else None,
            "fecha_vencimiento": str(self.fecha_vencimiento) if self.fecha_vencimiento else None,
            "foto_url": self.foto_url,
            "codigo_qr": self.codigo_qr,
            "email": self.email,
            "telefono": self.telefono,
            "estado_dinamico": estado, 
            "club": self.club if self.club else "CODEBA", 
            "tipo_socio": self.tipo_socio if self.tipo_socio else "REGULAR", 
            "disciplina_id": self.disciplina_id,
            "apto_medico": bool(self.apto_medico),
            "apto_comportamiento": bool(self.apto_comportamiento)
        }