#!/usr/bin/env python3
"""
manage.py

Herramienta mínima de administración para la app.
Comandos:
  init-db         Crea la tabla `users` (y añade columna role si falta)
  promote-user    Promueve un usuario a admin: --username USERNAME
  list-users      Lista usuarios (id, username, email, role)

Usa la variable de entorno DATABASE_URL por defecto o --dsn para pasar la cadena.
"""
import os
import argparse
import sys

try:
    import psycopg
except Exception:
    print("Error: falta la dependencia 'psycopg'. Instala: pip install -r requirements.txt")
    raise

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


def get_dsn(provided_dsn=None):
    return provided_dsn or os.environ.get('DATABASE_URL')


def init_db(dsn):
    if not dsn:
        print('ERROR: no DATABASE_URL y no se proporcionó --dsn')
        sys.exit(1)
    conn = psycopg.connect(dsn)
    try:
        with conn.cursor() as cur:
            cur.execute(CREATE_TABLE_SQL)
            # Ensure role column exists for older tables
            cur.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS role VARCHAR(20) NOT NULL DEFAULT 'user';")
        conn.commit()
        print('init-db: tabla `users` creada/actualizada correctamente.')
    finally:
        conn.close()


def promote_user(dsn, username):
    if not dsn:
        print('ERROR: no DATABASE_URL y no se proporcionó --dsn')
        sys.exit(1)
    if not username:
        print('ERROR: se requiere --username')
        sys.exit(1)
    conn = psycopg.connect(dsn)
    try:
        with conn.cursor() as cur:
            cur.execute("UPDATE users SET role = 'admin' WHERE username = %s", (username,))
            if cur.rowcount == 0:
                print(f'No se encontró usuario con username={username}')
            else:
                print(f'Usuario {username} promovido a admin.')
        conn.commit()
    finally:
        conn.close()


def list_users(dsn):
    if not dsn:
        print('ERROR: no DATABASE_URL y no se proporcionó --dsn')
        sys.exit(1)
    conn = psycopg.connect(dsn)
    try:
        with conn.cursor() as cur:
            cur.execute('SELECT id, username, email, role, created_at FROM users ORDER BY id')
            rows = cur.fetchall()
        if not rows:
            print('No hay usuarios.')
            return
        print('ID | USERNAME | EMAIL | ROLE | CREATED_AT')
        for r in rows:
            print(f"{r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]}")
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description='Manage users DB (uses DATABASE_URL env var by default)')
    sub = parser.add_subparsers(dest='cmd')

    p_init = sub.add_parser('init-db')
    p_init.add_argument('--dsn', help='Cadena de conexión alternativa')

    p_prom = sub.add_parser('promote-user')
    p_prom.add_argument('--username', required=True)
    p_prom.add_argument('--dsn', help='Cadena de conexión alternativa')

    p_list = sub.add_parser('list-users')
    p_list.add_argument('--dsn', help='Cadena de conexión alternativa')

    args = parser.parse_args()
    if args.cmd == 'init-db':
        init_db(get_dsn(args.dsn))
    elif args.cmd == 'promote-user':
        promote_user(get_dsn(args.dsn), args.username)
    elif args.cmd == 'list-users':
        list_users(get_dsn(args.dsn))
    else:
        parser.print_help()


if __name__ == '__main__':
    main()
