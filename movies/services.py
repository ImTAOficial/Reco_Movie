import asyncio
import json
from functools import lru_cache
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings


class TMDBConfigurationError(Exception):
    pass


class TMDBRequestError(Exception):
    pass


class TMDBClient:
    def __init__(self):
        self.api_token = settings.TMDB_API_TOKEN
        self.base_url = settings.TMDB_API_BASE_URL.rstrip('/')
        self.image_base_url = settings.TMDB_IMAGE_BASE_URL.rstrip('/')
        self.language = settings.TMDB_DEFAULT_LANGUAGE

        if not self.api_token:
            raise TMDBConfigurationError('Falta configurar TMDB_API_TOKEN.')

    async def get_popular_movies(self, page=1):
        data = await asyncio.to_thread(
            self._get_json,
            '/movie/popular',
            {'language': self.language, 'page': page},
        )
        return [self._normalize_movie(movie) for movie in data.get('results', [])]

    async def get_upcoming_movies(self, page=1):
        data = await asyncio.to_thread(
            self._get_json,
            '/movie/upcoming',
            {'language': self.language, 'page': page},
        )
        return [self._normalize_movie(movie) for movie in data.get('results', [])]

    async def get_movie_genres(self):
        return await asyncio.to_thread(get_cached_movie_genres)

    async def discover_movies_by_genre(self, genre_id, page=1):
        data = await asyncio.to_thread(
            self._get_json,
            '/discover/movie',
            {
                'language': self.language,
                'page': page,
                'with_genres': genre_id,
                'sort_by': 'popularity.desc',
                'include_adult': 'false',
            },
        )
        return [self._normalize_movie(movie) for movie in data.get('results', [])]

    async def search_movies(self, query, page=1):
        data = await asyncio.to_thread(
            self._get_json,
            '/search/movie',
            {
                'language': self.language,
                'page': page,
                'query': query,
                'include_adult': 'false',
            },
        )
        return [self._normalize_movie(movie) for movie in data.get('results', [])]

    async def get_movie_detail(self, movie_id):
        data = await asyncio.to_thread(
            self._get_json,
            f'/movie/{movie_id}',
            {'language': self.language},
        )
        return self._normalize_movie_detail(data)

    async def get_movie_recommendations(self, movie_id, page=1):
        data = await asyncio.to_thread(
            self._get_json,
            f'/movie/{movie_id}/recommendations',
            {'language': self.language, 'page': page},
        )
        return [self._normalize_movie(movie) for movie in data.get('results', [])]

    def _get_json(self, path, params):
        url = f'{self.base_url}{path}?{urlencode(params)}'
        request = Request(
            url,
            headers={
                'Authorization': f'Bearer {self.api_token}',
                'accept': 'application/json',
            },
        )

        try:
            with urlopen(request, timeout=12) as response:
                return json.loads(response.read().decode('utf-8'))
        except HTTPError as error:
            raise TMDBRequestError(f'TMDB respondio con estado {error.code}.') from error
        except URLError as error:
            raise TMDBRequestError('No se pudo conectar con TMDB.') from error
        except TimeoutError as error:
            raise TMDBRequestError('La solicitud a TMDB tomo demasiado tiempo.') from error

    def _image_url(self, path, size='w500'):
        if not path:
            return ''
        return f'{self.image_base_url}/{size}{path}'

    def _normalize_movie(self, movie):
        return {
            'id': movie.get('id'),
            'title': movie.get('title') or movie.get('name') or 'Sin titulo',
            'overview': movie.get('overview') or 'Sin sinopsis disponible.',
            'release_date': movie.get('release_date') or '',
            'vote_average': movie.get('vote_average') or 0,
            'genre_ids': movie.get('genre_ids') or [],
            'poster_url': self._image_url(movie.get('poster_path'), 'w500'),
            'backdrop_url': self._image_url(movie.get('backdrop_path'), 'w1280'),
        }

    def _normalize_movie_detail(self, movie):
        normalized = self._normalize_movie(movie)
        normalized.update({
            'runtime': movie.get('runtime') or 0,
            'genres': [genre.get('name') for genre in movie.get('genres', [])],
            'status': movie.get('status') or '',
            'tagline': movie.get('tagline') or '',
        })
        return normalized


@lru_cache(maxsize=1)
def get_cached_movie_genres():
    data = TMDBClient()._get_json(
        '/genre/movie/list',
        {'language': settings.TMDB_DEFAULT_LANGUAGE},
    )
    return data.get('genres', [])


async def get_popular_movies(page=1):
    return await TMDBClient().get_popular_movies(page=page)


async def get_upcoming_movies(page=1):
    return await TMDBClient().get_upcoming_movies(page=page)


async def get_movie_genres():
    return await TMDBClient().get_movie_genres()


async def discover_movies_by_genre(genre_id, page=1):
    return await TMDBClient().discover_movies_by_genre(genre_id=genre_id, page=page)


async def search_movies(query, page=1):
    return await TMDBClient().search_movies(query=query, page=page)


async def get_movie_detail(movie_id):
    return await TMDBClient().get_movie_detail(movie_id=movie_id)


async def get_movie_recommendations(movie_id, page=1):
    return await TMDBClient().get_movie_recommendations(movie_id=movie_id, page=page)
