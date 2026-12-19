# IMDb Query Explorer: build the jar with Maven, run it on a slim Java 21 runtime.
# Built and started by docker-compose.yml in the project root (service "app").

# ---- build ----
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /build
# dependencies first, so they stay cached while only the source changes
COPY pom.xml .
RUN mvn -q -B dependency:go-offline
COPY src ./src
# the tests need the loaded database, so they run outside the image build (mvn test)
RUN mvn -q -B -DskipTests package

# ---- run ----
FROM eclipse-temurin:21-jre
WORKDIR /app
RUN useradd --system --uid 1001 imdb
COPY --from=build /build/target/imdb-query-explorer-*.jar app.jar
USER imdb
EXPOSE 8080
# DB_URL, DB_USER and DB_PASSWORD (see application.properties) point it at the database
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
