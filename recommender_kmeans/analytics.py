import os
import re
import unicodedata
import warnings
from datetime import datetime
from functools import lru_cache

from .services import CargadorDatosMovieLens, _load_kmeans_dependencies, _load_pandas


GENRE_ALIASES = {
    'accion': 'Action',
    'action': 'Action',
    'aventura': 'Adventure',
    'adventure': 'Adventure',
    'animacion': 'Animation',
    'animation': 'Animation',
    'comedia': 'Comedy',
    'comedy': 'Comedy',
    'crimen': 'Crime',
    'crime': 'Crime',
    'documental': 'Documentary',
    'documentary': 'Documentary',
    'drama': 'Drama',
    'familia': 'Children',
    'family': 'Children',
    'fantasia': 'Fantasy',
    'fantasy': 'Fantasy',
    'terror': 'Horror',
    'horror': 'Horror',
    'musica': 'Musical',
    'musical': 'Musical',
    'misterio': 'Mystery',
    'mystery': 'Mystery',
    'romance': 'Romance',
    'ciencia ficcion': 'Sci-Fi',
    'sci fi': 'Sci-Fi',
    'scifi': 'Sci-Fi',
    'suspenso': 'Thriller',
    'suspense': 'Thriller',
    'thriller': 'Thriller',
    'guerra': 'War',
    'war': 'War',
    'western': 'Western',
}


def _as_int(value):
    return int(value)


def _as_float(value, digits=2):
    return round(float(value), digits)


def _split_genres(series):
    return (
        series.dropna()
        .astype(str)
        .str.split('|')
        .explode()
        .loc[lambda genres: genres != '(no genres listed)']
    )


def _load_movielens():
    cargador = CargadorDatosMovieLens()
    return cargador.obtener_datos()


def _plain_text(value):
    return (
        unicodedata.normalize('NFKD', str(value or ''))
        .encode('ascii', 'ignore')
        .decode('ascii')
        .lower()
    )


def _canonical_genre(value):
    plain = re.sub(r'\s+', ' ', _plain_text(value)).strip()
    return GENRE_ALIASES.get(plain, str(value or '').strip())


def _canonical_genres(genres):
    normalized = []
    seen = set()

    for genre in genres or []:
        canonical = _canonical_genre(genre)
        if not canonical or canonical in seen:
            continue
        seen.add(canonical)
        normalized.append(canonical)

    return normalized


@lru_cache(maxsize=12)
def _build_kmeans_base(n_clusters):
    os.environ.setdefault('LOKY_MAX_CPU_COUNT', '1')
    pd = _load_pandas()
    KMeans, StandardScaler = _load_kmeans_dependencies()
    df_ratings, df_movies = _load_movielens()

    matriz_usuarios = (
        df_ratings.pivot(index='userId', columns='movieId', values='rating')
        .fillna(0)
    )

    total_users = len(matriz_usuarios)
    clusters = max(2, min(int(n_clusters), total_users))

    scaler = StandardScaler()
    matriz_escalada = scaler.fit_transform(matriz_usuarios)

    modelo = KMeans(n_clusters=clusters, random_state=42, n_init=10)
    with warnings.catch_warnings():
        warnings.filterwarnings(
            'ignore',
            message='Could not find the number of physical cores.*',
        )
        clusters_asignados = modelo.fit_predict(matriz_escalada)

    df_clusters = pd.DataFrame(
        {'cluster': clusters_asignados},
        index=matriz_usuarios.index,
    )

    cluster_counts = df_clusters['cluster'].value_counts().sort_index()
    ratings_cluster = (
        df_ratings
        .merge(df_clusters, left_on='userId', right_index=True)
        .merge(df_movies, on='movieId', how='left')
    )
    ratings_genres = ratings_cluster.copy()
    ratings_genres['genre'] = ratings_genres['genres'].str.split('|')
    ratings_genres = ratings_genres.explode('genre')
    ratings_genres = ratings_genres[
        ratings_genres['genre'].notna()
        & (ratings_genres['genre'] != '(no genres listed)')
    ]

    cluster_genre_scores = (
        ratings_genres
        .groupby(['cluster', 'genre'])
        .agg(
            ratings=('rating', 'count'),
            average_rating=('rating', 'mean'),
            total_rating=('rating', 'sum'),
        )
        .reset_index()
    )

    cluster_profiles = []
    for cluster_id, users_count in cluster_counts.items():
        cluster_rows = ratings_cluster[ratings_cluster['cluster'] == cluster_id]
        genres = _split_genres(cluster_rows['genres'])
        top_genre = genres.value_counts().index[0] if not genres.empty else 'Sin genero'
        avg_rating = cluster_rows['rating'].mean() if not cluster_rows.empty else 0
        unique_movies = cluster_rows['movieId'].nunique()

        cluster_profiles.append({
            'cluster': _as_int(cluster_id) + 1,
            'users': _as_int(users_count),
            'average_rating': _as_float(avg_rating),
            'movies': _as_int(unique_movies),
            'top_genre': str(top_genre),
        })

    return {
        'clusters': clusters,
        'matriz_usuarios': matriz_usuarios,
        'df_clusters': df_clusters,
        'cluster_profiles': cluster_profiles,
        'cluster_genre_scores': cluster_genre_scores,
        'inertia': float(modelo.inertia_),
    }


def build_dataset_overview(search_signals=None):
    df_ratings, df_movies = _load_movielens()
    search_metrics = (search_signals or {}).get('metrics', {})
    app_users = int(search_metrics.get('users_with_searches') or 0)
    app_searches = int(search_metrics.get('total_searches') or 0)
    app_results = int(search_metrics.get('total_results') or 0)
    unique_queries = int(search_metrics.get('unique_queries') or 0)

    total_users = df_ratings['userId'].nunique()
    rated_movies = df_ratings['movieId'].nunique()
    total_movies = len(df_movies)
    total_ratings = len(df_ratings)
    avg_rating = df_ratings['rating'].mean()
    possible_interactions = max(total_users * rated_movies, 1)
    sparsity = (1 - (total_ratings / possible_interactions)) * 100

    rating_distribution = (
        df_ratings['rating']
        .value_counts()
        .sort_index()
        .reset_index()
    )
    rating_distribution.columns = ['rating', 'count']

    genre_distribution = _split_genres(df_movies['genres']).value_counts().head(8)

    top_movie_counts = (
        df_ratings['movieId']
        .value_counts()
        .head(5)
        .rename_axis('movieId')
        .reset_index(name='ratings')
    )
    top_movies = top_movie_counts.merge(df_movies, on='movieId', how='left')

    dominant_genre = genre_distribution.index[0] if not genre_distribution.empty else 'Sin genero'
    most_rated = top_movies.iloc[0]['title'] if not top_movies.empty else 'Sin datos'

    return {
        'cards': [
            {
                'label': 'Usuarios',
                'value': f'{_as_int(total_users):,} + {app_users:,}',
                'detail': 'MovieLens + usuarios con actividad',
            },
            {
                'label': 'Peliculas',
                'value': f'{_as_int(total_movies):,} + {app_results:,}',
                'detail': 'catalogo local + resultados TMDB',
            },
            {
                'label': 'Ratings',
                'value': f'{_as_int(total_ratings):,} + {app_searches:,}',
                'detail': 'ratings historicos + interacciones',
            },
            {
                'label': 'Sparsity',
                'value': f'{_as_float(sparsity)}%',
                'detail': f'{unique_queries:,} terminos reales',
            },
        ],
        'rating_distribution': {
            'labels': [str(item.rating) for item in rating_distribution.itertuples()],
            'values': [_as_int(item.count) for item in rating_distribution.itertuples()],
        },
        'genre_distribution': {
            'labels': [str(label) for label in genre_distribution.index.tolist()],
            'values': [_as_int(value) for value in genre_distribution.values.tolist()],
        },
        'top_movies': [
            {
                'title': str(item.title),
                'ratings': _as_int(item.ratings),
            }
            for item in top_movies.itertuples()
        ],
        'insights': [
            f'La calificacion promedio global es {_as_float(avg_rating)} sobre 5.',
            f'El genero mas frecuente en el catalogo local es {dominant_genre}.',
            (
                f'Las interacciones reales ya suman {app_searches} eventos sobre el historico MovieLens.'
                if app_searches
                else f'La pelicula con mas calificaciones en MovieLens es {most_rated}.'
            ),
        ],
    }


def build_kmeans_analysis(
    n_clusters=6,
    focus_movie_id=None,
    focus_movie_ids=None,
    focus_title='',
    focus_genres=None,
):
    base = _build_kmeans_base(int(n_clusters))
    clusters = base['clusters']
    matriz_usuarios = base['matriz_usuarios']
    df_clusters = base['df_clusters']
    cluster_profiles = base['cluster_profiles']
    cluster_genre_scores = base['cluster_genre_scores']

    largest_cluster = max(cluster_profiles, key=lambda item: item['users'])
    best_cluster = max(cluster_profiles, key=lambda item: item['average_rating'])
    focus_cluster = None
    focus_genre_names = _canonical_genres(focus_genres)
    focus_ids = []

    for movie_id in list(focus_movie_ids or []) + [focus_movie_id]:
        if movie_id is None:
            continue
        try:
            movie_id = int(movie_id)
        except (TypeError, ValueError):
            continue
        if movie_id in matriz_usuarios.columns and movie_id not in focus_ids:
            focus_ids.append(movie_id)

    if focus_ids:
        focus_ratings = matriz_usuarios[focus_ids].where(matriz_usuarios[focus_ids] > 0)
        focus_frame = df_clusters.copy()
        focus_frame['rating'] = focus_ratings.mean(axis=1)
        focus_frame = focus_frame[focus_frame['rating'].notna()]

        if not focus_frame.empty:
            focus_summary = (
                focus_frame
                .groupby('cluster')['rating']
                .agg(['count', 'mean'])
                .sort_values(['count', 'mean'], ascending=[False, False])
            )
            focus_cluster_id = int(focus_summary.index[0])
            focus_cluster = {
                'cluster': focus_cluster_id + 1,
                'users': int(focus_summary.iloc[0]['count']),
                'average_rating': _as_float(focus_summary.iloc[0]['mean']),
                'movies': len(focus_ids),
            }

    genre_focus_cluster = None
    genre_affinity_rows = []
    historical_top_genre = (
        cluster_genre_scores
        .groupby('genre')['ratings']
        .sum()
        .sort_values(ascending=False)
    )
    historical_top_genre_name = (
        str(historical_top_genre.index[0])
        if not historical_top_genre.empty
        else 'Sin genero'
    )

    if focus_genre_names:
        focus_scores = cluster_genre_scores[
            cluster_genre_scores['genre'].isin(focus_genre_names)
        ].copy()

        if not focus_scores.empty:
            focus_scores['affinity'] = focus_scores['ratings'] * focus_scores['average_rating']
            genre_summary = (
                focus_scores
                .groupby('cluster')
                .agg(
                    affinity=('affinity', 'sum'),
                    ratings=('ratings', 'sum'),
                    average_rating=('average_rating', 'mean'),
                )
                .sort_values(['affinity', 'ratings'], ascending=[False, False])
            )

            top_cluster_id = int(genre_summary.index[0])
            top_genre_row = (
                focus_scores[focus_scores['cluster'] == top_cluster_id]
                .sort_values(['affinity', 'ratings'], ascending=[False, False])
                .iloc[0]
            )
            genre_focus_cluster = {
                'cluster': top_cluster_id + 1,
                'genre': str(top_genre_row['genre']),
                'ratings': int(genre_summary.iloc[0]['ratings']),
                'average_rating': _as_float(genre_summary.iloc[0]['average_rating']),
            }

            for cluster_id, row in genre_summary.sort_index().iterrows():
                top_row = (
                    focus_scores[focus_scores['cluster'] == cluster_id]
                    .sort_values(['affinity', 'ratings'], ascending=[False, False])
                    .iloc[0]
                )
                genre_affinity_rows.append({
                    'cluster': int(cluster_id) + 1,
                    'affinity': _as_float(row['affinity'], 0),
                    'ratings': int(row['ratings']),
                    'searched_genre': str(top_row['genre']),
                })

    affinity_by_cluster = {
        item['cluster']: item
        for item in genre_affinity_rows
    }
    cluster_profiles = [
        {
            **item,
            'searched_genre': affinity_by_cluster.get(item['cluster'], {}).get('searched_genre', 'Sin senal'),
            'search_score': affinity_by_cluster.get(item['cluster'], {}).get('ratings', 0),
        }
        for item in cluster_profiles
    ]

    if genre_affinity_rows:
        chart_labels = [f'C{item["cluster"]}' for item in genre_affinity_rows]
        chart_values = [item['ratings'] for item in genre_affinity_rows]
    else:
        chart_labels = [f'C{item["cluster"]}' for item in cluster_profiles]
        chart_values = [item['users'] for item in cluster_profiles]

    return {
        'generated_at': datetime.now().strftime('%H:%M:%S'),
        'cards': [
            {'label': 'Clusters', 'value': str(clusters), 'detail': 'grupos entrenados'},
            {
                'label': 'Genero buscado' if focus_genre_names else 'Genero historico',
                'value': focus_genre_names[0] if focus_genre_names else historical_top_genre_name,
                'detail': 'senal de busquedas' if focus_genre_names else 'MovieLens',
            },
            {
                'label': 'Cluster por genero' if genre_focus_cluster else 'Mayor cluster',
                'value': f"C{genre_focus_cluster['cluster']}" if genre_focus_cluster else f"C{largest_cluster['cluster']}",
                'detail': (
                    f"{genre_focus_cluster['genre']} / {genre_focus_cluster['ratings']} ratings"
                    if genre_focus_cluster
                    else f"{largest_cluster['users']} usuarios"
                ),
            },
            {
                'label': 'Cluster peliculas' if focus_cluster else 'Inercia',
                'value': f"C{focus_cluster['cluster']}" if focus_cluster else f'{_as_float(base["inertia"], 0):,.0f}',
                'detail': (
                    f"{focus_cluster['users']} usuarios / {focus_cluster['movies']} peliculas"
                    if focus_cluster
                    else 'cohesion interna'
                ),
            },
        ],
        'cluster_distribution': {
            'labels': chart_labels,
            'values': chart_values,
        },
        'cluster_profiles': cluster_profiles,
        'insights': [
            (
                f"Los generos mas buscados se comparan contra el historico MovieLens por cluster."
                if focus_genre_names
                else f"Sin generos buscados, domina el genero historico {historical_top_genre_name}."
            ),
            (
                f"El cluster C{genre_focus_cluster['cluster']} concentra mas afinidad con {genre_focus_cluster['genre']}."
                if genre_focus_cluster
                else f"El cluster C{best_cluster['cluster']} tiene el promedio de rating mas alto."
            ),
            'K-Means combina segmentos historicos de usuarios con categorias buscadas en la aplicacion.',
        ],
    }


def build_web_genre_kmeans_analysis(search_signals, n_clusters=3):
    pd = _load_pandas()
    KMeans, _ = _load_kmeans_dependencies()
    genre_chart = search_signals.get('genre_distribution') or {'labels': [], 'values': []}
    labels = list(genre_chart.get('labels') or [])
    values = [int(value or 0) for value in genre_chart.get('values') or []]
    active_genres = set(_canonical_genres(search_signals.get('active_genres') or []))

    if not labels:
        return {
            'generated_at': datetime.now().strftime('%H:%M:%S'),
            'mode': 'web',
            'cards': [
                {'label': 'Clusters', 'value': '0', 'detail': 'sin actividad web'},
                {'label': 'Genero lider', 'value': 'Sin datos', 'detail': 'web'},
                {'label': 'Interacciones', 'value': '0', 'detail': 'busquedas y clics'},
                {'label': 'Modo', 'value': 'Web', 'detail': 'MovieLens desactivado'},
            ],
            'cluster_distribution': {'labels': [], 'values': []},
            'cluster_profiles': [],
            'insights': [
                'No hay generos web suficientes para agrupar.',
                'Realiza busquedas o abre peliculas para crear senales.',
            ],
        }

    features = pd.DataFrame({
        'genre': labels,
        'count': values,
        'active': [1 if label in active_genres else 0 for label in labels],
    })
    groups = max(1, min(int(n_clusters), len(features), 6))

    if groups == 1:
        features['cluster'] = 0
    else:
        os.environ.setdefault('LOKY_MAX_CPU_COUNT', '1')
        model = KMeans(n_clusters=groups, random_state=42, n_init=10)
        with warnings.catch_warnings():
            warnings.filterwarnings(
                'ignore',
                message='Could not find the number of physical cores.*',
            )
            features['cluster'] = model.fit_predict(features[['count', 'active']])

    grouped = (
        features
        .groupby('cluster')
        .agg(
            interactions=('count', 'sum'),
            genres=('genre', 'count'),
            active=('active', 'sum'),
        )
        .sort_values('interactions', ascending=False)
    )

    cluster_number = {
        cluster_id: index + 1
        for index, cluster_id in enumerate(grouped.index.tolist())
    }
    profiles = []

    for cluster_id, row in grouped.iterrows():
        cluster_rows = features[features['cluster'] == cluster_id].sort_values('count', ascending=False)
        top_genre = str(cluster_rows.iloc[0]['genre'])
        profiles.append({
            'cluster': cluster_number[cluster_id],
            'users': int(row['interactions']),
            'average_rating': 'Web',
            'movies': int(row['genres']),
            'top_genre': top_genre,
            'searched_genre': top_genre,
            'search_score': int(cluster_rows.iloc[0]['count']),
        })

    leader = profiles[0]

    return {
        'generated_at': datetime.now().strftime('%H:%M:%S'),
        'mode': 'web',
        'cards': [
            {'label': 'Clusters', 'value': str(groups), 'detail': 'generos web'},
            {'label': 'Genero lider', 'value': leader['top_genre'], 'detail': 'mas actividad'},
            {'label': 'Interacciones', 'value': f'{sum(values):,}', 'detail': 'busquedas y clics'},
            {'label': 'Modo', 'value': 'Web', 'detail': 'MovieLens desactivado'},
        ],
        'cluster_distribution': {
            'labels': [f'C{item["cluster"]}' for item in profiles],
            'values': [item['users'] for item in profiles],
        },
        'cluster_profiles': profiles,
        'insights': [
            'K-Means esta agrupando generos detectados desde actividad web.',
            f'El genero con mayor peso actual es {leader["top_genre"]}.',
            'MovieLens esta desactivado para que las busquedas anteriores del dataset no influyan.',
        ],
    }
