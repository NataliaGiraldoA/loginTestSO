# Registro de usuarios (PostgreSQL)

Archivos incluidos:

- `create_users_table.sql` — SQL para crear la tabla `users` en PostgreSQL.
- `register_user.py` — Script CLI en Python para registrar usuarios. Usa `DATABASE_URL` por defecto.
- `requirements.txt` — Dependencias Python necesarias.

Requisitos mínimos:
- Python 3.8+
- Acceso a la VM y red hacia el host de PostgreSQL

Ejemplo rápido (PowerShell):

```powershell
# Exporta la variable de entorno (sustituye por tus credenciales)
$env:DATABASE_URL = "postgresql://appuser:kelsier@34.41.234.138:5432/bd?sslmode=disable"

# Crear un venv (opcional pero recomendado)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Instalar dependencias
pip install -r requirements.txt

# Crear la tabla (opcional la primera vez)
python .\register_user.py --create-table

# Registrar un usuario: el script pedirá username, email y contraseña
python .\register_user.py

# También puedes pasar valores por línea de comandos (excepto contraseña es mejor ingresarla)
python .\register_user.py --username alice --email alice@example.com
```

Seguridad y recomendaciones:
- No subas archivos con credenciales a repositorios.
- Usa `DATABASE_URL` en variables de entorno (como hace este script).
- Considera usar un gestor de secretos o archivos `.env` no versionados para entornos más complejos.

Notas técnicas:
- El script crea la tabla si se le pasa `--create-table`.
- Las contraseñas se almacenan hasheadas con `bcrypt` (salt + cost).
- Si el username o email ya existe, el script detectará la violación de unicidad y mostrará un mensaje.
