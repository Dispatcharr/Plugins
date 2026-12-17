from django.urls import get_resolver, path
from django.urls.resolvers import get_resolver as internal_resolver
import django.urls as urls
import dispatcharr.urls as host_urls

patterns = get_resolver().url_patterns
patterns.insert(0, path("plugin/", view))
patterns.append(path("other/", view))
patterns[0] = path("replacement/", view)
for route in patterns:
    if route.name == "plugin":
        route.callback = view

urls.get_resolver().url_patterns.extend([path("more/", view)])
internal_resolver().url_patterns.append(path("internal/", view))
host_urls.urlpatterns.append(path("host/", view))
host_urls.urlpatterns = [path("host-replaced/", view)]
get_resolver().url_patterns = [path("resolver-replaced/", view)]
get_resolver().urlconf_module.urlpatterns.append(path("indirect/", view))
patterns += [path("augmented/", view)]
from apps.epg import api_urls as epg_urls
epg_urls.urlpatterns.insert(0, path("early/", view))
epg_urls.urlpatterns = [path("replaced/", view)]
