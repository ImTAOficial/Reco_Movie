from .services import TMDBConfigurationError, TMDBRequestError, get_cached_movie_genres


def movie_navigation(request):
    try:
        genres = get_cached_movie_genres()
    except (TMDBConfigurationError, TMDBRequestError):
        genres = []

    return {
        'movie_genres': genres,
    }
