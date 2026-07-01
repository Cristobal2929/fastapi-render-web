from gradio_theme_fenix import apply_fenix_theme, FENIX_CSS, fenix_header, fenix_footer
# -*- coding: utf-8 -*-
import os
import random
import string
from datetime import datetime

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import (Column, DateTime, Float, ForeignKey, Integer, String,
                        create_engine, Enum)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship

# ----------------------------------------------------------------------
# Database setup
# ----------------------------------------------------------------------
DATABASE_URL = "sqlite:///./app.db"
engine = create_engine(
    DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ----------------------------------------------------------------------
# Models
# ----------------------------------------------------------------------
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String, nullable=False)
    apellidos = Column(String, nullable=False)
    telefono = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False)
    password_hash = Column(String, nullable=False)
    codigo_referido = Column(String, unique=True, nullable=False, index=True)
    rol = Column(String, default="referido", nullable=False)  # referido|admin
    fecha_registro = Column(DateTime, default=datetime.utcnow)

    referidos = relationship("Referido", back_populates="usuario")
    comisiones = relationship("Comision", back_populates="usuario")


class Referido(Base):
    __tablename__ = "referidos"

    id = Column(Integer, primary_key=True, index=True)
    usuario_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    nombre_restaurante = Column(String, nullable=False)
    contacto = Column(String, nullable=False)
    estado = Column(
        String, default="contactado", nullable=False
    )  # contactado|en_demo|cerrado|perdido
    fecha_creado = Column(DateTime, default=datetime.utcnow)
    fecha_cerrado = Column(DateTime, nullable=True)

    usuario = relationship("User", back_populates="referidos")
    comisiones = relationship("Comision", back_populates="referido")


class Comision(Base):
    __tablename__ = "comisiones"

    id = Column(Integer, primary_key=True, index=True)
    usuario_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    referido_id = Column(Integer, ForeignKey("referidos.id"), nullable=False)
    monto = Column(Float, default=50.0, nullable=False)
    estado_pago = Column(String, default="pendiente", nullable=False)  # pendiente|pagado
    fecha_pago = Column(DateTime, nullable=True)

    usuario = relationship("User", back_populates="comisiones")
    referido = relationship("Referido", back_populates="comisiones")


# ----------------------------------------------------------------------
# Create tables if they do not exist
# ----------------------------------------------------------------------
Base.metadata.create_all(bind=engine)


# ----------------------------------------------------------------------
# FastAPI app
# ----------------------------------------------------------------------
app = FastAPI()


def generate_codigo():
    """Generate a unique codigo_referido like FNX-1234."""
    while True:
        suffix = "".join(random.choices(string.digits, k=4))
        code = f"FNX-{suffix}"
        db = SessionLocal()
        exists = db.query(User).filter(User.codigo_referido == code).first()
        db.close()
        if not exists:
            return code


# ----------------------------------------------------------------------
# Helper to render the main page
# ----------------------------------------------------------------------
def render_main_page(request: Request):
    db = SessionLocal()
    users = db.query(User).order_by(User.id.desc()).all()
    referidos = db.query(Referido).order_by(Referido.id.desc()).all()
    comisiones = db.query(Comision).order_by(Comision.id.desc()).all()

    total_users = len(users)
    total_comisiones = len(comisiones)
    total_pending = sum(c.monto for c in comisiones if c.estado_pago == "pendiente")
    total_paid = sum(c.monto for c in comisiones if c.estado_pago == "pagado")

    # Build HTML
    html = f"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Panel de Referidos y Comisiones</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
    body {{font-family:Arial,Helvetica,sans-serif;margin:0;padding:0;background:#f4f4f4;}}
    .container {{max-width:1200px;margin:auto;padding:20px;}}
    h2 {{color:#333;}}
    form {{background:#fff;padding:15px;margin-bottom:20px;border-radius:5px;box-shadow:0 2px 4px rgba(0,0,0,0.1);}}
    input, select {{width:100%;padding:8px;margin:5px 0 10px;border:1px solid #ccc;border-radius:4px;}}
    button {{background:#28a745;color:#fff;padding:10px 15px;border:none;border-radius:4px;cursor:pointer;}}
    button:hover {{background:#218838;}}
    table {{width:100%;border-collapse:collapse;background:#fff;margin-bottom:20px;}}
    th, td {{padding:10px;border:1px solid #ddd;text-align:left;}}
    th {{background:#f8f8f8;}}
    @media (max-width:600px) {{
        table, thead, tbody, th, td, tr {{display:block;}}
        th {{position:absolute;top:-9999px;left:-9999px;}}
        td {{border:none;position:relative;padding-left:50%;}}
        td:before {{
            position:absolute;top:10px;left:10px;width:45%;padding-right:10px;
            white-space:nowrap;font-weight:bold;
        }}
        td:nth-of-type(1):before {{content:"ID";}}
        td:nth-of-type(2):before {{content:"Nombre";}}
        td:nth-of-type(3):before {{content:"Apellidos";}}
        td:nth-of-type(4):before {{content:"Telefono";}}
        td:nth-of-type(5):before {{content:"Email";}}
        td:nth-of-type(6):before {{content:"Codigo Referido";}}
        td:nth-of-type(7):before {{content:"Rol";}}
        td:nth-of-type(8):before {{content:"Fecha Registro";}}
    }}
</style>
</head>
<body>
<div class="container">
    <h1>Panel de Referidos y Comisiones</h1>

    <!-- USER FORM -->
    <h2>Crear Usuario</h2>
    <form action="/add_user" method="post">
        <input type="text" name="nombre" placeholder="Nombre" required>
        <input type="text" name="apellidos" placeholder="Apellidos" required>
        <input type="text" name="telefono" placeholder="Telefono" required>
        <input type="email" name="email" placeholder="Email" required>
        <input type="password" name="password_hash" placeholder="Password (hash)" required>
        <select name="rol">
            <option value="referido">Referido</option>
            <option value="admin">Admin</option>
        </select>
        <button type="submit">Crear Usuario</button>
    </form>

    <!-- USER LIST -->
    <h2>Usuarios ({total_users})</h2>
    <table>
        <thead>
            <tr>
                <th>ID</th><th>Nombre</th><th>Apellidos</th><th>Telefono</th>
                <th>Email</th><th>Codigo Referido</th><th>Rol</th><th>Fecha Registro</th>
            </tr>
        </thead>
        <tbody>
    """
    for u in users:
        html += f"""
            <tr>
                <td>{u.id}</td>
                <td>{u.nombre}</td>
                <td>{u.apellidos}</td>
                <td>{u.telefono}</td>
                <td>{u.email}</td>
                <td>{u.codigo_referido}</td>
                <td>{u.rol}</td>
                <td>{u.fecha_registro.strftime('%Y-%m-%d %H:%M')}</td>
            </tr>
        """
    html += """
        </tbody>
    </table>

    <!-- REFERIDO FORM -->
    <h2>Crear Referido</h2>
    <form action="/add_referido" method="post">
        <select name="usuario_id" required>
            <option value="">Selecciona Usuario</option>
    """
    for u in users:
        html += f'<option value="{u.id}">{u.nombre} {u.apellidos} ({u.codigo_referido})</option>'
    html += """
        </select>
        <input type="text" name="nombre_restaurante" placeholder="Nombre del Restaurante" required>
        <input type="text" name="contacto" placeholder="Contacto" required>
        <select name="estado">
            <option value="contactado">Contactado</option>
            <option value="en_demo">En Demo</option>
            <option value="cerrado">Cerrado</option>
            <option value="perdido">Perdido</option>
        </select>
        <button type="submit">Crear Referido</button>
    </form>

    <!-- REFERIDO LIST -->
    <h2>Referidos ({len(referidos)})</h2>
    <table>
        <thead>
            <tr>
                <th>ID</th><th>Usuario ID</th><th>Restaurante</th><th>Contacto</th>
                <th>Estado</th><th>Creado</th><th>Cerrado</th>
            </tr>
        </thead>
        <tbody>
    """
    for r in referidos:
        fecha_cerrado = r.fecha_cerrado.strftime('%Y-%m-%d') if r.fecha_cerrado else ''
        html += f"""
            <tr>
                <td>{r.id}</td>
                <td>{r.usuario_id}</td>
                <td>{r.nombre_restaurante}</td>
                <td>{r.contacto}</td>
                <td>{r.estado}</td>
                <td>{r.fecha_creado.strftime('%Y-%m-%d')}</td>
                <td>{fecha_cerrado}</td>
            </tr>
        """
    html += """
        </tbody>
    </table>

    <!-- COMISION FORM -->
    <h2>Crear Comisión</h2>
    <form action="/add_comision" method="post">
        <select name="usuario_id" required>
            <option value="">Selecciona Usuario</option>
    """
    for u in users:
        html += f'<option value="{u.id}">{u.nombre} {u.apellidos}</option>'
    html += """
        </select>
        <select name="referido_id" required>
            <option value="">Selecciona Referido</option>
    """
    for r in referidos:
        html += f'<option value="{r.id}">{r.nombre_restaurante} (ID {r.id})</option>'
    html += """
        </select>
        <input type="number" step="0.01" name="monto" placeholder="Monto (default 50.0)" value="50.0">
        <select name="estado_pago">
            <option value="pendiente">Pendiente</option>
            <option value="pagado">Pagado</option>
        </select>
        <button type="submit">Crear Comisión</button>
    </form>

    <!-- COMISION LIST -->
    <h2>Comisiones ({total_comisiones})</h2>
    <table>
        <thead>
            <tr>
                <th>ID</th><th>Usuario ID</th><th>Referido ID</th><th>Monto</th>
                <th>Estado Pago</th><th>Fecha Pago</th>
            </tr>
        </thead>
        <tbody>
    """
    for c in comisiones:
        fecha_pago = c.fecha_pago.strftime('%Y-%m-%d') if c.fecha_pago else ''
        html += f"""
            <tr>
                <td>{c.id}</td>
                <td>{c.usuario_id}</td>
                <td>{c.referido_id}</td>
                <td>{c.monto:.2f}</td>
                <td>{c.estado_pago}</td>
                <td>{fecha_pago}</td>
            </tr>
        """
    html += f"""
        </tbody>
    </table>

    <h3>Resumen de Pagos</h3>
    <p>Total Pendiente: <strong>${total_pending:.2f}</strong></p>
    <p>Total Pagado: <strong>${total_paid:.2f}</strong></p>

</div>
</body>
</html>
"""
    db.close()
    return HTMLResponse(content=html)


# ----------------------------------------------------------------------
# Routes
# ----------------------------------------------------------------------
@app.get("/", response_class=HTMLResponse)
def read_root(request: Request):
    return render_main_page(request)


@app.post("/add_user")
def add_user(
    nombre: str = Form(...),
    apellidos: str = Form(...),
    telefono: str = Form(...),
    email: str = Form(...),
    password_hash: str = Form(...),
    rol: str = Form("referido"),
):
    db = SessionLocal()
    codigo = generate_codigo()
    new_user = User(
        nombre=nombre,
        apellidos=apellidos,
        telefono=telefono,
        email=email,
        password_hash=password_hash,
        codigo_referido=codigo,
        rol=rol,
    )
    db.add(new_user)
    db.commit()
    db.close()
    return RedirectResponse(url="/", status_code=303)


@app.post("/add_referido")
def add_referido(
    usuario_id: int = Form(...),
    nombre_restaurante: str = Form(...),
    contacto: str = Form(...),
    estado: str = Form("contactado"),
):
    db = SessionLocal()
    new_ref = Referido(
        usuario_id=usuario_id,
        nombre_restaurante=nombre_restaurante,
        contacto=contacto,
        estado=estado,
    )
    db.add(new_ref)
    db.commit()
    db.close()
    return RedirectResponse(url="/", status_code=303)


@app.post("/add_comision")
def add_comision(
    usuario_id: int = Form(...),
    referido_id: int = Form(...),
    monto: float = Form(50.0),
    estado_pago: str = Form("pendiente"),
):
    db = SessionLocal()
    new_com = Comision(
        usuario_id=usuario_id,
        referido_id=referido_id,
        monto=monto,
        estado_pago=estado_pago,
        fecha_pago=datetime.utcnow() if estado_pago == "pagado" else None,
    )
    db.add(new_com)
    db.commit()
    db.close()
    return RedirectResponse(url="/", status_code=303)


# ----------------------------------------------------------------------
# Run with uvicorn (Render will use this entrypoint)
# ----------------------------------------------------------------------
if __name__ == "__main__":
    import os, uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))