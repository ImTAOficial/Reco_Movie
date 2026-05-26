import time
from datetime import datetime

from movies.search_tracking import build_search_dashboard_signals
from recommender_kmeans.analytics import (
    build_dataset_overview,
    build_kmeans_analysis,
    build_web_genre_kmeans_analysis,
)
from recommender_knn.analytics import (
    build_knn_analysis,
    build_web_signal_knn_analysis,
    resolve_movie_ids_from_queries,
)
from .online_users import get_online_user_count


_CACHE = {}
_CACHE_TTL_SECONDS = 30


def _bounded_int(value, default, minimum, maximum):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default

    return max(minimum, min(number, maximum))


def _bool_param(value, default=True):
    if value is None:
        return default
    return str(value).lower() in {'1', 'true', 'yes', 'on'}


def _build_web_overview(search_signals):
    metrics = search_signals.get('metrics', {})
    total = int(metrics.get('total_searches') or 0)
    unique = int(metrics.get('unique_queries') or 0)
    users = int(metrics.get('users_with_searches') or 0)
    results = int(metrics.get('total_results') or 0)

    return {
        'cards': [
            {'label': 'Usuarios', 'value': f'{users:,}', 'detail': 'con actividad web'},
            {'label': 'Interacciones', 'value': f'{total:,}', 'detail': 'busquedas y clics'},
            {'label': 'Senales', 'value': f'{unique:,}', 'detail': 'terminos y peliculas'},
            {'label': 'Resultados', 'value': f'{results:,}', 'detail': 'TMDB acumulado'},
        ],
        'rating_distribution': search_signals.get('top_queries') or {'labels': [], 'values': []},
        'genre_distribution': search_signals.get('genre_distribution') or {'labels': [], 'values': []},
        'top_movies': [],
        'insights': [
            'MovieLens esta desactivado: este resumen usa solo actividad web.',
            'Las graficas muestran senales frecuentes y generos detectados en la plataforma.',
            'Activa el historico para comparar contra MovieLens.',
        ],
    }


def build_model_dashboard_payload(
    n_clusters=6,
    n_neighbors=8,
    include_dataset=True,
    force_refresh=False,
):
    clusters = _bounded_int(n_clusters, 6, 2, 12)
    neighbors = _bounded_int(n_neighbors, 8, 2, 15)
    include_dataset = _bool_param(include_dataset, default=True)
    search_signals = build_search_dashboard_signals()
    active_query = search_signals.get('active_query') or ''
    active_queries = search_signals.get('top_queries', {}).get('labels', [])
    focus_genres = (
        list(search_signals.get('active_genres', []))
        + list(search_signals.get('top_genres', []))
    )
    cache_key = (
        include_dataset,
        clusters,
        neighbors,
        active_query,
        tuple(active_queries),
        tuple(focus_genres),
    )
    now = time.monotonic()

    cached = _CACHE.get(cache_key)
    if cached and not force_refresh and now - cached['created_at'] < _CACHE_TTL_SECONDS:
        payload = dict(cached['payload'])
        payload['cache'] = 'hit'
        return payload

    try:
        payload = {
            'status': 'ok',
            'cache': 'refresh',
            'generated_at': datetime.now().strftime('%H:%M:%S'),
            'dataset_mode': 'hybrid' if include_dataset else 'web',
            'include_dataset': include_dataset,
            'online_users': get_online_user_count(),
            'searches': search_signals,
        }

        if include_dataset:
            payload['overview'] = build_dataset_overview(search_signals=search_signals)
            payload['knn'] = build_knn_analysis(
                n_neighbors=neighbors,
                search_query=active_query,
            )
            focus_movie_ids = resolve_movie_ids_from_queries(active_queries)
            payload['kmeans'] = build_kmeans_analysis(
                n_clusters=clusters,
                focus_movie_id=payload['knn']['selected_movie']['movie_id'],
                focus_movie_ids=focus_movie_ids,
                focus_title=payload['knn']['selected_movie']['title'],
                focus_genres=focus_genres,
            )
        else:
            payload['overview'] = _build_web_overview(search_signals)
            payload['knn'] = build_web_signal_knn_analysis(
                search_signals,
                n_neighbors=neighbors,
            )
            payload['kmeans'] = build_web_genre_kmeans_analysis(
                search_signals,
                n_clusters=clusters,
            )
    except RuntimeError as exc:
        payload = {
            'status': 'needs_dependencies',
            'generated_at': datetime.now().strftime('%H:%M:%S'),
            'message': str(exc),
        }
    except FileNotFoundError as exc:
        payload = {
            'status': 'dataset_missing',
            'generated_at': datetime.now().strftime('%H:%M:%S'),
            'message': f'No se encontro el dataset requerido: {exc.filename}',
        }

    _CACHE[cache_key] = {
        'created_at': now,
        'payload': payload,
    }
    return payload
