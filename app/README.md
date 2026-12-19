# IMDb Query Explorer: how to start the app

A Spring Boot web app that runs the project's queries against the IMDb database and shows their
results, SQL, relational algebra and query plans.

## What you need

- **Docker Desktop**, running.
- **The IMDb data loaded into the database.** This is done once, and the data is kept in a Docker
  volume between restarts. If you haven't loaded it yet, see *Run everything* in the
  [project README](../README.md).

Java and Maven are **not** needed: Docker builds the app.

## Start it (Docker)

In the **project folder** (the one with `docker-compose.yml`, not `app/`):

```bash
docker compose up -d
```

This starts two containers: `imdb-postgres` (the database) and `imdb-app` (this app). The app waits
until the database is ready. The first start builds the app image, which takes a few minutes; after
that it starts in about 10 seconds.

Then open **http://localhost:8080**.

### Check that it works

```bash
docker compose ps        # both containers "Up"; the database "(healthy)"
```

In the browser, pick **Q1** and press **▶ Run query**. You should see 4 movies.

### Handy links for a demo

| Link | Opens |
|---|---|
| http://localhost:8080/#q2/run | Q2 and runs it |
| http://localhost:8080/#q5/analyze | Q5 with its measured query plan |
| http://localhost:8080/#q5/plan | Q5 with its estimated query plan |

Any query id works, for example `#q9/run` or `#b3/run`.

## Stop it

```bash
docker compose stop app      # stop only the app, keep the database running
docker compose stop          # stop both
docker compose down          # stop and remove the containers (the data stays in the volume)
```

Never run `docker compose down -v`: `-v` deletes the volume and with it the loaded data.

## After changing the app's code

Rebuild the image and restart the app:

```bash
docker compose up -d --build app
```

## Without Docker (for development)

Needs JDK 21+ and Maven. The database must still be running (`docker compose up -d db`).

```bash
cd app
mvn spring-boot:run      # UI at http://localhost:8080
mvn test                 # the 86 tests, run against the loaded database
```

Stop the Docker app first (`docker compose stop app`), or both will try to use port 8080.

## Settings

The app reads these environment variables. The defaults fit the database from `docker-compose.yml`.

| Variable | Default (without Docker) | In Docker |
|---|---|---|
| `DB_URL` | `jdbc:postgresql://localhost:5433/imdb` | `jdbc:postgresql://db:5432/imdb` |
| `DB_USER` | `postgres` | `postgres` |
| `DB_PASSWORD` | `imdb_project` | `imdb_project` |

Each query stops after 120 seconds and returns at most 500 rows (`application.properties`).

## Troubleshooting

| Problem | What to do |
|---|---|
| The page doesn't load | Check `docker compose ps`. If `imdb-app` is not up, read its log: `docker compose logs app`. |
| "Port 8080 is already allocated" | Another program uses port 8080, often the app started with `mvn spring-boot:run`. Stop it, then run `docker compose up -d` again. |
| Error `relation "title" does not exist` | The database is empty. Load the data (*Run everything* in the [project README](../README.md)). |
| The app can't connect to the database | Wait until `docker compose ps` shows the database as `(healthy)`, then `docker compose restart app`. |
| You changed the code but see the old version | Rebuild: `docker compose up -d --build app`, then reload the page with Ctrl+F5. |

## REST API

```bash
curl http://localhost:8080/api/queries                                 # all queries
curl "http://localhost:8080/api/queries/q1?year=2018&minVotes=200000"  # run with parameters
curl "http://localhost:8080/api/queries/q5/explain?analyze=true"       # measured query plan
```
