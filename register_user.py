#!/usr/bin/env python3
"""
register_user.py

Script CLI para registrar un usuario en PostgreSQL.
Lee la cadena de conexión desde la variable de entorno DATABASE_URL por defecto,
o acepta --dsn para pasar la DSN (formato libpq o URL). También puede crear la tabla
si se pasa --create-table.

Uso mínimo:
  $env:DATABASE_URL = "postgresql://appuser:pw@host:5432/bd?sslmode=disable"
  python .\register_user.py

Opciones:
  --dsn DSN           Cadena de conexión alternativa (si no se usa env)
  --create-table      Crear la tabla `users` si no existe
  --username USER     Especificar username en la línea de comandos
  --email EMAIL       Especificar email en la línea de comandos

El script pedirá la contraseña de forma interactiva si no se pasa con --password (no recomendado).
"""
import os
import argparse
import getpass
import re
import sys

try:
    import psycopg
    from psycopg import sql
    from psycopg.errors import UniqueViolation
except Exception as e:
    print("Error: no se pudo importar 'psycopg'. Instala las dependencias: pip install -r requirements.txt")
    raise

import bcrypt


CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(150) NOT NULL UNIQUE,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
"""


def validate_email(email: str) -> bool:
    # Validación simple
    pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    return re.match(pattern, email) is not None


def get_connection(dsn: str):
    try:
        conn = psycopg.connect(dsn)
        return conn
    except Exception as e:
        print(f"Error conectando a la base de datos: {e}")
        sys.exit(1)


def create_table_if_needed(conn):
    with conn.cursor() as cur:
        cur.execute(CREATE_TABLE_SQL)
    conn.commit()


def insert_user(conn, username: str, email: str, password_plain: str):
    password_hash = bcrypt.hashpw(password_plain.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO users (username, email, password_hash) VALUES (%s, %s, %s) RETURNING id",
                (username, email, password_hash),
            )
            user_id = cur.fetchone()[0]
        conn.commit()
        return user_id
    except UniqueViolation as e:
        # Dependiendo del constraint, el mensaje puede variar
        print("Error: el username o el email ya existen en la base de datos.")
        return None
    except Exception as e:
        print(f"Error al insertar usuario: {e}")
        return None


def main():
    parser = argparse.ArgumentParser(description="Registrar usuario en PostgreSQL (lee DATABASE_URL por defecto)")
    parser.add_argument('--dsn', help='Cadena de conexión alternativa (si no se usa env)')
    parser.add_argument('--create-table', action='store_true', help='Crear la tabla users si no existe')
    parser.add_argument('--username', help='Nombre de usuario')
    parser.add_argument('--email', help='Email')
    parser.add_argument('--password', help='Contraseña (no recomendada en la línea de comandos)')

    args = parser.parse_args()

    dsn = args.dsn or os.environ.get('DATABASE_URL')
    if not dsn:
        print('ERROR: no se encontró DATABASE_URL en el entorno y no se suministró --dsn')
        parser.print_help()
        sys.exit(1)

    conn = get_connection(dsn)

    if args.create_table:
        create_table_if_needed(conn)
        print('Tabla `users` creada/verificada.')

    username = args.username or input('username: ').strip()
    email = args.email or input('email: ').strip()

    if not username:
        print('El username no puede estar vacío.')
        sys.exit(1)

    if not validate_email(email):
        print('Email inválido.')
        sys.exit(1)

    if args.password:
        password = args.password
    else:
        password = getpass.getpass('contraseña: ')
        password_confirm = getpass.getpass('confirmar contraseña: ')
        if password != password_confirm:
            print('Las contraseñas no coinciden.')
            sys.exit(1)

    user_id = insert_user(conn, username, email, password)
    if user_id:
        print(f'Usuario creado con id={user_id}')
    else:
        sys.exit(1)


if __name__ == '__main__':
    main()
