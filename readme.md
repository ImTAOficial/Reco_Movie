# RecoIA Movies

Proyecto Django para un catalogo de peliculas estilo streaming, construido para la clase de Inteligencia Artificial. La aplicacion consume TMDB API para mostrar peliculas populares, proximos estrenos, busqueda, categorias y recomendaciones basadas en interacciones del usuario.

## Funcionalidades actuales

- Home con slide de peliculas populares.
- Seccion de proximos estrenos.
- Seccion de recomendados que aparece despues de que el usuario busca, abre una pelicula o selecciona una categoria.
- Registro local de busquedas y clics en peliculas para alimentar el dashboard IA.
- K-Means combina el historico MovieLens con generos buscados en la plataforma.
- El dashboard permite alternar entre modo hibrido con MovieLens y modo solo actividad web.
- Menu hamburguesa con categorias reales de TMDB.
- Busqueda de peliculas desde el home y desde el menu.
- Vista de detalle por pelicula.
- Autenticacion con perfiles de usuario:
  - `administrador`: acceso a usuarios, dashboard y peliculas.
  - `cliente`: acceso al catalogo de peliculas.
- CRUD de usuarios para administradores.
- Logo y favicon desde archivos estaticos.

## Tecnologias

- Python
- Django
- SQLite para desarrollo local
- Docker y Docker Compose para ambiente productivo local
- Gunicorn como servidor WSGI en Docker
- WhiteNoise para archivos estaticos en produccion
- TMDB API
- HTML, CSS y JavaScript sin framework frontend

## Estructura principal

```text
config/                 Configuracion del proyecto Django
core/                   Home, login, usuarios, layout base y estaticos
movies/                 Integracion con TMDB, catalogo, busqueda y detalles
datasets/movielens/     Dataset MovieLens para pruebas de recomendacion
recommender_kmeans/     Logica separada para recomendaciones con K-Means
recommender_knn/        Logica separada para KNN con similitud coseno
core/static/core/img/   Logo y favicon
```

## Variables de entorno

El proyecto lee variables desde un archivo `.env` ubicado en la raiz.

Ejemplo:

```env
TMDB_API_TOKEN="TU_TOKEN_DE_TMDB"
DJANGO_SECRET_KEY='TU_SECRET_KEY_DE_DJANGO'
DJANGO_DEBUG=1
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0
DJANGO_CSRF_TRUSTED_ORIGINS=
```

Importante: no subas `.env` a repositorios publicos. Ya esta incluido en `.gitignore`.

Para generar un `DJANGO_SECRET_KEY` puedes ejecutar:

```powershell
py -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

## Instalacion desde cero

Crear entorno virtual:

```powershell
py -m venv .venv
```

Activar entorno virtual:

```powershell
.venv/Scripts/activate
```

Instalar Django:

```powershell
py -m pip install django
```

Aplicar migraciones:

```powershell
py manage.py migrate
```

Iniciar servidor:

```powershell
py manage.py runserver
```

Abrir en el navegador:

```text
http://127.0.0.1:8000/
```

## Ejecucion con Docker

Docker esta pensado para levantar un ambiente parecido a produccion sin usar `runserver`. El contenedor ejecuta Gunicorn, aplica migraciones y prepara archivos estaticos con `collectstatic`.

Antes de iniciar, verifica que `.env` tenga como minimo:

```env
TMDB_API_TOKEN="TU_TOKEN_DE_TMDB"
DJANGO_SECRET_KEY='TU_SECRET_KEY_DE_DJANGO'
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0
```

Docker Compose fuerza internamente `DJANGO_DEBUG=0`, `RUNNING_IN_DOCKER=1` y `SQLITE_DB_PATH=/app/data/db.sqlite3`, por eso esas variables no deben configurarse manualmente para desarrollo local.

Construir y levantar el contenedor:

```powershell
docker compose up --build
```

Abrir en el navegador:

```text
http://127.0.0.1:8000/
```

Crear un superusuario dentro del contenedor, si lo necesitas:

```powershell
docker compose exec web python manage.py createsuperuser
```

Ver logs del contenedor:

```powershell
docker compose logs -f web
```

Detener el ambiente:

```powershell
docker compose down
```

La base SQLite de Docker se guarda en un volumen dedicado llamado `recoia_sqlite`.
Ese volumen vive fuera de la imagen y del contenedor, por eso los usuarios registrados y las interacciones guardadas sobreviven cuando haces actualizaciones con:

```powershell
docker compose up --build
```

Tambien existe un volumen separado llamado `recoia_staticfiles` para los archivos estaticos generados por `collectstatic`.

Importante: no uses este comando si quieres conservar la base de datos:

```powershell
docker compose down -v
```

La opcion `-v` elimina los volumenes de Docker, incluyendo `recoia_sqlite`.

Para ver los volumenes creados:

```powershell
docker volume ls
```

Para hacer una copia manual de la base antes de una actualizacion importante:

```powershell
New-Item -ItemType Directory -Force backups
docker compose cp web:/app/data/db.sqlite3 backups/db.sqlite3
```

## Comandos utiles

Validar configuracion del proyecto:

```powershell
py manage.py check
```

Instalar dependencias de IA cuando se vaya a ejecutar la logica de recomendacion local:

```powershell
py -m pip install -r requirements.txt
```

Instalar dependencias de produccion fuera de Docker, solo si las necesitas localmente:

```powershell
py -m pip install -r requirements-prod.txt
```

Crear un superusuario manual, si fuera necesario:

```powershell
py manage.py createsuperuser
```

## Rutas principales

```text
/                         Home con slide, recomendados y proximos estrenos
/login/                   Inicio de sesion
/logout/                  Cerrar sesion
/usuarios/                CRUD de usuarios, solo administrador
/dashboard/               Dashboard IA con analisis de K-Means y KNN
/dashboard/modelos/       Endpoint JSON para metricas de modelos
/peliculas/               Catalogo de peliculas populares
/peliculas/buscar/?q=...  Busqueda de peliculas
/peliculas/genero/<id>/   Peliculas por categoria
/peliculas/<id>/          Detalle de pelicula
```

## Endpoints TMDB usados

```text
GET /movie/popular
GET /movie/upcoming
GET /search/movie
GET /movie/{movie_id}
GET /movie/{movie_id}/recommendations
GET /genre/movie/list
GET /discover/movie?with_genres=<id>
```

Todas las peticiones se realizan desde el backend usando Bearer Token. El token no se expone en el navegador.

## Archivos estaticos

Logo:

```text
core/static/core/img/logo.png
```

Favicon:

```text
core/static/core/img/favicon.ico
```

Si cambias CSS, JS, logo o favicon y el navegador no refleja el cambio, usa:

```text
Ctrl + F5
```

## Notas de desarrollo

- La integracion con TMDB esta centralizada en `movies/services.py`.
- Las vistas de peliculas estan en `movies/views.py`.
- El dataset local recomendado esta en `datasets/movielens/`.
- La logica base de K-Means esta en `recommender_kmeans/services.py`.
- La logica base de KNN con similitud coseno esta en `recommender_knn/services.py`.
- Las busquedas y clics reales se guardan en `movies.models.MovieSearchEvent`.
- Las interacciones guardan generos detectados desde TMDB para cruzarlos con el historico MovieLens.
- El layout base de navegacion esta en `core/templates/core/base.html`.
- Los estilos principales estan en `core/static/core/styles.css`.
- Las interacciones del usuario para recomendaciones se guardan en sesion.
