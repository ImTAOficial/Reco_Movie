const navToggle = document.querySelector('[data-menu-toggle]');
const navMenu = document.querySelector('[data-nav-menu]');
const dropdown = document.querySelector('[data-dropdown]');
const loginForm = document.querySelector('[data-login-form]');
const loginLoader = document.querySelector('[data-login-loader]');
const loaderStatus = document.querySelector('[data-loader-status]');
const passwordInput = document.querySelector('[data-password-input]');
const passwordToggle = document.querySelector('[data-password-toggle]');
const recommendationGrid = document.querySelector('[data-recommendation-grid]');
const lastUpdate = document.querySelector('[data-last-update]');
const homeSlider = document.querySelector('[data-home-slider]');
const categoryMenu = document.querySelector('[data-category-menu]');
const categoryBackdrop = document.querySelector('[data-category-menu-backdrop]');
const categoryOpen = document.querySelector('[data-category-menu-open]');
const categoryClose = document.querySelector('[data-category-menu-close]');
const categorySearchFocus = document.querySelector('[data-category-search-focus]');
const categorySearchInput = document.querySelector('[data-category-search-input]');
const modelDashboard = document.querySelector('[data-model-dashboard]');
const themeToggle = document.querySelector('[data-theme-toggle]');
const themeMedia = window.matchMedia('(prefers-color-scheme: dark)');
const themeStorageKey = 'reco-theme';

function preferredTheme() {
    const savedTheme = localStorage.getItem(themeStorageKey);
    if (savedTheme === 'dark' || savedTheme === 'light') {
        return savedTheme;
    }
    return themeMedia.matches ? 'dark' : 'light';
}

function applyTheme(theme, persist = false) {
    document.documentElement.dataset.theme = theme;
    document.documentElement.style.colorScheme = theme;

    if (persist) {
        localStorage.setItem(themeStorageKey, theme);
    }

    if (themeToggle) {
        const nextTheme = theme === 'dark' ? 'claro' : 'oscuro';
        themeToggle.setAttribute('aria-label', `Cambiar a modo ${nextTheme}`);
        themeToggle.title = `Cambiar a modo ${nextTheme}`;
    }
}

applyTheme(preferredTheme());

if (themeToggle) {
    themeToggle.addEventListener('click', () => {
        const currentTheme = document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light';
        applyTheme(currentTheme === 'dark' ? 'light' : 'dark', true);
    });
}

themeMedia.addEventListener('change', () => {
    if (!localStorage.getItem(themeStorageKey)) {
        applyTheme(preferredTheme());
    }
});

if (navToggle && navMenu) {
    navToggle.addEventListener('click', () => {
        const isOpen = navMenu.classList.toggle('is-open');
        navToggle.setAttribute('aria-expanded', String(isOpen));
    });
}

if (dropdown) {
    const button = dropdown.querySelector('button');
    button.addEventListener('click', () => {
        const isOpen = dropdown.classList.toggle('is-open');
        button.setAttribute('aria-expanded', String(isOpen));
    });
}

function setCategoryMenu(isOpen) {
    if (!categoryMenu || !categoryBackdrop || !categoryOpen) {
        return;
    }

    const closeDelay = 280;

    if (isOpen) {
        categoryMenu.hidden = false;
        categoryBackdrop.hidden = false;
        window.requestAnimationFrame(() => {
            categoryMenu.classList.add('is-open');
            categoryBackdrop.classList.add('is-open');
        });
    } else {
        categoryMenu.classList.remove('is-open');
        categoryBackdrop.classList.remove('is-open');
        categoryMenu.classList.add('is-closing');

        window.setTimeout(() => {
            categoryMenu.hidden = true;
            categoryBackdrop.hidden = true;
            categoryMenu.classList.remove('is-closing');
        }, closeDelay);
    }

    categoryOpen.classList.toggle('is-active', isOpen);
    categoryOpen.setAttribute('aria-expanded', String(isOpen));
    document.body.classList.toggle('drawer-open', isOpen);

    if (isOpen && categorySearchInput) {
        window.setTimeout(() => categorySearchInput.focus(), 120);
    }
}

if (categoryOpen) {
    categoryOpen.addEventListener('click', () => setCategoryMenu(true));
}

if (categoryClose) {
    categoryClose.addEventListener('click', () => setCategoryMenu(false));
}

if (categoryBackdrop) {
    categoryBackdrop.addEventListener('click', () => setCategoryMenu(false));
}

if (categorySearchFocus && categorySearchInput) {
    categorySearchFocus.addEventListener('click', () => categorySearchInput.focus());
}

document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
        setCategoryMenu(false);
    }
});

document.querySelectorAll('[data-chip]').forEach((chip) => {
    chip.addEventListener('click', () => {
        chip.classList.toggle('is-selected');
    });
});

if (loginForm && loginLoader) {
    loginForm.addEventListener('submit', (event) => {
        event.preventDefault();
        loginLoader.hidden = false;

        const statuses = [
            'Validando credenciales...',
            'Cargando preferencias...',
            'Preparando recomendaciones...',
        ];

        statuses.forEach((status, index) => {
            window.setTimeout(() => {
                if (loaderStatus) {
                    loaderStatus.textContent = status;
                }
            }, index * 420);
        });

        window.setTimeout(() => loginForm.submit(), 1250);
    });
}

if (passwordInput && passwordToggle) {
    passwordToggle.addEventListener('click', () => {
        const shouldShowPassword = passwordInput.type === 'password';
        passwordInput.type = shouldShowPassword ? 'text' : 'password';
        passwordToggle.classList.toggle('is-visible', shouldShowPassword);
        passwordToggle.setAttribute('aria-pressed', shouldShowPassword ? 'true' : 'false');
        passwordToggle.setAttribute('aria-label', shouldShowPassword ? 'Ocultar clave' : 'Mostrar clave');
        passwordToggle.title = shouldShowPassword ? 'Ocultar clave' : 'Mostrar clave';
        passwordInput.focus();
    });
}

function renderSkeletonCards() {
    if (!recommendationGrid) {
        return;
    }

    recommendationGrid.innerHTML = `
        <article class="recommendation-card skeleton"></article>
        <article class="recommendation-card skeleton"></article>
        <article class="recommendation-card skeleton"></article>
    `;
}

function renderRecommendationCards(items) {
    if (!recommendationGrid) {
        return;
    }

    recommendationGrid.innerHTML = items.map((item) => `
        <article class="recommendation-card">
            <div class="score-badge">${item.score}%</div>
            <span>${item.category}</span>
            <h3>${item.name}</h3>
            <p>${item.reason}</p>
        </article>
    `).join('');
}

async function loadRecommendations(segment = 'general') {
    if (!recommendationGrid) {
        return;
    }

    const url = new URL(recommendationGrid.dataset.recommendationsUrl, window.location.origin);
    url.searchParams.set('segment', segment);
    renderSkeletonCards();

    try {
        const response = await fetch(url);
        if (!response.ok) {
            throw new Error('Respuesta no valida');
        }
        const data = await response.json();
        renderRecommendationCards(data.items);
        if (lastUpdate) {
            lastUpdate.textContent = `Actualizado ${data.updated_at}`;
        }
    } catch (error) {
        recommendationGrid.innerHTML = '<p class="form-error">No se pudieron cargar las recomendaciones.</p>';
    }
}

document.querySelectorAll('[data-segment]').forEach((button) => {
    button.addEventListener('click', () => {
        document.querySelectorAll('[data-segment]').forEach((item) => item.classList.remove('is-active'));
        button.classList.add('is-active');
        loadRecommendations(button.dataset.segment);
    });
});

document.querySelectorAll('[data-panel-button]').forEach((button) => {
    button.addEventListener('click', () => {
        const panelName = button.dataset.panelButton;
        document.querySelectorAll('[data-panel-button]').forEach((item) => item.classList.remove('is-active'));
        button.classList.add('is-active');

        document.querySelectorAll('.dashboard-panel').forEach((panel) => {
            panel.classList.toggle('is-visible', panel.dataset.panel === panelName);
        });

        const summary = document.querySelector('.summary-grid');
        if (summary) {
            summary.classList.toggle('is-muted', panelName !== 'overview');
        }

        window.requestAnimationFrame(() => redrawModelDashboardCharts());
    });
});

document.querySelectorAll('[data-filter]').forEach((button) => {
    button.addEventListener('click', () => {
        const category = button.dataset.filter;

        document.querySelectorAll('[data-filter]').forEach((item) => item.classList.remove('is-active'));
        button.classList.add('is-active');

        document.querySelectorAll('[data-product-category]').forEach((card) => {
            const isVisible = category === 'all' || card.dataset.productCategory === category;
            card.hidden = !isVisible;
        });
    });
});

if (homeSlider) {
    const panels = Array.from(homeSlider.querySelectorAll('[data-slide-panel]'));
    const dots = Array.from(homeSlider.querySelectorAll('[data-slide-dot]'));
    const previous = homeSlider.querySelector('[data-slide-prev]');
    const next = homeSlider.querySelector('[data-slide-next]');
    let activeIndex = Math.max(0, panels.findIndex((panel) => panel.classList.contains('is-active')));
    let sliderTimer = null;

    panels.forEach((panel, panelIndex) => {
        panel.hidden = false;
        panel.classList.toggle('is-active', panelIndex === activeIndex);
    });

    const showSlide = (index) => {
        if (!panels.length) {
            return;
        }

        const targetIndex = (index + panels.length) % panels.length;

        if (targetIndex === activeIndex) {
            return;
        }

        activeIndex = targetIndex;

        panels.forEach((panel, panelIndex) => {
            panel.classList.toggle('is-active', panelIndex === activeIndex);
        });

        dots.forEach((dot, dotIndex) => {
            dot.classList.toggle('is-active', dotIndex === activeIndex);
        });
    };

    const startSlider = () => {
        window.clearInterval(sliderTimer);
        sliderTimer = window.setInterval(() => showSlide(activeIndex + 1), 6200);
    };

    dots.forEach((dot) => {
        dot.addEventListener('click', () => {
            showSlide(Number(dot.dataset.slideDot));
            startSlider();
        });
    });

    if (previous) {
        previous.addEventListener('click', () => {
            showSlide(activeIndex - 1);
            startSlider();
        });
    }

    if (next) {
        next.addEventListener('click', () => {
            showSlide(activeIndex + 1);
            startSlider();
        });
    }

    startSlider();
}

let latestModelPayload = null;

function escapeHtml(value) {
    return String(value ?? '')
        .replaceAll('&', '&amp;')
        .replaceAll('<', '&lt;')
        .replaceAll('>', '&gt;')
        .replaceAll('"', '&quot;')
        .replaceAll("'", '&#039;');
}

function truncateLabel(value, limit = 18) {
    const label = String(value ?? '');
    return label.length > limit ? `${label.slice(0, limit - 1)}...` : label;
}

function renderMetricCards(container, cards = []) {
    if (!container) {
        return;
    }

    container.innerHTML = cards.map((card) => `
        <article class="summary-card">
            <span>${escapeHtml(card.label)}</span>
            <strong>${escapeHtml(card.value)}</strong>
            <small>${escapeHtml(card.detail)}</small>
        </article>
    `).join('');
}

function renderInsights(container, insights = []) {
    if (!container) {
        return;
    }

    container.innerHTML = insights.map((insight) => `
        <p>${escapeHtml(insight)}</p>
    `).join('');
}

function setupCanvas(canvas) {
    if (!canvas) {
        return null;
    }

    const rect = canvas.getBoundingClientRect();
    if (!rect.width || !rect.height) {
        return null;
    }

    const ratio = window.devicePixelRatio || 1;
    canvas.width = Math.round(rect.width * ratio);
    canvas.height = Math.round(rect.height * ratio);

    const context = canvas.getContext('2d');
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    context.clearRect(0, 0, rect.width, rect.height);
    canvas._chartItems = [];

    return {
        context,
        width: rect.width,
        height: rect.height,
    };
}

function chartPalette(index) {
    const colors = ['#7aaed6', '#82d5cb', '#c8c9f4', '#9ac7ee', '#bdeee0', '#a8b4ef'];
    return colors[index % colors.length];
}

function drawEmptyChart(canvas, message = 'Sin datos') {
    const setup = setupCanvas(canvas);
    if (!setup) {
        return;
    }

    const { context, width, height } = setup;
    context.fillStyle = '#66748a';
    context.font = '700 14px Inter, sans-serif';
    context.textAlign = 'center';
    context.fillText(message, width / 2, height / 2);
}

function drawVerticalBars(canvas, chart = {}) {
    const setup = setupCanvas(canvas);
    if (!setup) {
        return;
    }

    const labels = chart.labels || [];
    const values = chart.values || [];
    if (!labels.length || !values.length) {
        drawEmptyChart(canvas);
        return;
    }

    const { context, width, height } = setup;
    const padding = { top: 22, right: 16, bottom: 46, left: 48 };
    const chartWidth = width - padding.left - padding.right;
    const chartHeight = height - padding.top - padding.bottom;
    const maxValue = Math.max(...values, 1);
    const gap = 10;
    const barWidth = Math.max(12, (chartWidth - gap * (values.length - 1)) / values.length);

    context.strokeStyle = '#dbe8ef';
    context.lineWidth = 1;
    context.font = '700 11px Inter, sans-serif';
    context.fillStyle = '#66748a';
    context.textAlign = 'right';

    for (let i = 0; i <= 4; i += 1) {
        const y = padding.top + chartHeight - (chartHeight * i / 4);
        const value = Math.round(maxValue * i / 4);
        context.beginPath();
        context.moveTo(padding.left, y);
        context.lineTo(width - padding.right, y);
        context.stroke();
        context.fillText(String(value), padding.left - 8, y + 4);
    }

    values.forEach((value, index) => {
        const x = padding.left + index * (barWidth + gap);
        const barHeight = (value / maxValue) * chartHeight;
        const y = padding.top + chartHeight - barHeight;

        context.fillStyle = chartPalette(index);
        context.fillRect(x, y, barWidth, barHeight);

        context.fillStyle = '#304159';
        context.textAlign = 'center';
        context.fillText(truncateLabel(labels[index], 10), x + barWidth / 2, height - 18);

        canvas._chartItems.push({
            x,
            y,
            width: barWidth,
            height: barHeight,
            label: labels[index],
            value,
        });
    });

    bindChartTooltip(canvas);
}

function drawHorizontalBars(canvas, chart = {}) {
    const setup = setupCanvas(canvas);
    if (!setup) {
        return;
    }

    const labels = chart.labels || [];
    const values = chart.values || [];
    if (!labels.length || !values.length) {
        drawEmptyChart(canvas);
        return;
    }

    const { context, width, height } = setup;
    const padding = { top: 16, right: 22, bottom: 18, left: 142 };
    const chartWidth = width - padding.left - padding.right;
    const rowHeight = Math.max(24, (height - padding.top - padding.bottom) / values.length);
    const maxValue = Math.max(...values, 1);

    context.font = '700 11px Inter, sans-serif';

    values.forEach((value, index) => {
        const y = padding.top + index * rowHeight + 4;
        const barHeight = Math.max(10, rowHeight * 0.48);
        const barWidth = (value / maxValue) * chartWidth;

        context.fillStyle = '#66748a';
        context.textAlign = 'right';
        context.fillText(truncateLabel(labels[index], 18), padding.left - 10, y + barHeight);

        context.fillStyle = '#e8f0f5';
        context.fillRect(padding.left, y, chartWidth, barHeight);

        context.fillStyle = chartPalette(index);
        context.fillRect(padding.left, y, barWidth, barHeight);

        context.fillStyle = '#304159';
        context.textAlign = 'left';
        context.fillText(String(value), padding.left + barWidth + 8, y + barHeight);

        canvas._chartItems.push({
            x: padding.left,
            y,
            width: barWidth,
            height: barHeight,
            label: labels[index],
            value,
        });
    });

    bindChartTooltip(canvas);
}

function bindChartTooltip(canvas) {
    if (!canvas || canvas.dataset.tooltipBound) {
        return;
    }

    canvas.dataset.tooltipBound = 'true';
    canvas.addEventListener('mousemove', (event) => {
        const tooltip = document.querySelector('[data-chart-tooltip]');
        if (!tooltip) {
            return;
        }

        const rect = canvas.getBoundingClientRect();
        const x = event.clientX - rect.left;
        const y = event.clientY - rect.top;
        const item = (canvas._chartItems || []).find((chartItem) => (
            x >= chartItem.x &&
            x <= chartItem.x + chartItem.width &&
            y >= chartItem.y &&
            y <= chartItem.y + chartItem.height
        ));

        if (!item) {
            tooltip.hidden = true;
            return;
        }

        tooltip.innerHTML = `${escapeHtml(item.label)}<br>${escapeHtml(item.value)}`;
        tooltip.style.left = `${event.clientX + 12}px`;
        tooltip.style.top = `${event.clientY + 12}px`;
        tooltip.hidden = false;
    });

    canvas.addEventListener('mouseleave', () => {
        const tooltip = document.querySelector('[data-chart-tooltip]');
        if (tooltip) {
            tooltip.hidden = true;
        }
    });
}

function renderKmeansRows(rows = []) {
    const tbody = document.querySelector('[data-kmeans-rows]');
    if (!tbody) {
        return;
    }

    tbody.innerHTML = rows.map((row) => `
        <tr>
            <td><strong>C${escapeHtml(row.cluster)}</strong></td>
            <td>${escapeHtml(row.users)}</td>
            <td>${escapeHtml(row.average_rating)}</td>
            <td>${escapeHtml(row.movies)}</td>
            <td>${escapeHtml(row.top_genre)}</td>
            <td>${escapeHtml(row.searched_genre)} - ${escapeHtml(row.search_score)}</td>
        </tr>
    `).join('');
}

function renderKnnNeighbors(neighbors = []) {
    const list = document.querySelector('[data-knn-neighbors]');
    if (!list) {
        return;
    }

    list.innerHTML = neighbors.map((movie) => `
        <article class="model-neighbor">
            <span>${escapeHtml(movie.similarity)}%</span>
            <strong>${escapeHtml(movie.title)}</strong>
            <small>${escapeHtml(movie.genres)} - ${escapeHtml(movie.ratings)} ratings</small>
        </article>
    `).join('');
}

function renderSearchRecent(searches = []) {
    const list = document.querySelector('[data-search-recent]');
    if (!list) {
        return;
    }

    if (!searches.length) {
        list.innerHTML = '<p>No hay busquedas registradas todavia.</p>';
        return;
    }

    list.innerHTML = searches.map((search) => `
        <article>
            <strong>${escapeHtml(search.query)}</strong>
            <small>${escapeHtml(search.source_label)} - ${escapeHtml(search.user)} - ${escapeHtml(search.results)} resultados - ${escapeHtml(search.created_at)}</small>
        </article>
    `).join('');
}

function setModelStatus(text, isLoading = false) {
    const status = document.querySelector('[data-model-status]');
    if (status) {
        status.textContent = text;
    }

    if (modelDashboard) {
        modelDashboard.classList.toggle('is-loading', isLoading);
    }
}

function redrawModelDashboardCharts() {
    if (!latestModelPayload || latestModelPayload.status !== 'ok') {
        return;
    }

    drawVerticalBars(
        document.querySelector('[data-chart="rating-distribution"]'),
        latestModelPayload.overview.rating_distribution,
    );
    drawHorizontalBars(
        document.querySelector('[data-chart="genre-distribution"]'),
        latestModelPayload.overview.genre_distribution,
    );
    drawVerticalBars(
        document.querySelector('[data-chart="kmeans-clusters"]'),
        latestModelPayload.kmeans.cluster_distribution,
    );
    drawHorizontalBars(
        document.querySelector('[data-chart="knn-similarity"]'),
        latestModelPayload.knn.similarity_chart,
    );
    drawHorizontalBars(
        document.querySelector('[data-chart="knn-genres"]'),
        latestModelPayload.knn.genre_chart,
    );
    drawHorizontalBars(
        document.querySelector('[data-chart="search-queries"]'),
        latestModelPayload.searches.top_queries,
    );
}

function renderModelDashboard(payload) {
    latestModelPayload = payload;
    document.querySelectorAll('.model-error').forEach((item) => item.remove());

    const updated = document.querySelector('[data-model-updated]');
    if (updated) {
        updated.textContent = `Actualizado ${payload.generated_at || '--:--:--'}`;
    }

    const onlineUsers = document.querySelector('[data-online-users]');
    if (onlineUsers && payload.online_users !== undefined) {
        onlineUsers.textContent = payload.online_users;
    }

    if (payload.status !== 'ok') {
        setModelStatus('Requiere configuracion');
        const overview = document.querySelector('[data-panel="overview"]');
        if (overview) {
            overview.insertAdjacentHTML(
                'beforeend',
                `<div class="model-error">${escapeHtml(payload.message || 'No se pudo cargar el analisis.')}</div>`,
            );
        }
        return;
    }

    setModelStatus(payload.cache === 'hit' ? 'Datos en cache activo' : 'Modelos actualizados');

    const overviewCache = document.querySelector('[data-overview-cache]');
    if (overviewCache) {
        overviewCache.textContent = payload.cache === 'hit' ? 'Cache reciente' : 'Datos recalculados';
    }

    const kmeansUpdated = document.querySelector('[data-kmeans-updated]');
    if (kmeansUpdated) {
        kmeansUpdated.textContent = `Entrenado ${payload.kmeans.generated_at}`;
    }

    const knnUpdated = document.querySelector('[data-knn-updated]');
    if (knnUpdated) {
        knnUpdated.textContent = `Calculado ${payload.knn.generated_at}`;
    }

    const knnBaseTitle = document.querySelector('[data-knn-base-title]');
    if (knnBaseTitle) {
        knnBaseTitle.textContent = payload.knn.selected_movie.title;
    }

    renderMetricCards(document.querySelector('[data-overview-cards]'), payload.overview.cards);
    renderMetricCards(document.querySelector('[data-search-cards]'), payload.searches.cards);
    renderMetricCards(document.querySelector('[data-kmeans-cards]'), payload.kmeans.cards);
    renderMetricCards(document.querySelector('[data-knn-cards]'), payload.knn.cards);
    renderInsights(document.querySelector('[data-overview-insights]'), payload.overview.insights);
    renderInsights(document.querySelector('[data-search-insights]'), payload.searches.insights);
    renderInsights(document.querySelector('[data-kmeans-insights]'), payload.kmeans.insights);
    renderInsights(document.querySelector('[data-knn-insights]'), payload.knn.insights);
    renderKmeansRows(payload.kmeans.cluster_profiles);
    renderKnnNeighbors(payload.knn.neighbors);
    renderSearchRecent(payload.searches.recent);
    redrawModelDashboardCharts();
}

function initModelDashboard() {
    if (!modelDashboard) {
        return;
    }

    if (modelDashboard.dataset.dashboardReady === 'true') {
        return;
    }
    modelDashboard.dataset.dashboardReady = 'true';

    const clusterInput = modelDashboard.querySelector('[data-cluster-input]');
    const clusterOutput = modelDashboard.querySelector('[data-cluster-output]');
    const neighborInput = modelDashboard.querySelector('[data-neighbor-input]');
    const neighborOutput = modelDashboard.querySelector('[data-neighbor-output]');
    const refreshButton = modelDashboard.querySelector('[data-model-refresh]');
    const historyToggle = modelDashboard.querySelector('[data-history-toggle]');
    const historyToggleLabel = modelDashboard.querySelector('[data-history-toggle-label]');
    let debounceTimer = null;
    let isLoadingModels = false;
    const refreshLabel = refreshButton ? refreshButton.textContent : '';
    let includeDataset = localStorage.getItem('reco-include-dataset') !== 'false';

    const renderHistoryToggle = () => {
        if (!historyToggle || !historyToggleLabel) {
            return;
        }

        historyToggle.classList.toggle('is-active', includeDataset);
        historyToggle.setAttribute('aria-pressed', String(includeDataset));
        historyToggleLabel.textContent = includeDataset
            ? 'Historico MovieLens activo'
            : 'Solo actividad web';
    };

    renderHistoryToggle();

    const loadModels = async (forceRefresh = false) => {
        if (isLoadingModels) {
            return;
        }

        isLoadingModels = true;
        if (refreshButton) {
            refreshButton.disabled = true;
            refreshButton.textContent = 'Actualizando...';
        }
        const url = new URL(modelDashboard.dataset.modelsUrl, window.location.origin);
        url.searchParams.set('clusters', clusterInput ? clusterInput.value : '6');
        url.searchParams.set('neighbors', neighborInput ? neighborInput.value : '8');
        url.searchParams.set('include_dataset', includeDataset ? '1' : '0');

        if (forceRefresh) {
            url.searchParams.set('refresh', '1');
        }

        setModelStatus('Calculando modelos', true);

        try {
            const response = await fetch(url);
            if (!response.ok) {
                throw new Error('Respuesta no valida');
            }
            const payload = await response.json();
            renderModelDashboard(payload);
        } catch (error) {
            setModelStatus('Error de carga');
            document.querySelectorAll('.model-error').forEach((item) => item.remove());
            const overview = document.querySelector('[data-panel="overview"]');
            if (overview) {
                overview.insertAdjacentHTML(
                    'beforeend',
                    '<div class="model-error">No se pudo consultar el endpoint de modelos.</div>',
                );
            }
        } finally {
            isLoadingModels = false;
            if (refreshButton) {
                refreshButton.disabled = false;
                refreshButton.textContent = refreshLabel;
            }
            if (modelDashboard) {
                modelDashboard.classList.remove('is-loading');
            }
        }
    };

    if (clusterInput && clusterOutput) {
        clusterInput.addEventListener('input', () => {
            clusterOutput.textContent = clusterInput.value;
        });
    }

    if (neighborInput && neighborOutput) {
        neighborInput.addEventListener('input', () => {
            neighborOutput.textContent = neighborInput.value;
        });
    }

    if (refreshButton) {
        refreshButton.addEventListener('click', () => loadModels(true));
    }

    if (historyToggle) {
        historyToggle.addEventListener('click', () => {
            includeDataset = !includeDataset;
            localStorage.setItem('reco-include-dataset', String(includeDataset));
            renderHistoryToggle();
            setModelStatus('Pulsa actualizar');
        });
    }

    window.addEventListener('resize', () => {
        window.clearTimeout(debounceTimer);
        debounceTimer = window.setTimeout(() => redrawModelDashboardCharts(), 180);
    });

    setModelStatus('Pulsa actualizar');
}

initModelDashboard();
loadRecommendations();
