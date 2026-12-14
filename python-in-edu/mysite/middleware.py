from django.http import HttpResponse


def health_check(get_response):
    # Probes send the pod IP as Host and no X-Forwarded-Proto: answer before host checks and the redirect.
    def middleware(request):
        if request.path == '/_health/':
            return HttpResponse('OK', content_type='text/plain')
        return get_response(request)

    return middleware
