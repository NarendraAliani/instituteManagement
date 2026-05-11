import time
import logging
from django.utils.deprecation import MiddlewareMixin

logger = logging.getLogger('core.monitoring')

class RequestLatencyMiddleware(MiddlewareMixin):
    """
    Middleware to track request latency and log slow requests.
    Enables production observability for bottleneck detection.
    """
    def process_request(self, request):
        request._start_time = time.time()

    def process_response(self, request, response):
        if not hasattr(request, '_start_time'):
            return response

        duration = time.time() - request._start_time
        response['X-Request-Latency'] = str(duration)

        # Log slow requests (> 1 second)
        if duration > 1.0:
            logger.warning({
                "event": "slow_request",
                "path": request.path,
                "method": request.method,
                "latency": duration,
                "user": str(request.user) if request.user.is_authenticated else "anonymous",
                "ip": request.META.get('REMOTE_ADDR')
            })

        return response
