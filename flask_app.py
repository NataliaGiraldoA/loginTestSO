#!/usr/bin/env python3
from flask import Flask, render_template, request, redirect, url_for, session, flash
import os
import psycopg
import bcrypt
import sys

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(150) NOT NULL UNIQUE,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'user',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
"""


def get_connection():
    dsn = os.environ.get('DATABASE_URL')
    if not dsn:
        print('ERROR: DATABASE_URL no está definido en las variables de entorno.')
        sys.exit(1)
    return psycopg.connect(dsn)


def create_table_if_needed():
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute(CREATE_TABLE_SQL)
    conn.commit()
    conn.close()


def create_app():
    app = Flask(__name__)
    app.secret_key = os.environ.get('SECRET_KEY', 'dev-change-this')

    # Flask 3 removed `before_first_request`; ensure table exists now.
    # Try to run at startup: call synchronously here and also register
    # a before_serving handler when available.
    try:
        create_table_if_needed()
    except Exception as e:
        # don't crash the app at import if DB not reachable; log warning
        print(f"Warning: create_table_if_needed failed at app startup: {e}")

    if hasattr(app, 'before_serving'):
        # register async-compatible startup hook if available
        try:
            @app.before_serving
            async def _startup_async():
                try:
                    create_table_if_needed()
                except Exception:
                    pass
        except Exception:
            # some Flask versions may not accept sync functions here; ignore
            pass

    @app.route('/')
    def index():
        user = None
        if 'user_id' in session:
            user = {'id': session.get('user_id'), 'username': session.get('username')}
        return render_template('index.html', user=user)

    @app.route('/register', methods=['GET', 'POST'])
    def register():
        if request.method == 'POST':
            username = request.form.get('username', '').strip()
            email = request.form.get('email', '').strip()
            password = request.form.get('password', '')
            password2 = request.form.get('password2', '')

            if not username or not email or not password:
                flash('Todos los campos son obligatorios', 'warning')
                return redirect(url_for('register'))
            if password != password2:
                flash('Las contraseñas no coinciden', 'warning')
                return redirect(url_for('register'))

            pw_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
            conn = get_connection()
            try:
                with conn.cursor() as cur:
                    cur.execute('INSERT INTO users (username, email, password_hash, role) VALUES (%s, %s, %s, %s) RETURNING id', (username, email, pw_hash, 'user'))
                    user_id = cur.fetchone()[0]
                conn.commit()
            except Exception as e:
                conn.rollback()
                # Detectar violación de unicidad de forma simple
                msg = str(e)
                if 'unique' in msg.lower() or 'duplicate' in msg.lower():
                    flash('El username o el email ya existen', 'danger')
                    return redirect(url_for('register'))
                else:
                    flash('Error al crear usuario: ' + msg, 'danger')
                    return redirect(url_for('register'))
            finally:
                conn.close()

            flash('Usuario creado correctamente. Por favor inicia sesión.', 'success')
            return redirect(url_for('login'))

        return render_template('register.html')

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if request.method == 'POST':
            identifier = request.form.get('identifier', '').strip()
            password = request.form.get('password', '')

            if not identifier or not password:
                flash('Todos los campos son obligatorios', 'warning')
                return redirect(url_for('login'))

            conn = get_connection()
            try:
                with conn.cursor() as cur:
                    cur.execute('SELECT id, username, password_hash, role FROM users WHERE username = %s OR email = %s', (identifier, identifier))
                    row = cur.fetchone()
                if not row:
                    flash('Usuario o contraseña incorrectos', 'danger')
                    return redirect(url_for('login'))

                user_id, username, pw_hash, role = row
                if bcrypt.checkpw(password.encode('utf-8'), pw_hash.encode('utf-8')):
                    session['user_id'] = user_id
                    session['username'] = username
                    session['role'] = role
                    flash('Has iniciado sesión correctamente', 'success')
                    return redirect(url_for('index'))
                else:
                    flash('Usuario o contraseña incorrectos', 'danger')
                    return redirect(url_for('login'))
            finally:
                conn.close()

        return render_template('login.html')

    @app.route('/logout')
    def logout():
        session.clear()
        flash('Sesión cerrada', 'info')
        return redirect(url_for('index'))

    @app.route('/profile')
    def profile():
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return render_template('profile.html', username=session.get('username'))

    @app.route('/admin/users')
    def admin_users():
        # Solo accesible para admins
        if 'user_id' not in session:
            return redirect(url_for('login'))
        if session.get('role') != 'admin':
            flash('Acceso denegado: se requiere rol admin', 'danger')
            return redirect(url_for('index'))

        conn = get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute('SELECT id, username, email, role, created_at FROM users ORDER BY id')
                rows = cur.fetchall()
        finally:
            conn.close()

        users = [dict(id=r[0], username=r[1], email=r[2], role=r[3], created_at=r[4]) for r in rows]
        return render_template('admin_users.html', users=users)

    @app.route('/admin/db-version')
    def admin_db_version():
        # Solo accesible para admins
        if 'user_id' not in session:
            return redirect(url_for('login'))
        if session.get('role') != 'admin':
            flash('Acceso denegado: se requiere rol admin', 'danger')
            return redirect(url_for('index'))

        conn = get_connection()
        version = None
        try:
            with conn.cursor() as cur:
                cur.execute('SELECT version();')
                row = cur.fetchone()
                if row:
                    version = row[0]
        except Exception as e:
            flash(f'Error consultando la base de datos: {e}', 'danger')
        finally:
            conn.close()

        return render_template('admin_db.html', version=version)

    return app


if __name__ == '__main__':
    app = create_app()
    host = os.environ.get('FLASK_HOST', '0.0.0.0')
    port = int(os.environ.get('FLASK_PORT', '5000'))
    debug = os.environ.get('FLASK_DEBUG', '0') == '1'
    app.run(host=host, port=port, debug=debug)
