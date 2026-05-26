from asgiref.sync import sync_to_async
from django.shortcuts import render

from core.models import UserProfile

from .services import (
    TMDBConfigurationError,
    TMDBRequestError,
    get_movie_detail,
    get_movie_genres,
    get_popular_movies,
    get_upcoming_movies,
    discover_movies_by_genre,
    search_movies as search_tmdb_movies,
)
from .search_tracking import record_search_event


def _get_role(user):
    if not user or not user.is_authenticated:
        return None

    if user.is_superuser:
        return UserProfile.ROLE_ADMIN

    try:
        return user.profile.role
    except UserProfile.DoesNotExist:
        return UserProfile.ROLE_CLIENT


def _build_session_user(user):
    if not user or not user.is_authenticated:
        return None

    role = _get_role(user)
    return {
        'username': user.username,
        'display_name': user.get_full_name() or user.username,
        'role': role,
        'role_label': dict(UserProfile.ROLE_CHOICES).get(role, 'Cliente'),
        'is_admin': role == UserProfile.ROLE_ADMIN,
    }


async def _session_user_from_request(request):
    user = await request.auser()
    return await sync_to_async(_build_session_user)(user)


async def _remember_movie_interaction(request, interaction):
    await sync_to_async(request.session.__setitem__, thread_sensitive=True)(
        'movie_interaction',
        interaction,
    )


async def _genres_from_search_results(movies):
    genre_ids = []
    seen = set()

    for movie in movies[:10]:
        for genre_id in movie.get('genre_ids', []):
            if genre_id in seen:
                continue
            seen.add(genre_id)
            genre_ids.append(genre_id)

    if not genre_ids:
        return []

    try:
        genres = await get_movie_genres()
    except (TMDBConfigurationError, TMDBRequestError):
        return []

    genre_lookup = {
        genre.get('id'): genre.get('name')
        for genre in genres
    }
    return [
        genre_lookup[genre_id]
        for genre_id in genre_ids
        if genre_lookup.get(genre_id)
    ]


async def catalog(request):
    session_user = await _session_user_from_request(request)
    movies = []
    upcoming_movies = []
    error = ''

    try:
        movies = await get_popular_movies()
        upcoming_movies = await get_upcoming_movies()
    except (TMDBConfigurationError, TMDBRequestError) as exc:
        error = str(exc)

    return render(request, 'movies/catalog.html', {
        'page_id': 'movies',
        'session_user': session_user,
        'movies': movies,
        'upcoming_movies': upcoming_movies,
        'hero_movie': movies[0] if movies else None,
        'catalog_error': error,
    })


async def search(request):
    session_user = await _session_user_from_request(request)
    query = request.GET.get('q', '').strip()
    movies = []
    error = ''

    if query:
        try:
            movies = await search_tmdb_movies(query)
            search_genres = await _genres_from_search_results(movies)
            user = await request.auser()
            await sync_to_async(record_search_event, thread_sensitive=True)(
                user,
                query,
                len(movies),
                search_genres,
                'search',
            )
            await _remember_movie_interaction(request, {
                'type': 'search',
                'label': query,
                'query': query,
            })
        except (TMDBConfigurationError, TMDBRequestError) as exc:
            error = str(exc)

    return render(request, 'movies/search.html', {
        'page_id': 'movies',
        'session_user': session_user,
        'query': query,
        'movies': movies,
        'catalog_error': error,
    })


async def genre(request, genre_id):
    session_user = await _session_user_from_request(request)
    movies = []
    genres = []
    genre_name = 'Genero'
    error = ''

    try:
        genres = await get_movie_genres()
        genre = next((item for item in genres if item.get('id') == genre_id), None)
        genre_name = genre.get('name') if genre else genre_name
        movies = await discover_movies_by_genre(genre_id)
        await _remember_movie_interaction(request, {
            'type': 'genre',
            'label': genre_name,
            'genre_id': genre_id,
        })
    except (TMDBConfigurationError, TMDBRequestError) as exc:
        error = str(exc)

    return render(request, 'movies/genre.html', {
        'page_id': 'movies',
        'session_user': session_user,
        'genre_name': genre_name,
        'movies': movies,
        'catalog_error': error,
    })


async def detail(request, movie_id):
    session_user = await _session_user_from_request(request)
    movie = None
    error = ''

    try:
        movie = await get_movie_detail(movie_id)
        if movie:
            user = await request.auser()
            await sync_to_async(record_search_event, thread_sensitive=True)(
                user,
                movie['title'],
                1,
                movie.get('genres', []),
                'movie_click',
            )
            await _remember_movie_interaction(request, {
                'type': 'movie',
                'label': movie['title'],
                'movie_id': movie_id,
            })
    except (TMDBConfigurationError, TMDBRequestError) as exc:
        error = str(exc)

    return render(request, 'movies/detail.html', {
        'page_id': 'movies',
        'session_user': session_user,
        'movie': movie,
        'catalog_error': error,
    })
