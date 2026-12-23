# Macra

![CI](https://github.com/lsuarez478/Macra/actions/workflows/ci.yml/badge.svg)

**Demo online:** https://macra-api.onrender.com/docs

> Está en un servidor gratuito: si nadie la usó en los últimos 15 minutos, la primera carga puede tardar cerca de un minuto.

Me interesa bastante el tema de la nutrición, así que para mi proyecto de backend armé una API para registrar lo que como y llevar la cuenta de calorías y macros (proteínas, carbohidratos y grasas) de cada día. La idea es parecida a la de apps como Fitia, pero enfocada en el backend.

Está hecha con **Python, FastAPI, PostgreSQL, SQLAlchemy** (en modo async) y **Redis**. Los productos envasados salen de [Open Food Facts](https://world.openfoodfacts.org), una base de datos abierta de alimentos.

## Qué se puede hacer por ahora

- Crear una cuenta e iniciar sesión (con JWT: access token + refresh token)
- Ponerte un objetivo diario de calorías
- Cargar tus propios alimentos con sus valores cada 100 g, y buscarlos por nombre
- Registrar lo que comiste en el día (desayuno, almuerzo, merienda o cena) indicando los gramos
- Ver un resumen del día con el total de calorías y macros y cuánto te queda para llegar al objetivo
- Ver un resumen de la semana (de lunes a domingo) con el total de cada día y el promedio diario
- Buscar productos envasados en Open Food Facts por nombre
- Importar un producto por su código de barras y usarlo para registrar comidas

## Cómo está organizado

Separé el código en capas para que cada parte tenga una sola responsabilidad:

```
app/
  api/           endpoints
  services/      lógica de negocio
  repositories/  consultas a la base de datos
  models/        tablas (SQLAlchemy)
  schemas/       validación de datos de entrada y salida (Pydantic)
  core/          configuración, seguridad, cache y errores
  integrations/  cliente de Open Food Facts
alembic/         migraciones
tests/
```

Los endpoints reciben el request y llaman a un service, el service aplica las reglas y usa los repositories para leer o guardar. Los services no saben nada de HTTP: lanzan errores propios (por ejemplo `NotFoundError`) y hay un solo lugar en `main.py` que los convierte en el código de respuesta que corresponde.

## Algunas decisiones que tomé

- **Cada comida registrada guarda una copia de los valores nutricionales.** Si después edito o borro un alimento, lo que ya registré en días anteriores no cambia. Si no lo hacía así, cambiar las calorías de la milanesa iba a modificar todo mi historial.
- **Si pedís un alimento de otro usuario, la API responde 404 y no 403**, para no confirmar que ese alimento existe.
- **Los totales del día se suman directamente en SQL** en lugar de traer todo y sumarlo en Python.
- **El promedio semanal se calcula sobre los días con registros**, no siempre sobre 7. Si un día me olvido de cargar, dividir por 7 mostraría que comí menos de lo que comí.
- **Agregué un índice sobre (usuario, fecha)** porque es la consulta que más se hace.
- **Validaciones con sentido:** por ejemplo, las proteínas, carbohidratos y grasas no pueden sumar más de 100 g en 100 g de alimento.

### Integración con Open Food Facts

- **Los productos importados son públicos y se guardan una sola vez.** El primero que escanea un código de barras lo trae de Open Food Facts y queda en la base de datos; los demás usuarios lo reciben directo de ahí, sin volver a consultar afuera. Nadie puede editarlos ni borrarlos.
- **Hay un índice único parcial** sobre `barcode` solo para alimentos públicos. Si dos personas importan el mismo producto al mismo tiempo, la base frena el duplicado y el segundo pedido devuelve el que ya se guardó.
- **Las búsquedas se cachean en Redis por una hora.** Open Food Facts permite solo 10 búsquedas por minuto, así que sin cache se llegaría al límite enseguida. La búsqueda se normaliza (minúsculas y espacios) para que "Dulce de leche" y "dulce  de leche" usen la misma entrada.
- **También se cachean los códigos que no existen**, para no consultar una y otra vez por un producto que no está.
- **No confío en los datos externos.** Open Food Facts lo carga la comunidad, así que a veces faltan datos o vienen mal. Antes de usar un producto valido que tenga nombre y calorías, convierto de kJ a kcal cuando hace falta y descarto valores imposibles.
- **Si Redis se cae, la app sigue funcionando**, solo que sin cache. Y si Open Food Facts falla o tarda, la API responde 503 con un mensaje claro en lugar de un error 500. Los errores no se cachean, así que cuando el servicio vuelve todo sigue normal.
- **Los tests no salen a internet.** Uso `httpx.MockTransport` para simular las respuestas de Open Food Facts, así que el cliente real se ejecuta completo y los tests son rápidos y no dependen de un servicio externo.

Lo que más me costó fue entender **las migraciones con Alembic**: cómo se generan a partir de los modelos, por qué conviene revisarlas antes de aplicarlas (la primera que generé tenía defaults que funcionaban en SQLite pero no en Postgres) y cómo verificar que coincidan con los modelos. Por eso el CI corre `alembic check`: si me olvido de crear una migración después de cambiar un modelo, falla.

## Cómo correrlo

### Con Docker

```bash
cp .env.example .env
docker compose up --build
```

Después entrá a http://localhost:8000/docs.

Esto levanta la API, PostgreSQL y Redis.

### Sin Docker (con SQLite)

Así lo corro yo en Windows con Git Bash. Necesitás Python 3.12 o más nuevo:

```bash
python -m venv .venv
source .venv/Scripts/activate      # en Linux o Mac: source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```

En el `.env` cambiá `DATABASE_URL` por:

```
DATABASE_URL=sqlite+aiosqlite:///./macra.db
```

Sin `REDIS_URL` en el `.env`, la app usa una cache en memoria, así que no hace falta instalar Redis para desarrollar.

Y después:

```bash
alembic upgrade head
uvicorn app.main:app --reload
```

### En un servidor

El archivo `render.yaml` crea la API y la cache en Render. La base de datos está en Neon y su conexión se carga en la variable `DATABASE_URL` desde el panel de Render.

Los servidores suelen usar la hora UTC, y con esa hora una comida cargada a la noche en Argentina quedaría en el día siguiente. Por eso "hoy" se calcula con la zona horaria definida en `TIMEZONE`.

### Tests

```bash
pytest
```

Localmente usan SQLite en memoria. En GitHub Actions corren contra PostgreSQL real, junto con el linter (Ruff) y la verificación de migraciones.

## Probarlo desde Swagger

1. En `/docs`, registrate con `POST /api/v1/auth/register`
2. Tocá **Authorize** y poné tu email en el campo `username`
3. Creá un alimento con `POST /api/v1/foods`
4. Registrá lo que comiste con `POST /api/v1/meals`
5. Mirá el resumen del día con `GET /api/v1/meals`
6. Buscá un producto con `GET /api/v1/catalog/search?q=dulce de leche`
7. Importalo con `POST /api/v1/catalog/barcode/{código}` y usá el `id` que devuelve para registrar una comida

## Lo que quiero agregar

- [x] Buscar alimentos por nombre o código de barras usando Open Food Facts, con cache en Redis
- [ ] Recetas armadas a partir de varios alimentos
- [x] Resúmenes semanales
- [ ] **Planes de dieta semanales** según el cuerpo de cada persona y su objetivo (ganar masa muscular o perder grasa)
- [ ] Cargar productos argentinos que no están en las bases internacionales
- [x] Subirlo a un servidor para que se pueda probar online

---

Los datos de productos envasados provienen de [Open Food Facts](https://world.openfoodfacts.org) y se usan bajo la licencia [ODbL](https://opendatacommons.org/licenses/odbl/1-0/).
