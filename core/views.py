import asyncio
from datetime import datetime
from functools import wraps

from asgiref.sync import sync_to_async
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from movies.services import (
    TMDBConfigurationError,
    TMDBRequestError,
    discover_movies_by_genre,
    get_movie_recommendations,
    get_popular_movies,
    get_upcoming_movies,
    search_movies as search_tmdb_movies,
)

from .forms import UserAccountForm
from .model_dashboard import build_model_dashboard_payload
from .models import UserProfile
from .online_users import get_online_user_count


SEGMENTS = [
    {'slug': 'general', 'label': 'Vista general', 'tone': 'aqua'},
    {'slug': 'frecuentes', 'label': 'Clientes frecuentes', 'tone': 'blue'},
    {'slug': 'nuevos', 'label': 'Nuevos visitantes', 'tone': 'mint'},
    {'slug': 'riesgo', 'label': 'Bajo interes', 'tone': 'violet'},
]

RECOMMENDATION_SETS = {
    'general': [
        {
            'name': 'Auriculares CalmWave',
            'category': 'Audio',
            'score': 94,
            'reason': 'Coincide con busquedas recientes y compras de accesorios.',
        },
        {
            'name': 'Teclado SoftKeys Mini',
            'category': 'Productividad',
            'score': 89,
            'reason': 'Alta afinidad con usuarios que compararon perifericos compactos.',
        },
        {
            'name': 'Base de carga Nebula',
            'category': 'Movilidad',
            'score': 85,
            'reason': 'Buen complemento para carritos con dispositivos inteligentes.',
        },
    ],
    'frecuentes': [
        {
            'name': 'Paquete Smart Home Plus',
            'category': 'Hogar inteligente',
            'score': 96,
            'reason': 'Patron de recompra y visitas a bundles premium.',
        },
        {
            'name': 'Garantia extendida TotalCare',
            'category': 'Servicio',
            'score': 91,
            'reason': 'Responde bien a usuarios con ticket promedio alto.',
        },
        {
            'name': 'Sensor Aura Room',
            'category': 'Domotica',
            'score': 88,
            'reason': 'Se asocia con instalaciones previas del mismo segmento.',
        },
    ],
    'nuevos': [
        {
            'name': 'Kit de bienvenida TechStart',
            'category': 'Promocion',
            'score': 90,
            'reason': 'Reduce friccion inicial con productos de entrada.',
        },
        {
            'name': 'Mouse FlowLite',
            'category': 'Accesorios',
            'score': 86,
            'reason': 'Alta conversion en primeras sesiones con busqueda corta.',
        },
        {
            'name': 'Parlante Breeze Go',
            'category': 'Audio',
            'score': 82,
            'reason': 'Popular entre visitantes que exploran ofertas de temporada.',
        },
    ],
    'riesgo': [
        {
            'name': 'Cupon de regreso 15%',
            'category': 'Retencion',
            'score': 87,
            'reason': 'Recomendado para usuarios con abandono de carrito.',
        },
        {
            'name': 'Comparador rapido de productos',
            'category': 'Asistencia',
            'score': 83,
            'reason': 'Ayuda cuando hay muchas vistas sin decision de compra.',
        },
        {
            'name': 'Oferta Personal Pick',
            'category': 'Personalizacion',
            'score': 79,
            'reason': 'Activa interes con historial de navegacion disperso.',
        },
    ],
}

PRODUCTS = [
    {
        'name': 'Auriculares CalmWave',
        'category': 'Audio',
        'price': 'Q 420.00',
        'match': '94%',
        'tag': 'Popular',
    },
    {
        'name': 'Teclado SoftKeys Mini',
        'category': 'Productividad',
        'price': 'Q 310.00',
        'match': '89%',
        'tag': 'Recomendado',
    },
    {
        'name': 'Base de carga Nebula',
        'category': 'Movilidad',
        'price': 'Q 180.00',
        'match': '85%',
        'tag': 'Complemento',
    },
    {
        'name': 'Parlante Breeze Go',
        'category': 'Audio',
        'price': 'Q 260.00',
        'match': '82%',
        'tag': 'Nuevo',
    },
]


def _get_role(user):
    if not user or not user.is_authenticated:
        return None

    if user.is_superuser:
        return UserProfile.ROLE_ADMIN

    try:
        return user.profile.role
    except UserProfile.DoesNotExist:
        return UserProfile.ROLE_CLIENT


def _is_admin_user(user):
    return _get_role(user) == UserProfile.ROLE_ADMIN


def _role_label(role):
    return dict(UserProfile.ROLE_CHOICES).get(role, 'Cliente')


def _build_session_user(user):
    if not user or not user.is_authenticated:
        return None

    role = _get_role(user)
    display_name = user.get_full_name() or user.username

    return {
        'username': user.username,
        'display_name': display_name,
        'role': role,
        'role_label': _role_label(role),
        'is_admin': role == UserProfile.ROLE_ADMIN,
    }


def _role_home(user):
    if _is_admin_user(user):
        return 'core:dashboard'
    return 'movies:catalog'


def _login_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('core:login')
        return view_func(request, *args, **kwargs)

    return wrapper


def _admin_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('core:login')

        if not _is_admin_user(request.user):
            return redirect('movies:catalog')

        return view_func(request, *args, **kwargs)

    return wrapper


async def _get_movie_interaction(request):
    return await sync_to_async(request.session.get, thread_sensitive=True)(
        'movie_interaction',
    )


async def _build_home_context(request):
    user = await request.auser()
    session_user = await sync_to_async(_build_session_user)(user)
    popular_movies = []
    upcoming_movies = []
    recommended_movies = []
    interaction = await _get_movie_interaction(request)
    error = ''

    try:
        popular_movies, upcoming_movies = await asyncio.gather(
            get_popular_movies(),
            get_upcoming_movies(),
        )

        if interaction:
            if interaction.get('type') == 'movie' and interaction.get('movie_id'):
                recommended_movies = await get_movie_recommendations(interaction['movie_id'])
            elif interaction.get('type') == 'search' and interaction.get('query'):
                recommended_movies = await search_tmdb_movies(interaction['query'])
            elif interaction.get('type') == 'genre' and interaction.get('genre_id'):
                recommended_movies = await discover_movies_by_genre(interaction['genre_id'])
    except (TMDBConfigurationError, TMDBRequestError) as exc:
        error = str(exc)

    return {
        'page_id': 'home',
        'session_user': session_user,
        'popular_movies': popular_movies,
        'upcoming_movies': upcoming_movies,
        'recommended_movies': recommended_movies,
        'hero_movie': popular_movies[0] if popular_movies else None,
        'movie_interaction': interaction,
        'show_recommendations': bool(interaction),
        'catalog_error': error,
        'preview_metrics': [
            {'label': 'Peliculas populares', 'value': str(len(popular_movies)), 'detail': 'TMDB'},
            {'label': 'Idioma', 'value': 'ES', 'detail': 'es-ES'},
            {'label': 'Origen', 'value': 'API', 'detail': 'TMDB'},
        ],
    }


async def _load_dashboard_summary():
    await asyncio.sleep(0.05)
    return [
        {'label': 'Precision estimada', 'value': '91%', 'trend': '+6.4%'},
        {'label': 'Usuarios analizados', 'value': '1,284', 'trend': '+218'},
        {'label': 'Carritos recuperados', 'value': '342', 'trend': '+39'},
        {'label': 'Tiempo de respuesta', 'value': '220ms', 'trend': '-18ms'},
    ]


async def _load_behavior_signals():
    await asyncio.sleep(0.05)
    return [
        {'name': 'Vistas de producto', 'value': 78},
        {'name': 'Busquedas internas', 'value': 64},
        {'name': 'Compras previas', 'value': 52},
        {'name': 'Abandono de carrito', 'value': 34},
    ]


async def _load_dashboard_context(session_user):
    online_users_count = await sync_to_async(get_online_user_count, thread_sensitive=True)()
    return {
        'page_id': 'dashboard',
        'session_user': session_user,
        'models_url': reverse('core:model_dashboard_api'),
        'online_users_count': online_users_count,
    }


async def home(request):
    context = await _build_home_context(request)
    return render(request, 'core/home.html', context)


@require_http_methods(['GET', 'POST'])
def login_view(request):
    if request.user.is_authenticated:
        return redirect(_role_home(request.user))

    context = {
        'page_id': 'login',
        'session_user': None,
    }

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '').strip()
        user = authenticate(request, username=username, password=password)

        if user is not None and user.is_active:
            UserProfile.objects.get_or_create(
                user=user,
                defaults={'role': UserProfile.ROLE_CLIENT},
            )
            auth_login(request, user)
            return redirect(request.GET.get('next') or _role_home(user))

        context['error'] = 'Usuario o clave no validos.'

    return render(request, 'core/login.html', context)


async def dashboard(request):
    user = await request.auser()
    if not user.is_authenticated:
        return redirect('core:login')

    session_user = await sync_to_async(_build_session_user)(user)
    if not session_user['is_admin']:
        return redirect('movies:catalog')

    context = await _load_dashboard_context(session_user)
    return render(request, 'core/dashboard.html', context)


async def recommendations_api(request):
    user = await request.auser()
    if not user.is_authenticated:
        return JsonResponse({'error': 'No autorizado'}, status=401)

    is_admin = await sync_to_async(_is_admin_user)(user)
    if not is_admin:
        return JsonResponse({'error': 'No autorizado'}, status=403)

    segment = request.GET.get('segment', 'general')
    await asyncio.sleep(0.45)
    items = RECOMMENDATION_SETS.get(segment, RECOMMENDATION_SETS['general'])

    return JsonResponse({
        'segment': segment,
        'updated_at': datetime.now().strftime('%H:%M'),
        'items': items,
    })


async def model_dashboard_api(request):
    user = await request.auser()
    if not user.is_authenticated:
        return JsonResponse({'error': 'No autorizado'}, status=401)

    is_admin = await sync_to_async(_is_admin_user)(user)
    if not is_admin:
        return JsonResponse({'error': 'No autorizado'}, status=403)

    payload = await sync_to_async(build_model_dashboard_payload, thread_sensitive=False)(
        n_clusters=request.GET.get('clusters', 6),
        n_neighbors=request.GET.get('neighbors', 8),
        include_dataset=request.GET.get('include_dataset', '1'),
        force_refresh=request.GET.get('refresh') == '1',
    )
    return JsonResponse(payload)


@_login_required
def products(request):
    return redirect('movies:catalog')


@_admin_required
def users_list(request):
    users = User.objects.select_related('profile').order_by('username')
    user_rows = [
        {
            'user': user,
            'role': _get_role(user),
            'role_label': _role_label(_get_role(user)),
            'is_current': user.pk == request.user.pk,
        }
        for user in users
    ]

    return render(request, 'core/users/list.html', {
        'page_id': 'users',
        'session_user': _build_session_user(request.user),
        'user_rows': user_rows,
    })


@_admin_required
@require_http_methods(['GET', 'POST'])
def user_create(request):
    form = UserAccountForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('core:users_list')

    return render(request, 'core/users/form.html', {
        'page_id': 'users',
        'session_user': _build_session_user(request.user),
        'form': form,
        'title': 'Nuevo usuario',
        'submit_label': 'Crear usuario',
    })


@_admin_required
@require_http_methods(['GET', 'POST'])
def user_update(request, user_id):
    user = get_object_or_404(User.objects.select_related('profile'), pk=user_id)
    form = UserAccountForm(request.POST or None, instance=user)

    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('core:users_list')

    return render(request, 'core/users/form.html', {
        'page_id': 'users',
        'session_user': _build_session_user(request.user),
        'form': form,
        'title': f'Editar {user.username}',
        'submit_label': 'Guardar cambios',
    })


@_admin_required
@require_http_methods(['GET', 'POST'])
def user_delete(request, user_id):
    user = get_object_or_404(User.objects.select_related('profile'), pk=user_id)
    error = ''

    if user.pk == request.user.pk:
        error = 'No puedes eliminar tu propio usuario mientras estas conectado.'
    elif request.method == 'POST':
        user.delete()
        return redirect('core:users_list')

    return render(request, 'core/users/confirm_delete.html', {
        'page_id': 'users',
        'session_user': _build_session_user(request.user),
        'target_user': user,
        'error': error,
    })


def logout_view(request):
    auth_logout(request)
    return redirect('core:home')
