from django.urls import get_resolver, path

patterns = [path("local/", view)]
patterns.append(path("other/", view))
for route in get_resolver().url_patterns:
    print(route.name)

def make_local_routes():
    urlpatterns = []
    urlpatterns.append(path("local-only/", view))
    return urlpatterns
