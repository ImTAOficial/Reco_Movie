# Recommender KNN

Aplicacion Django reservada para la estrategia de recomendacion KNN con similitud coseno.

La logica base fue separada desde `proyecto_final1/fpai_recomendaciones.ipynb`.

## Archivos principales

```text
services.py  Carga MovieLens, prepara la matriz item-usuario y recomienda por vecinos cercanos.
apps.py      Configuracion de la app Django.
```

## Dataset

Por defecto usa:

```text
datasets/movielens/ratings.csv
datasets/movielens/movies.csv
```

