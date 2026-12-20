# Calorías API

API REST para registrar lo que comés y llevar la cuenta de calorías y macronutrientes por día.
Hecha con **FastAPI**, **PostgreSQL** y **SQLAlchemy 2.0 async**.

![CI](https://github.com/TU_USUARIO/calorias-api/actions/workflows/ci.yml/badge.svg)

## Funcionalidades (etapa 1)

- Registro y login con **JWT** (access token de vida corta + refresh token)
- Perfil de usuario con objetivo diario de calorías
- CRUD de alimentos propios con búsqueda por nombre y paginación
- Registro de comidas por día y tipo (desayuno, almuerzo, merienda, cena)
- Resumen diario con totales de calorías y macros calculados en la base de datos, y calorías restantes según el objetivo

## Arquitectura

```
          HTTP
           │
   ┌───────▼────────┐
   │  api/routes    │  Endpoints: validan la entrada (Pydantic) y delegan
   └───────┬────────┘
   ┌───────▼────────┐
   │   services     │  Lógica de negocio. Lanzan errores de dominio, no HTTP
   └───────┬────────┘
   ┌───────▼────────┐
   │  repositories  │  Acceso a datos (consultas SQLAlchemy)
   └───────┬────────┘
           │
      PostgreSQL
```

```
app/
  api/           routers y dependencias (auth, sesión de DB)
  core/          configuración, seguridad (JWT, hashing), errores de dominio
  db/            engine, sesión y clase base de los modelos
  models/        modelos SQLAlchemy
  schemas/       modelos Pydantic de entrada y salida
  repositories/  acceso a datos
  services/      lógica de negocio
alembic/         migraciones
tests/           tests de integración contra la API
```

## Decisiones técnicas

- **Snapshot nutricional en cada registro.** Al registrar una comida se copian el nombre y los valores calculados del alimento. Así, si el alimento se edita o se borra después, el historial del usuario no cambia retroactivamente.
- **Errores de dominio desacoplados de HTTP.** Los services lanzan `NotFoundError`, `ConflictError`, etc., y un único handler los traduce a códigos HTTP. La lógica de negocio no depende de FastAPI.
- **404 en lugar de 403 para recursos ajenos.** Si un usuario pide un alimento de otro, la respuesta es 404, para no revelar que ese recurso existe.
- **Agregaciones en SQL.** Los totales del día se calculan con `SUM` en la base, no iterando en Python.
- **Índice compuesto `(user_id, eaten_on)`** para la consulta más frecuente: las comidas de un usuario en un día.
- **Refresh tokens con tipo explícito.** Un refresh token no sirve como access token, ni al revés.
- **Validaciones de dominio:** las proteínas, carbohidratos y grasas no pueden sumar más de 100 g cada 100 g, y las calorías tienen un máximo realista.
- **`owner_id` nullable en alimentos**, preparado para los alimentos públicos importados de Open Food Facts en la etapa 2.

## Cómo correrlo

### Con Docker (recomendado)

```bash
cp .env.example .env
docker compose up --build
```

- API: http://localhost:8000
- Documentación interactiva: http://localhost:8000/docs

Las migraciones se aplican solas al iniciar.

### Sin Docker

Requiere Python 3.12+ y un PostgreSQL disponible (podés levantar solo la base con `docker compose up db`).

```bash
python -m venv .venv
source .venv/bin/activate        # En Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

## Tests

```bash
pytest                    # usa SQLite en memoria, no necesita nada más
```

Contra PostgreSQL real (como en CI):

```bash
TEST_DATABASE_URL=postgresql+asyncpg://calorias:calorias@localhost:5432/calorias_test pytest
```

Lint y formato:

```bash
ruff check .
ruff format .
```

## Probarlo desde Swagger

1. Entrá a http://localhost:8000/docs
2. `POST /api/v1/auth/register` con tu email y contraseña
3. Tocá **Authorize** (arriba a la derecha) e ingresá el email en el campo `username`
4. Creá un alimento con `POST /api/v1/foods`
5. Registrá una comida con `POST /api/v1/meals`
6. Mirá el resumen del día con `GET /api/v1/meals`

## Endpoints

| Método | Ruta | Descripción |
|---|---|---|
| POST | `/api/v1/auth/register` | Crear cuenta |
| POST | `/api/v1/auth/login` | Obtener tokens |
| POST | `/api/v1/auth/refresh` | Renovar tokens |
| GET / PATCH | `/api/v1/users/me` | Ver o editar el perfil |
| POST / GET | `/api/v1/foods` | Crear o listar alimentos (`?q=`, `limit`, `offset`) |
| GET / PATCH / DELETE | `/api/v1/foods/{id}` | Ver, editar o borrar un alimento |
| POST | `/api/v1/meals` | Registrar una comida |
| GET | `/api/v1/meals?date=AAAA-MM-DD` | Resumen del día |
| PATCH / DELETE | `/api/v1/meals/{id}` | Editar o borrar un registro |

## Próximas etapas

- [ ] Integración con Open Food Facts (búsqueda por código de barras) y cache en Redis
- [ ] Recetas compuestas por varios alimentos
- [ ] Resúmenes semanales y tendencias
- [ ] Reconocimiento de comidas por foto con procesamiento asíncrono
- [ ] Base colaborativa de productos argentinos
- [ ] Deploy público
