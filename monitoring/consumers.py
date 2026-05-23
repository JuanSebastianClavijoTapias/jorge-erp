import json
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from channels.db import database_sync_to_async
from django.utils import timezone

class WorkerPerformanceConsumer(AsyncJsonWebsocketConsumer):
    """
    WebSocket consumer that handles live streaming of worker productivity data.
    Broadcasts real-time events to all connected supervisors' dashboards.
    """
    
    async def connect(self):
        """
        Accept connection and subscribe to the global monitoring channel group.
        """
        self.group_name = "production_monitoring_live"
        
        # Join group
        await self.channel_layer.group_add(
            self.group_name,
            self.channel_name
        )
        
        await self.accept()
        
        # Send initial success status
        await self.send_json({
            "type": "connection_established",
            "message": "Conectado al bus de monitoreo de producción ERP Jorge.",
            "timestamp": timezone.now().isoformat()
        })

    async def disconnect(self, close_code):
        """
        Leave the global channel group on disconnect.
        """
        await self.channel_layer.group_discard(
            self.group_name,
            self.channel_name
        )

    async def receive_json(self, content):
        """
        Processes real-time messages sent by IoT devices, bar code scanners, or terminals.
        Ingests the data, caches metrics, and broadcasts the event.
        """
        event_type = content.get("type")
        
        if event_type == "performance_event":
            worker_id = content.get("worker_id")
            task_id = content.get("task_id")
            quantity = content.get("quantity", 1.0)
            defects = content.get("defects", 0.0)
            execution_time = content.get("execution_time", 0)
            
            # 1. Persist log in PostgreSQL (async execution context wrapper)
            log_id = await self.save_performance_log(worker_id, task_id, quantity, defects, execution_time)
            
            # 2. Update real-time Redis cache counters
            await self.update_redis_cache(worker_id, quantity, defects)
            
            # 3. Broadcast update to all dashboard subscribers
            await self.channel_layer.group_send(
                self.group_name,
                {
                    "type": "broadcast_worker_update",
                    "data": {
                        "log_id": log_id,
                        "worker_id": worker_id,
                        "task_id": task_id,
                        "quantity": float(quantity),
                        "defects": float(defects),
                        "timestamp": timezone.now().isoformat()
                    }
                }
            )

    async def broadcast_worker_update(self, event):
        """
        Sends the broadcasted update to the active WebSocket client.
        """
        await self.send_json({
            "type": "worker_metrics_update",
            "payload": event["data"]
        })

    @database_sync_to_async
    def save_performance_log(self, worker_id, task_id, quantity, defects, execution_time):
        """
        Database-safe helper that saves the log using Django ORM.
        """
        # Delay import to avoid AppRegistryNotReady in async bootstrap
        from monitoring.models import WorkerPerformanceLog
        from users.models import WorkerProfile
        from production.models import Task
        
        try:
            worker = WorkerProfile.objects.get(id=worker_id)
            task = Task.objects.get(id=task_id)
            
            log = WorkerPerformanceLog.objects.create(
                worker=worker,
                task=task,
                quantity_produced=quantity,
                defective_quantity=defects,
                execution_time_seconds=execution_time
            )
            return log.id
        except (WorkerProfile.DoesNotExist, Task.DoesNotExist) as e:
            # In production, route to a dead-letter-queue (DLQ) or log error
            return None

    @database_sync_to_async
    def update_redis_cache(self, worker_id, quantity, defects):
        """
        Database-safe helper to update cache counters.
        """
        from monitoring.cache_helpers import update_worker_live_efficiency
        update_worker_live_efficiency(worker_id, quantity, defects)
