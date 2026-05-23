"""
WebSocket URL routing for Django Channels.
Maps WebSocket paths to the corresponding consumer handlers.
"""
from django.urls import re_path

# Lazy import to avoid issues if channels is not installed
try:
    from monitoring.consumers import WorkerPerformanceConsumer

    websocket_urlpatterns = [
        re_path(r'ws/monitoring/live/$', WorkerPerformanceConsumer.as_asgi()),
    ]
except ImportError:
    websocket_urlpatterns = []
