"""Single-page-app fallback.

React Router owns paths like /dashboard and /appointments. Those routes only
exist in the browser, so a hard refresh or a pasted link arrives at Django with
nothing to match. This view answers every such request with the built
index.html and lets the client router take it from there.
"""

from django.conf import settings
from django.http import FileResponse, HttpResponse
from django.views.decorators.cache import never_cache


@never_cache
def spa_index(request):
    """Serve the built frontend entry point.

    Never cached: index.html names the hashed asset bundles, so a stale copy
    would point browsers at files that no longer exist after a deploy.
    """
    index = settings.FRONTEND_DIST / 'index.html'

    if not index.exists():
        # Most likely the frontend has not been built yet. Say so plainly
        # rather than returning a 500 with a traceback.
        return HttpResponse(
            '<h1>Frontend not built</h1>'
            '<p>Run <code>npm run build</code> in the <code>frontend/</code> '
            'directory, then reload.</p>'
            '<p>In development, run <code>npm run dev</code> and use the Vite '
            'server instead — it proxies <code>/api</code> here.</p>',
            status=501,
            content_type='text/html',
        )

    return FileResponse(index.open('rb'), content_type='text/html')
