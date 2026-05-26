import re
import unicodedata
from collections import Counter

from django.db.models import Count, Max, Sum
from django.db.utils import OperationalError, ProgrammingError

from .models import MovieSearchEvent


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
    'historia': 'History',
    'history': 'History',
    'terror': 'Horror',
    'horror': 'Horror',
    'musica': 'Musical',
    'musical': 'Musical',
    'misterio': 'Mystery',
    'mystery': 'Mystery',
    'romance': 'Romance',
    'ciencia ficcion': 'Sci-Fi',
    'ciencia ficción': 'Sci-Fi',
    'sci fi': 'Sci-Fi',
    'scifi': 'Sci-Fi',
    'suspenso': 'Thriller',
    'thriller': 'Thriller',
    'guerra': 'War',
    'war': 'War',
    'western': 'Western',
}


def normalize_query(query):
    normalized = re.sub(r'\s+', ' ', str(query or '').strip().lower())
    return normalized[:180]


def _plain_text(value):
    return (
        unicodedata.normalize('NFKD', str(value or ''))
        .encode('ascii', 'ignore')
        .decode('ascii')
        .lower()
    )


def _normalize_genres(genres):
    normalized = []
    seen = set()

    for genre in genres or []:
        plain = _plain_text(genre).strip()
        canonical = GENRE_ALIASES.get(plain, str(genre or '').strip())

        if not canonical or canonical in seen:
            continue

        seen.add(canonical)
        normalized.append(canonical[:80])

    return normalized[:8]


def _infer_genres_from_query(query):
    plain = _plain_text(query)
    genres = []

    for alias, canonical in GENRE_ALIASES.items():
        alias_plain = _plain_text(alias)
        if re.search(rf'\b{re.escape(alias_plain)}\b', plain):
            genres.append(canonical)

    return _normalize_genres(genres)


def _genre_counter_from_events(events):
    counter = Counter()

    for event in events:
        genres = _normalize_genres(getattr(event, 'genres', []) or [])
        if not genres:
            genres = _infer_genres_from_query(event.query)

        for genre in genres:
            counter[genre] += 1

    return counter


def record_search_event(user, query, results_count=0, genres=None, source='search'):
    normalized = normalize_query(query)
    if not normalized:
        return None

    auth_user = user if getattr(user, 'is_authenticated', False) else None

    try:
        return MovieSearchEvent.objects.create(
            user=auth_user,
            query=str(query).strip()[:180],
            normalized_query=normalized,
            genres=_normalize_genres(genres),
            results_count=max(int(results_count or 0), 0),
            source=str(source or 'search')[:30],
        )
    except (OperationalError, ProgrammingError):
        return None


def build_search_dashboard_signals(limit=8):
    try:
        total_searches = MovieSearchEvent.objects.count()
        unique_queries = (
            MovieSearchEvent.objects
            .values('normalized_query')
            .distinct()
            .count()
        )
        users_with_searches = (
            MovieSearchEvent.objects
            .exclude(user__isnull=True)
            .values('user_id')
            .distinct()
            .count()
        )
        total_results = (
            MovieSearchEvent.objects.aggregate(total=Sum('results_count'))['total']
            or 0
        )
        all_events = list(MovieSearchEvent.objects.only('query', 'genres'))
    except (OperationalError, ProgrammingError):
        return {
            'status': 'needs_migration',
            'active_query': '',
            'metrics': {
                'total_searches': 0,
                'unique_queries': 0,
                'users_with_searches': 0,
                'total_results': 0,
                'average_results': 0,
            },
            'cards': [
                {'label': 'Busquedas', 'value': '0', 'detail': 'pendiente migracion'},
                {'label': 'Terminos', 'value': '0', 'detail': 'sin datos'},
                {'label': 'Busqueda activa', 'value': 'N/A', 'detail': 'sin tabla'},
                {'label': 'Resultados', 'value': '0', 'detail': 'sin datos'},
            ],
            'top_queries': {'labels': [], 'values': []},
            'genre_distribution': {'labels': [], 'values': []},
            'top_genres': [],
            'active_genres': [],
            'recent': [],
            'insights': [
                'Ejecuta las migraciones para empezar a guardar interacciones reales.',
            ],
        }

    top_rows = list(
        MovieSearchEvent.objects
        .values('normalized_query')
        .annotate(
            count=Count('id'),
            latest=Max('created_at'),
            total_results=Sum('results_count'),
        )
        .order_by('-count', '-latest')[:limit]
    )

    top_queries = []
    for row in top_rows:
        latest_event = (
            MovieSearchEvent.objects
            .filter(normalized_query=row['normalized_query'])
            .order_by('-created_at')
            .first()
        )
        label = latest_event.query if latest_event else row['normalized_query']
        top_queries.append({
            'query': label,
            'count': int(row['count']),
            'results': int(row['total_results'] or 0),
        })

    recent_events = list(
        MovieSearchEvent.objects
        .select_related('user')
        .order_by('-created_at')[:limit]
    )

    latest_query = recent_events[0].query if recent_events else ''
    latest_genres = _normalize_genres(recent_events[0].genres) if recent_events else []
    if latest_query and not latest_genres:
        latest_genres = _infer_genres_from_query(latest_query)

    top_query = top_queries[0]['query'] if top_queries else ''
    active_query = latest_query or top_query
    avg_results = round(total_results / total_searches, 1) if total_searches else 0
    genre_counter = _genre_counter_from_events(all_events)
    top_genres = genre_counter.most_common(limit)

    if total_searches:
        insights = [
            f'La senal activa para KNN es la interaccion mas reciente: "{active_query}".',
            f'La senal con mas actividad es "{top_query}".' if top_query else 'Aun no hay una senal dominante.',
            f'Se han registrado {total_searches} interacciones reales dentro de la aplicacion.',
        ]
        status = 'ready'
    else:
        insights = [
            'Aun no hay interacciones registradas; se usara el dataset como base historica.',
            'Cuando los usuarios busquen o abran peliculas, esas senales apareceran aqui.',
        ]
        status = 'empty'

    return {
        'status': status,
        'active_query': active_query,
        'active_genres': latest_genres,
        'top_genres': [genre for genre, _ in top_genres],
        'metrics': {
            'total_searches': total_searches,
            'unique_queries': unique_queries,
            'users_with_searches': users_with_searches,
            'total_results': int(total_results),
            'average_results': avg_results,
        },
        'cards': [
            {'label': 'Interacciones', 'value': f'{total_searches:,}', 'detail': 'busquedas y clics'},
            {'label': 'Senales', 'value': f'{unique_queries:,}', 'detail': 'terminos y peliculas'},
            {'label': 'Senal activa', 'value': active_query[:22] if active_query else 'Sin datos', 'detail': 'KNN reciente'},
            {'label': 'Resultados', 'value': str(avg_results), 'detail': 'promedio TMDB'},
        ],
        'top_queries': {
            'labels': [item['query'] for item in top_queries],
            'values': [item['count'] for item in top_queries],
        },
        'genre_distribution': {
            'labels': [genre for genre, _ in top_genres],
            'values': [count for _, count in top_genres],
        },
        'recent': [
            {
                'query': event.query,
                'genres': _normalize_genres(event.genres) or _infer_genres_from_query(event.query),
                'results': event.results_count,
                'source': event.source,
                'source_label': 'Clic pelicula' if event.source == 'movie_click' else 'Busqueda',
                'user': event.user.username if event.user else 'anonimo',
                'created_at': event.created_at.strftime('%H:%M'),
            }
            for event in recent_events
        ],
        'insights': insights,
    }
