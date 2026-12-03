# Reservas concurrentes en PostgreSQL

Ejemplo técnico independiente con datos ficticios. No contiene el código ni los datos de TurnoMio.

**Caso:** dos solicitudes HTTP llegan al mismo tiempo para el mismo recurso y horario. Una obtiene `201 Created`, la otra obtiene `409 Conflict`, y queda exactamente una reserva en PostgreSQL.

## Por qué lo resolví en la base

Un `SELECT` seguido de `INSERT` no es suficiente: dos transacciones podrían leer «disponible» antes de que cualquiera inserte. Acá PostgreSQL hace cumplir `UNIQUE (resource_id, starts_at)`. Cada pedido usa una conexión y una transacción propias. `INSERT ... ON CONFLICT DO NOTHING RETURNING id` intenta reservar en un solo paso. Si no devuelve un ID, la API responde `409`. El `201` se devuelve después del commit.

El modelo es intencionalmente chico: turnos de treinta minutos, grilla fija, un recurso por turno y horas normalizadas a UTC. Para duraciones variables habría que modelar solapamientos de intervalos; para reintentos de red, agregar una clave de idempotencia. No incluye autenticación, pagos ni reservas de producción.

## Ejecutar las pruebas

Requisitos: Python 3.11+ y Docker Compose. Desde la carpeta del proyecto:

```sh
docker compose up -d --wait
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
export DATABASE_URL='postgresql://demo:demo-local-only@127.0.0.1:55432/booking_demo'
python -m unittest -v test_integration
```

En PowerShell: activá el entorno con `.venv\Scripts\Activate.ps1` y asigná la variable con `$env:DATABASE_URL = 'postgresql://demo:demo-local-only@127.0.0.1:55432/booking_demo'`.

La prueba levanta una API local y usa dos clientes HTTP sincronizados. Los clientes envían el mismo instante con offsets distintos; la prueba comprueba las dos respuestas y consulta la base por la reserva ganadora. También verifica horarios adyacentes y el rechazo de fechas sin zona horaria o fuera de la grilla. Usá solo la base local descartable del ejemplo.

## Probar la API después de ejecutar las pruebas

```sh
python server.py
```

```sh
curl -i http://127.0.0.1:8000/bookings \
  -H 'Content-Type: application/json' \
  -d '{"resource_id":"sala-demo","starts_at":"2032-06-01T15:00:00Z"}'
```

La primera ejecución devuelve 201. Repetirla con los mismos datos devuelve 409. Al terminar: `docker compose down -v` elimina la base descartable del ejemplo.
