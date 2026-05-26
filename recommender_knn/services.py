from abc import ABC, abstractmethod
from pathlib import Path

from django.conf import settings


def _movielens_path(filename):
    dataset_dir = getattr(
        settings,
        'MOVIELENS_DATASET_DIR',
        settings.BASE_DIR / 'datasets' / 'movielens',
    )
    return Path(dataset_dir) / filename


def _load_pandas():
    try:
        import pandas as pd
    except ImportError as exc:
        raise RuntimeError(
            'Falta pandas. Ejecuta: py -m pip install -r requirements.txt'
        ) from exc
    return pd


def _load_nearest_neighbors():
    try:
        from sklearn.neighbors import NearestNeighbors
    except ImportError as exc:
        raise RuntimeError(
            'Falta scikit-learn. Ejecuta: py -m pip install -r requirements.txt'
        ) from exc
    return NearestNeighbors


class CargadorDatosMovieLens:
    def __init__(self, ruta_ratings=None, ruta_movies=None):
        self.ruta_ratings = Path(ruta_ratings) if ruta_ratings else _movielens_path('ratings.csv')
        self.ruta_movies = Path(ruta_movies) if ruta_movies else _movielens_path('movies.csv')
        self.df_ratings = None
        self.df_movies = None

    def cargar_y_limpiar(self):
        pd = _load_pandas()
        self.df_ratings = pd.read_csv(self.ruta_ratings)
        self.df_movies = pd.read_csv(self.ruta_movies)

        if 'timestamp' in self.df_ratings.columns:
            self.df_ratings = self.df_ratings.drop(columns=['timestamp'])

        return self.df_ratings, self.df_movies

    def obtener_datos(self):
        if self.df_ratings is None or self.df_movies is None:
            return self.cargar_y_limpiar()
        return self.df_ratings, self.df_movies


class PreparadorKNN:
    def __init__(self, cargador_datos, n_vecinos=25):
        self.cargador = cargador_datos
        self.n_vecinos = n_vecinos
        self.matriz_usuarios = None
        self.matriz_items = None
        self.modelo = None

    def preparar(self):
        NearestNeighbors = _load_nearest_neighbors()
        df_ratings, _ = self.cargador.obtener_datos()

        self.matriz_usuarios = (
            df_ratings.pivot(index='userId', columns='movieId', values='rating')
            .fillna(0)
        )
        self.matriz_items = self.matriz_usuarios.T

        total_items = len(self.matriz_items)
        vecinos = min(self.n_vecinos, total_items)
        self.modelo = NearestNeighbors(
            n_neighbors=vecinos,
            metric='cosine',
            algorithm='brute',
        )
        self.modelo.fit(self.matriz_items)
        return self


class EstrategiaRecomendacion(ABC):
    def __init__(self, cargador_datos):
        _, self.df_movies = cargador_datos.obtener_datos()

    @abstractmethod
    def recomendar(self, usuario_id, pelicula_id, top_n=5):
        pass

    def _formatear_salida(self, recomendaciones_ids):
        columnas = ['movieId', 'title', 'genres']
        if not recomendaciones_ids:
            return self.df_movies.iloc[0:0][columnas].copy()

        peliculas_por_id = self.df_movies.set_index('movieId')
        ids_validos = [
            pelicula_id
            for pelicula_id in recomendaciones_ids
            if pelicula_id in peliculas_por_id.index
        ]

        if not ids_validos:
            return self.df_movies.iloc[0:0][columnas].copy()

        resultado = peliculas_por_id.loc[ids_validos].reset_index()
        return resultado[columnas]


class RecomendadorKNN(EstrategiaRecomendacion):
    def __init__(self, cargador_datos, preparador_knn):
        super().__init__(cargador_datos)
        self.preparador = preparador_knn

    def recomendar(self, usuario_id, pelicula_id, top_n=5):
        if self.preparador.modelo is None:
            self.preparador.preparar()

        mat_usu = self.preparador.matriz_usuarios
        mat_items = self.preparador.matriz_items

        if usuario_id not in mat_usu.index or pelicula_id not in mat_items.index:
            return self._formatear_salida([])

        vistas = mat_usu.loc[usuario_id]
        lista_ya_vistas = vistas[vistas > 0].index.tolist()

        vector_pelicula = mat_items.loc[pelicula_id].values.reshape(1, -1)
        _, indices = self.preparador.modelo.kneighbors(vector_pelicula)

        recomendaciones_ids = []
        for i in range(1, len(indices[0])):
            peli_similar_id = mat_items.index[indices[0][i]]
            if peli_similar_id not in lista_ya_vistas:
                recomendaciones_ids.append(peli_similar_id)
            if len(recomendaciones_ids) == top_n:
                break

        return self._formatear_salida(recomendaciones_ids)


class MotorRecomendacion:
    def __init__(self, estrategia: EstrategiaRecomendacion):
        self._estrategia = estrategia

    def cambiar_estrategia(self, nueva_estrategia: EstrategiaRecomendacion):
        self._estrategia = nueva_estrategia

    def recomendar(self, usuario_id, pelicula_id, top_n=5):
        return self._estrategia.recomendar(usuario_id, pelicula_id, top_n)

