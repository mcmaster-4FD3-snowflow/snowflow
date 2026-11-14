# snowflow

A route optimization and dispatch platform for snow removal. It creates service jobs automatically when real-time snowfall passes each location's contract threshold, optimizes multi-stop clearing routes for drivers, and notifies drivers and managers by push.

This repo is the backend API (FastAPI). The driver mobile app and the manager web dashboard are separate frontends that call it.

## Stack

- **FastAPI** on Uvicorn (Gunicorn in production, on Azure App Service)
- **Supabase**: Postgres database, auth (JWT) and storage for stop photos
- **Google Maps**: geocoding and the Routes API for travel times and route polylines
- **OR-Tools**: vehicle routing solver used by dispatch
- **Open-Meteo**: snowfall data for the weather trigger
- **Azure Notification Hubs**: push to Android (FCM) and browsers (Web Push)
- **APScheduler**: runs the weather trigger every 6 hours

## Getting started

```bash
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file in the project root:

```env
SUPABASE_URL=https://<project>.supabase.co
SUPABASE_KEY=<supabase key>
SUPABASE_JWT=<supabase JWT secret>
GOOGLE_MAPS_API_KEY=<google maps key>
CORS_ORIGINS=["http://localhost:8081","http://localhost:8082"]

# Supabase Storage bucket for proof-of-service photos (defaults to stop-photos)
STOP_PHOTO_BUCKET=completion-photo

# Azure Notification Hubs. Push is skipped while these are unset.
NOTIFICATION_HUB_NAMESPACE=<namespace name only, not the URL>
NOTIFICATION_HUB_NAME=<hub name>
NOTIFICATION_HUB_KEY=<primary key of the DefaultFullSharedAccessSignature policy, not the connection string>
```

Run the API:

```bash
uvicorn app.main:app --reload
```

API docs are at http://localhost:8000/docs.

To reach the API from a phone on the same Wi-Fi, run it with `--host 0.0.0.0` and point the app at `http://<your PC's IP>:8000`. Windows Firewall must allow port 8000 on that network. A phone plugged in by USB can use `adb reverse tcp:8000 tcp:8000` with `http://localhost:8000` instead. The Android emulator reaches your PC at `http://10.0.2.2:8000`.

The server reads `.env` only at startup, so restart it after changing `.env`.

## Project layout

```
app/
  api/          driver.py, manager.py, health.py: routes
  schemas/      Pydantic request/response models
  services/     business logic: dispatch, jobs, routes, stops, photos, weather, push, devices
  optimizer/    OR-Tools solver and Google Routes wrappers
  main.py       app setup, CORS, routers, weather scheduler
tests/          pytest suite (conftest.py has shared fixtures and mock rows)
```

## API overview

Every endpoint except `/` and `/db-test` needs `Authorization: Bearer <Supabase access token>`. Driver endpoints need the driver role and manager endpoints need the manager role.

**Driver** (`/driver`)
- `GET /driver`: profile
- `GET /driver/route`: active route with stops
- `GET /driver/jobs`, `GET /driver/jobs/completed`
- `GET /driver/stops/completed`
- `PATCH /driver/stops/{stop_id}/start`, `PATCH /driver/stops/{stop_id}/done` (optional photo upload)
- `POST /driver/report-issue`
- `POST /driver/devices`, `DELETE /driver/devices/{installation_id}`: push registration
- `PATCH /driver/change-password`

**Manager** (`/manager`)
- `GET /manager`: profile
- `GET, POST /manager/jobs`; `GET /manager/jobs/assigned | unassigned | completed`; `PATCH /manager/jobs/{id}`
- `GET, POST /manager/locations`: new addresses are geocoded if no coordinates are given
- `GET, POST /manager/customers`
- `GET /manager/drivers`, `GET /manager/drivers/active | inactive`
- `PATCH /manager/update-driver/{id}`, `DELETE /manager/delete-driver/{id}`
- `GET /manager/routes`
- `POST /manager/dispatch/run`: optimize routes for pending jobs and assign them to drivers
- `POST /manager/devices`, `DELETE /manager/devices/{installation_id}`: push registration
- `PATCH /manager/change-password`

## Weather trigger

`app/services/weather.py` runs at startup and then every 6 hours:

1. It skips locations that already have a PENDING or DISPATCHED job.
2. For the rest, it fetches snowfall from Open-Meteo (past 6 h + next 3 h).
3. Where snowfall is at least the location's `threshold_cm` (5 cm if not set), it creates a PENDING job with `triggered_by = SNOWFALL_THRESHOLD`.
4. Each manager gets one "Snow alert" push with the number of new jobs.

Every Gunicorn worker starts its own scheduler, so with several workers the job runs once per worker.

## Push notifications

Devices register with the backend, and the backend registers them in Azure Notification Hubs tagged `driver:<user id>` or `manager:<user id>`. Notifications are sent to a tag, so every device of that user gets them.

| Who | Platform | Hub format | Sent when |
|---|---|---|---|
| Driver | Android (FCM v1) | `fcmv1` | "Route updated" after dispatch |
| Manager | Browser (Web Push) | `browser` | "Snow alert" when the weather trigger creates jobs |

The hub's format name for web push is `browser`; Azure rejects `webpush` with a 400.

Sending never raises an error. A failed push is logged, so job creation and dispatch can't break because of it.

**Register a device** after login and on each app start (safe to repeat), and unregister on logout:

```jsonc
// POST /driver/devices
{ "installation_id": "<uuid kept by the app>", "push_token": "<native FCM token (expo: getDevicePushTokenAsync)>" }

// POST /manager/devices
{ "installation_id": "<uuid kept by the app>", "subscription": { "endpoint": "...", "p256dh": "...", "auth": "..." } }

// DELETE /driver/devices/{installation_id}, DELETE /manager/devices/{installation_id}
```

Responses:
- `204`: success
- `422`: invalid body
- `503`: hub settings missing
- `502`: the hub rejected the request (often a wrong `NOTIFICATION_HUB_KEY`)

**Hub setup:** in the Azure portal, configure the hub's **Google (FCM v1)** credentials, from the same Firebase project as the Android app, and its **Browser (Web Push)** VAPID keys, whose public key goes in the manager dashboard.

## Tests

```bash
pytest                                   # whole suite
pytest tests/test_push.py -k live -s     # only the live push tests, printing the hub's answers
```

Supabase, Google, Open-Meteo and the hub are mocked, so the suite runs offline, with one exception: the **live tests in `tests/test_push.py`** use the real hub from `.env`. On every run they send a real "Snowflow test" notification to every registered device. They need internet access and the hub settings, so run the suite against test accounts or a dev hub.

| File | Covers |
|---|---|
| `test_auth.py` | Tokens and role checks |
| `test_driver.py`, `test_manager.py` | Driver and manager endpoints |
| `test_drivers_service.py` | Removing a driver from a manager |
| `test_dispatch.py`, `test_optimizer.py` | Dispatch, the VRP solver and the Google Routes wrappers |
| `test_health.py` | `/` and `/db-test` |
| `test_weather.py` | Weather trigger |
| `test_push.py` | Sending to the hub (including live tests) |
| `test_notification_endpoints.py` | Device endpoints and the dispatch push |

## Deployment

The app deploys to Azure App Service through GitHub Actions (`.github/workflows/main_snowflow.yml`) and runs with `gunicorn.conf.py`.

`.env` is not deployed. Set the same variables in the App Service's **Environment variables**, including the `NOTIFICATION_HUB_*` settings and `STOP_PHOTO_BUCKET`, then restart the app.
