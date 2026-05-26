# Recommender K-Means

Aplicacion Django reservada para la estrategia de recomendacion con clustering K-Means.

La logica base fue separada desde `proyecto_final1/fpai_recomendaciones.ipynb`.

## Archivos principales

```text
services.py  Carga MovieLens, agrupa usuarios con K-Means y recomienda por popularidad del cluster.
apps.py      Configuracion de la app Django.
```

## Dataset

Por defecto usa:

```text
datasets/movielens/ratings.csv
datasets/movielens/movies.csv
```

