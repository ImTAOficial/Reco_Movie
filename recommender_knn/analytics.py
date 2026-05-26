import re
import unicodedata
from datetime import datetime
from functools import lru_cache
from math import sqrt

from .services import CargadorDatosMovieLens, _load_nearest_neighbors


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


@lru_cache(maxsize=12)
def _prepared_knn(n_neighbors):
    NearestNeighbors = _load_nearest_neighbors()
    df_ratings, df_movies = _load_movielens()

    matriz_usuarios = (
        df_ratings.pivot(index='userId', columns='movieId', values='rating')
        .fillna(0)
    )
    matriz_items = matriz_usuarios.T
    total_items = len(matriz_items)
    neighbors = max(2, min(int(n_neighbors), total_items - 1))

    modelo = NearestNeighbors(
        n_neighbors=min(neighbors + 1, total_items),
        metric='cosine',
        algorithm='brute',
    )
    modelo.fit(matriz_items)

    return df_ratings, df_movies, matriz_items, modelo, neighbors


def _normalize_text(value):
    ascii_text = (
        unicodedata.normalize('NFKD', str(value or ''))
        .encode('ascii', 'ignore')
        .decode('ascii')
        .lower()
    )
    return re.sub(r'[^a-z0-9]+', ' ', ascii_text).strip()


def _select_movie_from_search(df_movies, df_ratings, search_query=None):
    rating_counts = df_ratings['movieId'].value_counts()

    if search_query:
        normalized_query = _normalize_text(search_query)
        terms = [term for term in normalized_query.split() if len(term) > 1]

        if terms:
            candidates = df_movies.copy()
            candidates['normalized_title'] = candidates['title'].map(_normalize_text)
            candidates['match_score'] = candidates['normalized_title'].apply(
                lambda title: sum(1 for term in terms if term in title)
            )
            candidates = candidates[candidates['match_score'] > 0].copy()

            if not candidates.empty:
                candidates['ratings_count'] = candidates['movieId'].map(rating_counts).fillna(0)
                candidates = candidates.sort_values(
                    ['match_score', 'ratings_count'],
                    ascending=[False, False],
                )
                selected = candidates.iloc[0]
                return int(selected['movieId']), {
                    'mode': 'search',
                    'query': search_query,
                    'matched_title': str(selected['title']),
                }

    fallback_movie_id = _as_int(rating_counts.index[0])
    return fallback_movie_id, {
        'mode': 'dataset',
        'query': '',
        'matched_title': '',
    }


def _cosine_similarity(left, right):
    left_set = set(left or [])
    right_set = set(right or [])

    if not left_set or not right_set:
        return 0

    dot = len(left_set & right_set)
    denominator = sqrt(len(left_set)) * sqrt(len(right_set))
    if not denominator:
        return 0
    return (dot / denominator) * 100


def resolve_movie_ids_from_queries(queries, limit=8):
    df_ratings, df_movies = _load_movielens()
    movie_ids = []
    seen = set()

    for query in queries[:limit]:
        movie_id, selection = _select_movie_from_search(
            df_movies,
            df_ratings,
            search_query=query,
        )

        if selection['mode'] != 'search' or movie_id in seen:
            continue

        seen.add(movie_id)
        movie_ids.append(movie_id)

    return movie_ids


def build_knn_analysis(n_neighbors=8, search_query=None):
    df_ratings, df_movies, matriz_items, modelo, neighbors = _prepared_knn(int(n_neighbors))

    selected_movie_id, selection = _select_movie_from_search(
        df_movies,
        df_ratings,
        search_query=search_query,
    )

    if selected_movie_id not in matriz_items.index:
        selected_movie_id = _as_int(df_ratings['movieId'].value_counts().index[0])

    vector_pelicula = matriz_items.loc[selected_movie_id].values.reshape(1, -1)
    distances, indices = modelo.kneighbors(vector_pelicula)

    movie_lookup = df_movies.set_index('movieId')
    rating_counts = df_ratings['movieId'].value_counts()
    selected_movie = movie_lookup.loc[selected_movie_id]

    similar_movies = []
    for distance, index in zip(distances[0], indices[0]):
        similar_movie_id = _as_int(matriz_items.index[index])
        if similar_movie_id == selected_movie_id:
            continue

        if similar_movie_id not in movie_lookup.index:
            continue

        movie = movie_lookup.loc[similar_movie_id]
        similarity = max(0, (1 - float(distance)) * 100)
        similar_movies.append({
            'movie_id': similar_movie_id,
            'title': str(movie['title']),
            'genres': str(movie['genres']),
            'similarity': _as_float(similarity),
            'ratings': _as_int(rating_counts.get(similar_movie_id, 0)),
        })

        if len(similar_movies) == neighbors:
            break

    similarities = [item['similarity'] for item in similar_movies]
    avg_similarity = sum(similarities) / len(similarities) if similarities else 0
    genre_counts = _split_genres(
        df_movies[df_movies['movieId'].isin([item['movie_id'] for item in similar_movies])]['genres']
    ).value_counts().head(6)

    selected_title = str(selected_movie['title'])
    strongest_match = similar_movies[0]['title'] if similar_movies else 'Sin coincidencias'
    source_detail = (
        f"busqueda: {selection['query']}"
        if selection['mode'] == 'search'
        else 'dataset historico'
    )

    return {
        'generated_at': datetime.now().strftime('%H:%M:%S'),
        'selected_movie': {
            'movie_id': selected_movie_id,
            'title': selected_title,
            'genres': str(selected_movie['genres']),
            'ratings': _as_int(rating_counts.get(selected_movie_id, 0)),
            'selection': selection,
        },
        'cards': [
            {'label': 'Pelicula base', 'value': selected_title[:22], 'detail': source_detail},
            {'label': 'Vecinos', 'value': str(len(similar_movies)), 'detail': 'similitud coseno'},
            {'label': 'Similitud media', 'value': f'{_as_float(avg_similarity)}%', 'detail': 'entre vecinos'},
            {'label': 'Ratings base', 'value': f'{_as_int(rating_counts.get(selected_movie_id, 0)):,}', 'detail': 'interacciones'},
        ],
        'similarity_chart': {
            'labels': [item['title'] for item in similar_movies],
            'values': [item['similarity'] for item in similar_movies],
        },
        'genre_chart': {
            'labels': [str(label) for label in genre_counts.index.tolist()],
            'values': [_as_int(value) for value in genre_counts.values.tolist()],
        },
        'neighbors': similar_movies,
        'insights': [
            f'KNN tomo como base "{selected_title}" para responder a las busquedas recientes.',
            f'La pelicula mas cercana a {selected_title} es {strongest_match}.',
            f'La similitud promedio del grupo cercano es {_as_float(avg_similarity)}%.',
        ],
    }


def build_web_signal_knn_analysis(search_signals, n_neighbors=8):
    active_query = search_signals.get('active_query') or 'Sin senal'
    active_genres = search_signals.get('active_genres') or []
    recent = search_signals.get('recent') or []
    neighbors = []
    limit = max(2, min(int(n_neighbors), 15))

    for event in recent:
        if event.get('query') == active_query and event.get('source') == 'movie_click':
            continue

        genres = event.get('genres') or []
        similarity = _cosine_similarity(active_genres, genres)
        if not similarity and event.get('query') == active_query:
            similarity = 100

        neighbors.append({
            'movie_id': None,
            'title': event.get('query') or 'Sin titulo',
            'genres': ', '.join(genres) if genres else 'Sin genero detectado',
            'similarity': _as_float(similarity),
            'ratings': int(event.get('results') or 0),
        })

    neighbors = sorted(
        neighbors,
        key=lambda item: (item['similarity'], item['ratings']),
        reverse=True,
    )[:limit]
    similarities = [item['similarity'] for item in neighbors]
    avg_similarity = sum(similarities) / len(similarities) if similarities else 0

    return {
        'generated_at': datetime.now().strftime('%H:%M:%S'),
        'mode': 'web',
        'selected_movie': {
            'movie_id': None,
            'title': active_query,
            'genres': ', '.join(active_genres) if active_genres else 'Sin genero detectado',
            'ratings': len(recent),
            'selection': {
                'mode': 'web',
                'query': active_query,
                'matched_title': active_query,
            },
        },
        'cards': [
            {'label': 'Senal activa', 'value': active_query[:22], 'detail': 'actividad web'},
            {'label': 'Vecinos', 'value': str(len(neighbors)), 'detail': 'coseno por genero'},
            {'label': 'Similitud media', 'value': f'{_as_float(avg_similarity)}%', 'detail': 'interacciones cercanas'},
            {'label': 'Generos activos', 'value': str(len(active_genres)), 'detail': 'sin MovieLens'},
        ],
        'similarity_chart': {
            'labels': [item['title'] for item in neighbors],
            'values': [item['similarity'] for item in neighbors],
        },
        'genre_chart': search_signals.get('genre_distribution') or {'labels': [], 'values': []},
        'neighbors': neighbors,
        'insights': [
            f'KNN esta usando solo actividad web reciente para "{active_query}".',
            'La similitud se calcula con coincidencia coseno entre generos detectados.',
            'MovieLens esta desactivado en este modo.',
        ],
    }
