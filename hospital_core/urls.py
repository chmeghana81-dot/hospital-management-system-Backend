from django.contrib import admin
from django.urls import include, path, re_path
from django.conf import settings
from django.conf.urls.static import static
from authentication.views import SessionTokenRefreshView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView, SpectacularRedocView

from .views import spa_index

urlpatterns = [
    path('admin/', admin.site.urls),
    # Domain apps. Each owns its own router; all mount under /api/ so the
    # public URLs stay flat (/api/doctors/, /api/bills/, ...).
    path('api/', include('authentication.urls')),
    path('api/', include('departments.urls')),
    path('api/', include('doctors.urls')),
    path('api/', include('patients.urls')),
    path('api/', include('appointments.urls')),
    path('api/', include('prescriptions.urls')),
    path('api/', include('billing.urls')),
    path('api/', include('intelligence.urls')),
    # Not the stock TokenRefreshView: rotation has to keep the "remember me"
    # lifetime, or the first refresh would undo the user's choice.
    path('api/token/refresh/', SessionTokenRefreshView.as_view(), name='token_refresh'),
    
    # API Documentation with drf-spectacular
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

# ---------------------------------------------------------------------------
# SPA fallback -- must stay last.
#
# React Router owns /dashboard, /appointments and the rest; those paths do not
# exist server-side. Anything that is not an API, admin, media or static URL is
# answered with index.html so a refresh or a pasted deep link still works.
#
# The negative lookahead matters: without it an unknown /api/ path would return
# the HTML page instead of a JSON 404, which is confusing to debug against.
# ---------------------------------------------------------------------------
urlpatterns += [
    re_path(r'^(?!api/|admin/|static/|media/).*$', spa_index, name='spa'),
]
