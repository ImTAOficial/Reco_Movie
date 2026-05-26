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


def _load_kmeans_dependencies():
    try:
        from sklearn.cluster import KMeans
        from sklearn.preprocessing import StandardScaler
    except ImportError as exc:
        raise RuntimeError(
            'Falta scikit-learn. Ejecuta: py -m pip install -r requirements.txt'
        ) from exc
    return KMeans, StandardScaler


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


class PreparadorKMeans:
    def __init__(self, cargador_datos, n_clusters=25):
        self.cargador = cargador_datos
        self.n_clusters = n_clusters
        self.matriz_usuarios = None
        self.df_clusters = None
        self.modelo = None
        self.scaler = None

    def preparar(self):
        pd = _load_pandas()
        KMeans, StandardScaler = _load_kmeans_dependencies()
        df_ratings, _ = self.cargador.obtener_datos()

        self.matriz_usuarios = (
            df_ratings.pivot(index='userId', columns='movieId', values='rating')
            .fillna(0)
        )

        total_usuarios = len(self.matriz_usuarios)
        clusters = min(self.n_clusters, total_usuarios)
        self.scaler = StandardScaler()
        matriz_escalada = self.scaler.fit_transform(self.matriz_usuarios)

        self.modelo = KMeans(n_clusters=clusters, random_state=42, n_init=10)
        clusters_asignados = self.modelo.fit_predict(matriz_escalada)

        self.df_clusters = pd.DataFrame(
            {'Cluster_Asignado': clusters_asignados},
            index=self.matriz_usuarios.index,
        )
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


class RecomendadorKMeans(EstrategiaRecomendacion):
    def __init__(self, cargador_datos, preparador_kmeans):
        super().__init__(cargador_datos)
        self.preparador = preparador_kmeans

    def recomendar(self, usuario_id, pelicula_id, top_n=5):
        if self.preparador.modelo is None:
            self.preparador.preparar()

        mat_usu = self.preparador.matriz_usuarios
        df_clust = self.preparador.df_clusters

        if usuario_id not in mat_usu.index:
            return self._formatear_salida([])

        vistas = mat_usu.loc[usuario_id]
        lista_ya_vistas = vistas[vistas > 0].index.tolist()

        cluster_usuario = df_clust.loc[usuario_id, 'Cluster_Asignado']
        usuarios_mismo_cluster = df_clust[
            df_clust['Cluster_Asignado'] == cluster_usuario
        ].index

        if pelicula_id in mat_usu.columns:
            votos_pelicula = mat_usu.loc[usuarios_mismo_cluster, pelicula_id]
            usuarios_afines = votos_pelicula[votos_pelicula > 0].index
        else:
            usuarios_afines = usuarios_mismo_cluster

        if len(usuarios_afines) == 0:
            usuarios_afines = usuarios_mismo_cluster

        matriz_subgrupo = mat_usu.loc[usuarios_afines]
        popularidad = matriz_subgrupo.sum(axis=0).sort_values(ascending=False)

        recomendaciones_ids = []
        for peli_id in popularidad.index:
            if peli_id not in lista_ya_vistas and peli_id != pelicula_id:
                recomendaciones_ids.append(peli_id)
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

